"""Publish one immutable market snapshot, then advance the checked channel separately."""
import argparse
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen
from install_release_backends import release_manifest
from obs_distribution import credentials, check, check_market, verify_public, sdk_root, sdk_tools

BUCKET = 'aster-releases'
ORIGIN = 'https://aster-releases.obs.cn-south-1.myhuaweicloud.com'
REPOSITORY = 'hello-myj/aster-releases'
SOURCE = 'aster-source.json'


def retry(fn):
    for attempt in range(5):
        try:
            return fn()
        except Exception:
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)


def snapshot_hashes(folder):
    return {k: v for v, k in (s.split('  ') for s in (folder/'SHA256SUMS').read_text().splitlines())}


def publish(client, folder, old, phase):
    sdk = sdk_tools()
    for tree in [old, folder]:
        sdk.validate_export(tree, REPOSITORY, tree.name, ORIGIN)
    check_market(folder)
    if folder.name == old.name:
        raise ValueError('Choose a fresh immutable destination')
    prefix = f'releases/{folder.name}/'
    old_prefix = f'releases/{old.name}/'
    before = (old / SOURCE).read_bytes()
    def guard():
        req = Request(ORIGIN + '/' + SOURCE, headers={'Cache-Control': 'no-cache'})
        with urlopen(req, timeout=30) as response:
            if response.read() != before:
                raise ValueError('Public channel moved')
    guard()
    def verify(name):
        retry(lambda: verify_public(ORIGIN + '/' + prefix + name, folder / name))
    def status(name):
        reply = client.getObjectMetadata(BUCKET, prefix + name)
        if reply.status != 404:
            check(reply)
        return reply.status
    if phase == 'activate':
        # The completion marker is created only after all anonymous readbacks.
        verify(SOURCE)
        verify('SHA256SUMS')
        guard()
        check(client.putFile(BUCKET, SOURCE, str(folder / SOURCE)))
        retry(lambda: verify_public(ORIGIN + '/' + SOURCE, folder / SOURCE))
        print('Activated', folder.name)
        return
    if retry(lambda: status(SOURCE)) != 404:
        raise ValueError('Release already marked complete')
    prior, expected = snapshot_hashes(old), snapshot_hashes(folder)
    def upload(name):
        if retry(lambda: status(name)) == 404:
            if name in expected and prior.get(name) == expected[name]:
                retry(lambda: check(client.copyObject(BUCKET, old_prefix + name, BUCKET, prefix + name)))
            else:
                retry(lambda: check(client.putFile(BUCKET, prefix + name, str(folder / name))))
        verify(name)
    names = sorted(set(expected) - {SOURCE})
    with ThreadPoolExecutor(max_workers=8) as pool:
        for i, _ in enumerate(pool.map(upload, names), 1):
            if i % 100 == 0:
                print('Verified', i, 'of', len(names), flush=True)
    upload('SHA256SUMS')
    guard()
    upload(SOURCE)
    print('Verified complete immutable snapshot:', folder.name, len(names) + 2)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=['stage', 'activate'])
    parser.add_argument('folder', type=Path)
    parser.add_argument('previous', type=Path)
    parser.add_argument('--credentials-file', type=Path)
    args = parser.parse_args()
    logging.disable(logging.CRITICAL)
    release_manifest(sdk_root())
    from obs import ObsClient
    import certifi
    try:
        ak, sk = credentials(args.credentials_file)
        client = ObsClient(access_key_id=ak, secret_access_key=sk, ssl_verify=certifi.where(),
                           server='https://obs.cn-south-1.myhuaweicloud.com')
        try:
            publish(client, args.folder, args.previous, args.phase)
        finally:
            client.close()
    except Exception as exc:
        raise SystemExit(f'Publication stopped ({type(exc).__name__}). Inspect channel before retrying.')
