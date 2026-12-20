"""Build capability views and verify the SDK 4.7 distribution."""
import argparse
import json
import os
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
SDK = Path(os.environ.get('ASTER_SDK', ROOT.parent / 'aster-sdk'))
sys.path.insert(0, str(SDK / 'tools'))
from aster_board import API
from setup_server import digest_file, encode
from static_distribution import validate_export

BOARDS = ('osptek-p4-st7102-riscv', 'fakepod-s31-riscv', 'aster.esp32s3.lckfb-xtensa')
BITS = API['feature_bits']
ORIGIN = 'https://aster-releases.obs.cn-south-1.myhuaweicloud.com'
REPO = 'hello-myj/aster-releases'


def number(abi):
    major, minor, patch = abi
    return major << 16 | minor << 8 | patch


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


def pages(folder, board, prefix=''):
    result = []
    for page in range(1000):
        obj = read(folder / f'catalog-{prefix}{board}-{page}.json')
        if f"{obj['board']}-{obj['target']}" != board:
            raise ValueError('Catalog target mismatch')
        result.extend(obj['items'])
        if obj['next'] == -1:
            if len(result) != obj['total'] or len(result) != len({a['id'] for a in result}):
                raise ValueError('Incorrect item count or duplicate IDs')
            return result
        if obj['next'] != page + 1:
            raise ValueError('Broken pagination')
    raise ValueError('Too many pages')


def check_aot(path, target):
    """Check SDK 4.7 ABI, native target and private RV32 memory with watchdog polls."""
    data = path.read_bytes()
    start, length = struct.unpack_from('<II', data, 12)
    manifest = json.loads(data[start:start + length])
    if manifest['abi'] != {'min': '4.7', 'target': '4.7.0'} or manifest['target_id'] != target:
        raise ValueError(f'Expected an ABI 4.7 package for {target}: {path}')
    off, size, machine = struct.unpack_from('<III', data, 28)
    aot = data[off:off + size]
    if not size or len(aot) != size or machine != {'riscv': 2, 'xtensa': 1}[target]:
        raise ValueError(f'Missing native code for {target}: {path}')
    if aot[:8] != b'\x00aot\x06\x00\x00\x00':
        raise ValueError('Unsupported AOT format')
    if target == 'xtensa':
        return
    pos, threaded = 8, False
    while pos + 8 <= size:
        kind, length = struct.unpack_from('<II', aot, pos)
        body = aot[pos + 8:pos + 8 + length]
        if kind == 0:
            threaded = bool(struct.unpack_from('<I', body, 16)[0] & 4) and bool(body[23] & 0x80)
        if kind == 1:
            imports, count, flags, unit, initial, maximum = struct.unpack_from('<6I', body)
            if (threaded and not imports and count == 1 and flags == 1
                    and 0 < initial <= maximum and 0 < unit * maximum <= 0xffffffff):
                return
            break
        pos += 8 + ((length + 3) & ~3)
    raise ValueError(f'Missing private-memory RV32 watchdog: {path}')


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


def verify_current(folder):
    for board in BOARDS:
        plan = read(folder / f'setup-{board}.json')
        if plan['abi_min'] != 0x40700:
            raise ValueError('Unexpected Store ABI')
        store = read(folder / f"setup-{plan['release']}-10.json")
        check_aot(folder / store['url'], plan['target'])
        entries = {}
        for page in folder.glob(f'catalog-*{board}-*.json'):
            for app in read(page)['items']:
                if number(app['abi_min']) != 0x40700:
                    raise ValueError('Unexpected catalog ABI')
                entries[app['release']] = app
        if not entries:
            raise ValueError(f'Empty catalog for {board}')
        for key in entries:
            package = read(folder / f'manifest-{key}-0.json')['files'][0]
            check_aot(folder / ('blob-' + package['sha256']), plan['target'])
        print(board, 'SDK 4.7 verified, apps:', len(entries))


def check_removals(previous_ids, current_ids, delist):
    """An intentional removal applies to the whole channel, not just one board."""
    missing = set(previous_ids) - set(current_ids)
    if missing != set(delist) or set(delist).intersection(current_ids):
        raise ValueError(f'Unexpected catalog removal: {sorted(missing)}; requested: {sorted(delist)}')


def finalize(folder, previous, delist=()):
    for location in [folder, previous]:
        validate_export(location, REPO, location.name, ORIGIN)
    # Check all boards before rewriting any catalog files.
    for board in BOARDS:
        prev = {a['id'] for a in pages(previous, board, 'v47-')}
        now = {a['id'] for f in folder.glob(f'catalog-*{board}-*.json') for a in read(f)['items']}
        if set(delist) & now:
            raise ValueError('Delisted APP still in export: ' + board)
        check_removals(prev, now, set(delist) & prev)
    prior_ids = {a['id'] for b in BOARDS for a in pages(previous, b, 'v47-')}
    if set(delist) - prior_ids:
        raise ValueError('Unknown delisting: ' + str(sorted(set(delist) - prior_ids)))
    for board in BOARDS:
        plan = read(folder / f'setup-{board}.json')
        old_plan = read(previous / f'setup-{board}.json')
        def setup_items(base, profile):
            return [read(base / f"setup-{profile['release']}-{i}.json") for i in range(profile['files'])]
        setup = setup_items(folder, plan)
        if len(setup) != 11 or setup[:10] != setup_items(previous, old_plan)[:10]:
            raise ValueError('Bootstrap font change refused')
        prior = pages(previous, board, 'v47-')
        current = pages(folder, board, 'extended-' if
                        (folder / f'catalog-extended-{board}-0.json').exists() else '')
        catalog = {a['id']: a for a in current}
        for old_item in prior:
            if old_item['id'] in delist:
                continue
            item = catalog[old_item['id']]
            old_v, new_v = [tuple(map(int, x['version'].split('.'))) for x in (old_item, item)]
            if new_v < old_v or (new_v == old_v and old_item['release'] != item['release']):
                raise ValueError('Version reversal or silent replacement: ' + item['id'])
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
            view_id = 47 if not views else 100 + idx
            views.append(dict(id=view_id, abi=abi, features=mask))
            order = ['aster.reader', 'aster.touchtest', 'aster.xiangqi', 'aster.goldminer.party']
            items.sort(key=lambda a: (order.index(a['id']) if a['id'] in order else len(order), a['id']))
            write_pages(f'v{view_id}-', items)
        if not views or len(pages(folder, board, 'v47-')) != len(current):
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
    p.add_argument('--verify-only', action='store_true')
    p.add_argument('--delist', action='append', default=[], metavar='APP_ID',
                   help='Allow this explicit removal from every board for this export only')
    args = p.parse_args()
    if args.verify_only:
        verify_current(args.folder)
    elif args.previous:
        finalize(args.folder, args.previous, args.delist)
    else:
        p.error('Provide the previous snapshot or use --verify-only')
