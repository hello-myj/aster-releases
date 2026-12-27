"""Publish one immutable market snapshot, then advance the checked channel separately."""
import argparse
import json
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
CHANNEL = 'aster-source-v5.json'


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


def publish(client, folder, old, phase, *, first=False):
    sdk = sdk_tools()
    for tree in [old, folder]:
        sdk.validate_export(tree, REPOSITORY, tree.name, ORIGIN)
    check_market(folder)
    if phase not in ('stage', 'activate'):
        raise ValueError('Unknown publication phase')
    if sdk.source_urls(REPOSITORY, folder.name, ORIGIN)[1] != ORIGIN + '/' + CHANNEL:
        raise ValueError('Expected the independent ABI 5 channel')
    prior_plans = list(old.glob('setup-*-riscv.json')) + list(old.glob('setup-*-xtensa.json'))
    expected_root = ORIGIN + '/' + (SOURCE if first else CHANNEL)
    if not prior_plans or any(json.loads(p.read_bytes())['market_url'] != expected_root
                              for p in prior_plans):
        raise ValueError('Previous snapshot belongs to a different channel')
    if folder.name == old.name:
        raise ValueError('Choose a fresh immutable destination')
    prefix = f'releases/{folder.name}/'
    old_prefix = f'releases/{old.name}/'
    before = (old / SOURCE).read_bytes()
    def check_previous():
        req = Request(expected_root, headers={'Cache-Control': 'no-cache'})
        with urlopen(req, timeout=30) as response:
            if response.read() != before:
                raise ValueError('Public channel moved')
    def guard():
        check_previous()
        # Bootstrap the separate key exactly once. An anonymous GET can
        # return 403 on a missing object, so require authenticated HEAD 404.
        if first and client.getObjectMetadata(BUCKET, CHANNEL).status != 404:
            raise ValueError('ABI 5 channel already exists or cannot be checked')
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
        check(client.putFile(BUCKET, CHANNEL, str(folder / SOURCE)))
        retry(lambda: verify_public(ORIGIN + '/' + CHANNEL, folder / SOURCE))
        if first:
            check_previous()
        print('Activated', folder.name, CHANNEL)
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
    parser.add_argument('--first', action='store_true',
                        help='Initialize a missing ABI 5 channel using the older snapshot as a read-only reference')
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
            publish(client, args.folder, args.previous, args.phase, first=args.first)
        finally:
            client.close()
    except Exception as exc:
        raise SystemExit(f'Publication stopped ({type(exc).__name__}). Inspect channel before retrying.')
