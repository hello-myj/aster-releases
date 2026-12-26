"""Build capability views and verify ABI 5.0 packages and static distributions."""
import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import struct
import sys

from install_release_backends import ABI, check_contract

ROOT = Path(__file__).resolve().parents[1]
SDK = Path(os.environ.get('ASTER_SDK', ROOT.parent / 'aster-sdk'))
sys.path.insert(0, str(SDK / 'tools'))
from aster_board import API
from setup_server import DIGEST, digest_file, encode, numeric_version
from static_distribution import source_urls, validate_export
import verify_ast

BOARDS = ('osptek-p4-st7102-riscv', 'fakepod-s31-riscv', 'aster.esp32s3.lckfb-xtensa')
BITS = API['feature_bits']
ORIGIN = 'https://aster-releases.obs.cn-south-1.myhuaweicloud.com'
REPO = 'hello-myj/aster-releases'


def number(abi):
    major, minor, patch = abi
    return major << 16 | minor << 8 | patch


VERSION = numeric_version(ABI)
PACKED_ABI = number(VERSION)
FULL_VIEW = 50


def features(item):
    return sum({1 << BITS[name] for name in item['requires']})


def tokens(value):
    if isinstance(value, dict):
        return 1 + len(value) + sum(map(tokens, value.values()))
    if isinstance(value, list):
        return 1 + sum(map(tokens, value))
    return 1


def read(path):
    return json.loads(path.read_bytes())


def pages(folder, board, prefix='', checked=None):
    result = []
    for page in range(1000):
        path = folder / f'catalog-{prefix}{board}-{page}.json'
        obj = read(path)
        if f"{obj['board']}-{obj['target']}" != board:
            raise ValueError('Catalog target mismatch')
        if checked is not None:
            checked.add(path)
            if (obj.get('extended_abi', PACKED_ABI) != PACKED_ABI
                    or any(view['abi'] != PACKED_ABI for view in obj.get('catalog_views', []))):
                raise ValueError('Unexpected catalog selector ABI')
        result.extend(obj['items'])
        if obj['next'] == -1:
            if len(result) != obj['total'] or len(result) != len({a['id'] for a in result}):
                raise ValueError('Incorrect item count or duplicate IDs')
            return result
        if obj['next'] != page + 1:
            raise ValueError('Broken pagination')
    raise ValueError('Too many pages')


def check_aot(path, target):
    """Require the SDK's WASM checks as well as the distribution's native profile."""
    check_contract(API)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            manifest = verify_ast.check(path, board=target)
    except (AssertionError, ValueError, KeyError, struct.error) as error:
        raise ValueError(f'Invalid {target} package {path}: {error}') from error
    if manifest['abi'] != {'min': ABI.rsplit('.', 1)[0], 'target': ABI}:
        raise ValueError(f'Expected ABI {ABI} for {target}: {path}')
    data = path.read_bytes()
    off, size, machine = struct.unpack_from('<III', data, 28)
    aot = data[off:off + size]
    if not size or len(aot) != size or machine != {'riscv': 2, 'xtensa': 1}[target]:
        raise ValueError(f'Missing native code for {target}: {path}')
    if len(aot) < 40 or aot[:8] != b'\x00aot\x06\x00\x00\x00':
        raise ValueError('Unsupported AOT format')
    # Confirm the target section's ELF machine, independently of the ASTP header.
    kind, length, cpu = struct.unpack_from('<II6xH', aot, 8)
    if kind != 0 or not 24 <= length <= size - 16 or cpu != {'riscv': 243, 'xtensa': 94}[target]:
        raise ValueError(f'Wrong AOT target for {target}: {path}')
    if target == 'xtensa':
        return manifest
    pos, threaded = 8, False
    while pos + 8 <= size:
        kind, length = struct.unpack_from('<II', aot, pos)
        body = aot[pos + 8:pos + 8 + length]
        if len(body) != length or (kind in (0, 1) and length < 24):
            raise ValueError('Truncated AOT section')
        if kind == 0:
            threaded = bool(struct.unpack_from('<I', body, 16)[0] & 4) and bool(body[23] & 0x80)
        if kind == 1:
            imports, count, flags, unit, initial, maximum = struct.unpack_from('<6I', body)
            if (threaded and not imports and count == 1 and flags == 1
                    and 0 < initial <= maximum and 0 < unit * maximum <= 0xffffffff):
                return manifest
            break
        pos += 8 + ((length + 3) & ~3)
    raise ValueError(f'Missing private-memory RV32 watchdog: {path}')


def verify_packages(folder, target):
    packages = sorted(folder.glob('*.ast'))
    if not packages:
        raise ValueError(f'No packages in {folder}')
    for package in packages:
        check_aot(package, target)
    print(f'SDK {ABI} verified {len(packages)} {target} packages in {folder}')


def selectors(baseline, additions):
    # A view is selected as a whole, so provide smaller alternatives for boards
    # missing optional audio, media or networking backends.
    masks = {(0, 0)}
    for app in additions:
        abi, flags = number(app['abi_min']), features(app)
        masks |= {(max(a, abi), f | flags) for a, f in masks}
        if len(masks) > 256:
            raise ValueError('Too many capability combinations')
    result = {}
    for abi, mask in sorted(masks, reverse=True):
        matches = [a for a in additions if number(a['abi_min']) <= abi and features(a) & ~mask == 0]
        if not matches:
            continue
        key = tuple(a['id'] for a in matches)
        result[key] = (abi, mask, baseline + matches)
    return sorted(result.values(), key=lambda v: (-len(v[2]), -v[0], v[1]))


def check_blob(folder, item, target):
    digest = item['sha256']
    if not DIGEST.fullmatch(digest):
        raise ValueError('Invalid package digest')
    path = folder / ('blob-' + digest)
    if path.stat().st_size != item['bytes'] or digest_file(path) != digest:
        raise ValueError(f'Package does not match its descriptor: {path}')
    return check_aot(path, target)


def verify_current(folder):
    checked = set()
    entries = {}
    requested = {}
    base = read(folder / 'aster-source.json')['base_url']
    root, _, tag = base.rpartition('/releases/')
    if root.startswith('https://github.com/'):
        expected, channel = source_urls(root.removeprefix('https://github.com/'), tag.removeprefix('download/'))
    else:
        expected, channel = source_urls(REPO, tag, root)
    if base != expected:
        raise ValueError('Unexpected channel descriptor')
    for board in BOARDS:
        setup_path = folder / f'setup-{board}.json'
        plan = read(setup_path)
        if (plan['abi_min'] != PACKED_ABI or f"{plan['board']}-{plan['target']}" != board
                or plan['files'] != 11 or not DIGEST.fullmatch(plan['release'])):
            raise ValueError('Unexpected Store ABI or setup profile')
        if channel != plan['market_url']:
            raise ValueError('Mixed market channels')
        checked.add(setup_path)
        checked.update(folder / f"setup-{plan['release']}-{i}.json" for i in range(plan['files']))
        store = read(folder / f"setup-{plan['release']}-10.json")
        if (store['url'] != 'blob-' + store['sha256'] or store['kind'] != 'store'
                or check_blob(folder, store, plan['target'])['id'] != 'aster.store'):
            raise ValueError('Unexpected Store package')
        base = read(folder / f'catalog-{board}-0.json')
        ids = [view['id'] for view in base.get('catalog_views', [])]
        if any(type(i) is not int or not 1 <= i <= 999 for i in ids) or len(set(ids)) != len(ids):
            raise ValueError('Invalid or duplicate catalog view')
        prefixes = [''] + [f'v{i}-' for i in ids]
        if 'extended_abi' in base:
            prefixes.append('extended-')
        releases = set()
        for prefix in prefixes:
            for app in pages(folder, board, prefix, checked):
                if (app['abi_min'] != VERSION or app['target'] != plan['target']
                        or plan['board'] not in app['boards'] or not DIGEST.fullmatch(app['release'])):
                    raise ValueError('Unexpected catalog ABI or target')
                key = app['release']
                releases.add(key)
                # Only catalog pages carry the consent text. Compare every view
                # with the effective manifest, including IPC and IME.
                permissions = app.get('permissions')
                if not isinstance(permissions, list) or requested.setdefault(key, permissions) != permissions:
                    raise ValueError(f'Inconsistent catalog permissions: {key}')
                common = {k: app[k] for k in ('release', 'id', 'version', 'abi_min', 'target', 'boards',
                                             'requires', 'screens')}
                if entries.setdefault(key, common) != common:
                    raise ValueError(f'Inconsistent catalog release: {key}')
        if not releases:
            raise ValueError(f'Empty catalog for {board}')
    for key, app in entries.items():
        for page in range(513):  # Package + up to 4096 resource files, eight per page.
            path = folder / f'manifest-{key}-{page}.json'
            doc = read(path)
            checked.add(path)
            if any(doc[field] != value for field, value in app.items()):
                raise ValueError(f'Manifest differs from catalog: {path}')
            if page == 0:
                package = check_blob(folder, doc['files'][0], app['target'])
                if (any(package[k] != app[k] for k in ('id', 'version'))
                        or package.get('permissions', []) != requested[key]
                        or package.get('requires', []) != app['requires']):
                    raise ValueError(f'Package differs from catalog: {path}')
            if doc['next'] == -1:
                break
            if doc['next'] != page + 1:
                raise ValueError('Broken manifest pagination')
        else:
            raise ValueError('Too many manifest pages')
    metadata = {p for prefix in ('catalog-', 'manifest-', 'setup-') for p in folder.glob(prefix + '*.json')}
    if metadata != checked:
        raise ValueError('Missing or unreferenced channel metadata')
    print(f'SDK {ABI} verified {len(entries)} app releases across {len(BOARDS)} boards')


def check_removals(previous_ids, current_ids, delist):
    """An intentional removal applies to the whole channel, not just one board."""
    missing = set(previous_ids) - set(current_ids)
    if missing != set(delist) or set(delist).intersection(current_ids):
        raise ValueError(f'Unexpected catalog removal: {sorted(missing)}; requested: {sorted(delist)}')


def full_catalog(folder, board, *, snapshot=False):
    """Read the complete view from an immutable channel or a fresh export."""
    base = read(folder / f'catalog-{board}-0.json')
    if snapshot or base.get('catalog_views'):
        prefix = f"v{base['catalog_views'][0]['id']}-"
    else:
        prefix = 'extended-' if (folder / f'catalog-extended-{board}-0.json').exists() else ''
    return pages(folder, board, prefix)


def store_record(folder, plan):
    """The bootstrap Store has its own app version, separate from the font release.

    A prior channel may use an older ABI. Read only its checked ASTP metadata.
    The candidate must still pass verify_current() including its AOT checks.
    """
    if plan['files'] != 11 or not DIGEST.fullmatch(plan['release']):
        raise ValueError('Invalid bootstrap plan')
    item = read(folder / f"setup-{plan['release']}-10.json")
    digest = item['sha256']
    if item['kind'] != 'store' or not DIGEST.fullmatch(digest) or item['url'] != 'blob-' + digest:
        raise ValueError('Invalid bootstrap Store reference')
    path = folder / item['url']
    if path.stat().st_size != item['bytes'] or digest_file(path) != digest:
        raise ValueError('Bootstrap Store digest mismatch')
    data = path.read_bytes()
    if len(data) < 64 or data[:4] != b'ASTP':
        raise ValueError('Invalid bootstrap Store header')
    offset, size = struct.unpack_from('<II', data, 12)
    if offset < 64 or not size or offset + size > len(data):
        raise ValueError('Invalid bootstrap Store manifest bounds')
    manifest = json.loads(data[offset:offset + size])
    if manifest['id'] != 'aster.store' or manifest['target_id'] != plan['target']:
        raise ValueError('Unexpected bootstrap Store identity')
    numeric_version(manifest['version'])
    return dict(id='aster.store', version=manifest['version'], release=digest, target=plan['target'])


def version_conflict(old, new, same_payload):
    before, after = numeric_version(old), numeric_version(new)
    if after < before:
        return 'downgrade'
    if after == before and not same_payload:
        return 'same version, changed payload'
    return None


def same_release_files(previous, folder, key):
    """A reused release ID cannot hide changed package or resource descriptors."""
    if not DIGEST.fullmatch(key):
        raise ValueError('Invalid release key')
    for page in range(513):
        name = f'manifest-{key}-{page}.json'
        old, new = read(previous / name), read(folder / name)
        if old['files'] != new['files'] or old['next'] != new['next']:
            return False
        if old['next'] == -1:
            return True
        if old['next'] != page + 1:
            raise ValueError('Broken manifest pagination')
    raise ValueError('Too many manifest pages')


def check_transitions(folder, previous, delist=()):
    """Collect version conflicts for every board before rewriting any catalog."""
    prior = {}
    for board in BOARDS:
        prior[board] = full_catalog(previous, board, snapshot=True)
        prev = {a['id'] for a in prior[board]}
        now = {a['id'] for f in folder.glob(f'catalog-*{board}-*.json') for a in read(f)['items']}
        if set(delist) & now:
            raise ValueError('Delisted APP still in export: ' + board)
        check_removals(prev, now, set(delist) & prev)
    prior_ids = {a['id'] for items in prior.values() for a in items}
    if set(delist) - prior_ids:
        raise ValueError('Unknown delisting: ' + str(sorted(set(delist) - prior_ids)))
    conflicts = []
    candidates = {}
    for board in BOARDS:
        plan = read(folder / f'setup-{board}.json')
        old_plan = read(previous / f'setup-{board}.json')
        def setup_items(base, profile):
            return [read(base / f"setup-{profile['release']}-{i}.json") for i in range(profile['files'])]
        setup = setup_items(folder, plan)
        if len(setup) != 11 or setup[:10] != setup_items(previous, old_plan)[:10]:
            raise ValueError('Bootstrap font change refused')
        current = full_catalog(folder, board)
        candidates[board] = plan, current
        catalog = {a['id']: a for a in current}
        pairs = [(store_record(previous, old_plan), store_record(folder, plan))]
        for old_item in prior[board]:
            if old_item['id'] in delist:
                continue
            pairs.append((old_item, catalog[old_item['id']]))
        for old_item, item in pairs:
            same = old_item['release'] == item['release']
            if same and item['id'] != 'aster.store':
                same = same_release_files(previous, folder, item['release'])
            reason = version_conflict(old_item['version'], item['version'], same)
            if reason:
                conflicts.append(f"{board} {item['id']} {old_item['version']} -> {item['version']} ({reason})")
    if conflicts:
        raise ValueError('Version reversal or silent replacement:\n' + '\n'.join(conflicts))
    return candidates


def finalize(folder, previous, delist=(), *, check_only=False):
    for location in [folder, previous]:
        validate_export(location, REPO, location.name, ORIGIN)
    verify_current(folder)
    candidates = check_transitions(folder, previous, delist)
    if check_only:
        return
    for board, (plan, current) in candidates.items():
        # The base page only needs capabilities already required by the Store.
        baseline = [a for a in current if not features(a) & ~plan['features']]
        more = [a for a in current if a not in baseline]
        for prefix in ('', 'extended-'):
            for file in folder.glob(f'catalog-{prefix}{board}-*.json'):
                file.unlink()
        def write_pages(prefix, items, extra=None):
            for i in range(0, max(1, len(items)), 8):
                page = i // 8
                doc = dict(schema=1, board=plan['board'], target=plan['target'],
                           total=len(items), items=items[i:i+8], next=page+1 if i+8 < len(items) else -1)
                if i == 0 and extra:
                    doc.update(extra)
                data = encode(doc)
                if len(data) > 16383 or tokens(doc) > 768:
                    raise ValueError(f'Store JSON buffer exceeded: {board} {prefix} {page} {tokens(doc)}')
                (folder / f'catalog-{prefix}{board}-{page}.json').write_bytes(data)
        views = []
        for idx, (abi, mask, items) in enumerate(selectors(baseline, more)):
            view_id = FULL_VIEW if not views else 100 + idx
            views.append(dict(id=view_id, abi=abi, features=mask))
            order = ['aster.reader', 'aster.touchtest', 'aster.xiangqi', 'aster.goldminer.party']
            items.sort(key=lambda a: (order.index(a['id']) if a['id'] in order else len(order), a['id']))
            write_pages(f'v{view_id}-', items)
        if not views or len(pages(folder, board, f'v{FULL_VIEW}-')) != len(current):
            raise ValueError('Missing full view for ' + board)
        write_pages('', baseline, dict(catalog_views=views))
        print(board, 'base', len(baseline), 'latest', len(current), 'views', len(views))
    verify_current(folder)
    checksums = ''.join(f'{digest_file(p)}  {p.name}\n' for p in sorted(folder.iterdir())
                        if p.name != 'SHA256SUMS')
    (folder/'SHA256SUMS').write_bytes(checksums.encode())
    validate_export(folder, REPO, folder.name, ORIGIN)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('previous', type=Path, nargs='?')
    modes = p.add_mutually_exclusive_group()
    modes.add_argument('--verify-only', action='store_true')
    modes.add_argument('--check-only', action='store_true',
                       help='Check all upgrade and removal rules against the previous snapshot without writing')
    modes.add_argument('--verify-packages', choices=['riscv', 'xtensa'],
                       help='Offline verification of all .ast files in a single target directory')
    p.add_argument('--delist', action='append', default=[], metavar='APP_ID',
                   help='Allow this explicit removal from every board for this export only')
    args = p.parse_args()
    if (args.verify_only or args.verify_packages) and (args.previous or args.delist):
        p.error('Verification does not use a previous snapshot or removals')
    if args.verify_packages:
        verify_packages(args.folder, args.verify_packages)
    elif args.verify_only:
        verify_current(args.folder)
    elif args.previous:
        finalize(args.folder, args.previous, args.delist, check_only=args.check_only)
    else:
        p.error('Provide the previous snapshot or use --verify-only')
