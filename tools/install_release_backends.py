"""Install the two AOT compilers from the SDK checkout's verified Linux release."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tarfile
import tempfile
from urllib.request import urlopen


def install(sdk, archive=None):
    release = json.loads((sdk / 'release/manifest.json').read_bytes())
    if release['abi'] != '4.7.0' or release['tag'] != 'sdk-v4.7.0':
        raise ValueError('Expected SDK 4.7.0')
    catalog = json.loads((sdk / 'toolchains/catalog.json').read_bytes())
    asset, = [a for a in release['assets'] if 'linux-x64' in a['file']]
    with tempfile.TemporaryDirectory() as tmp:
        if archive is None:
            archive = Path(tmp) / 'sdk.tar.gz'
            url = f"https://github.com/hello-myj/aster-sdk/releases/download/{release['tag']}/{asset['file']}"
            with urlopen(url, timeout=120) as response, archive.open('wb') as stream:
                shutil.copyfileobj(response, stream)
        with archive.open('rb') as stream:
            if (archive.stat().st_size != asset['bytes']
                    or hashlib.file_digest(stream, 'sha256').hexdigest() != asset['sha256']):
                raise ValueError('SDK archive checksum mismatch')
        with tarfile.open(archive) as bundle:
            for target in ('xtensa', 'riscv'):
                board = catalog['boards'][target]
                pin = catalog['profiles'][board['profile']]['hosts']['linux-x64']
                path = Path('toolchain/backends') / board['aot_backend'] / 'wamrc'
                code = bundle.extractfile('aster-sdk/' + path.as_posix()).read()
                if hashlib.sha256(code).hexdigest() != pin['wamrc_sha256']:
                    raise ValueError('Compiler checksum mismatch: ' + target)
                dest = sdk / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(code)
                dest.chmod(0o755)
                print('Verified', release['tag'], target, pin['wamrc_sha256'])


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('sdk', type=Path)
    p.add_argument('--archive', type=Path)
    args = p.parse_args()
    install(args.sdk, args.archive)
