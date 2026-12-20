"""Create ABI-specific catalog pages without changing legacy Store selectors."""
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


def check_legacy(path, target):
    """Legacy RISC-V runtimes require threaded shared WAMR v6 with a fixed cap."""
    data = path.read_bytes()
    off, size, machine = struct.unpack_from('<III', data, 28)
    aot = data[off:off + size]
    if not size or len(aot) != size or machine != {'riscv': 2, 'xtensa': 1}[target]:
        raise ValueError(f'Missing native code for {target}: {path}')
    if target == 'xtensa':
        return
    if aot[:8] != b'\x00aot\x06\x00\x00\x00':
        raise ValueError('Unsupported RV32 AOT format')
    pos, threaded = 8, False
    while pos + 8 <= size:
        kind, length = struct.unpack_from('<II', aot, pos)
        body = aot[pos + 8:pos + 8 + length]
        if kind == 0:
            threaded = bool(struct.unpack_from('<I', body, 16)[0] & 4)
        if kind == 1:
            imports, count, flags, unit, initial, maximum = struct.unpack_from('<6I', body)
            if (threaded and not imports and count == 1 and flags == 3
                    and 0 < initial <= maximum and 0 < unit * maximum <= 8388608):
                return
            break
        pos += 8 + ((length + 3) & ~3)
    raise ValueError(f'Incompatible with legacy RV32 loader: {path}')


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


def finalize(folder, previous):
    for location in [folder, previous]:
        validate_export(location, REPO, location.name, ORIGIN)
    for board in BOARDS:
        plan = read(folder / f'setup-{board}.json')
        old_plan = read(previous / f'setup-{board}.json')
        def setup_items(base, profile):
            return [read(base / f"setup-{profile['release']}-{i}.json") for i in range(profile['files'])]
        setup = setup_items(folder, plan)
        if len(setup) != 11 or setup[:10] != setup_items(previous, old_plan)[:10]:
            raise ValueError('Bootstrap font change refused')
        check_legacy(folder / setup[10]['url'], plan['target'])
        old = pages(previous, board)
        extended = (previous / f'catalog-extended-{board}-0.json').exists()
        prior = pages(previous, board, 'extended-') if extended else old
        current = pages(folder, board, 'extended-' if
                        (folder / f'catalog-extended-{board}-0.json').exists() else '')
        catalog = {a['id']: a for a in current}
        legacy = [catalog[a['id']] for a in old]
        existing = [catalog[a['id']] for a in prior]
        added = [a for a in current if a not in existing]
        for old_item, item in zip(prior, existing):
            if (old_item['abi_min'] < item['abi_min'] or features(item) & ~features(old_item)
                    or any(s not in item['screens'] for s in old_item['screens'])):
                raise ValueError('Legacy requirement changed: ' + item['id'])
            old_v, new_v = [tuple(map(int, x['version'].split('.'))) for x in (old_item, item)]
            if new_v < old_v or (new_v == old_v and old_item['release'] != item['release']):
                raise ValueError('Version reversal or silent replacement: ' + item['id'])
            pkg = read(folder / f"manifest-{item['release']}-0.json")['files'][0]
            check_legacy(folder / ('blob-' + pkg['sha256']), plan['target'])
        for item in added:
            if plan['target'] == 'riscv' and number(item['abi_min']) < 0x40700:
                pkg = read(folder / f"manifest-{item['release']}-0.json")['files'][0]
                check_legacy(folder / ('blob-' + pkg['sha256']), 'riscv')
        old_home = read(previous / f'catalog-{board}-0.json')
        selector = {k: old_home[k] for k in ('extended_abi','extended_features') if k in old_home}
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
        if extended:
            write_pages('extended-', existing)
        more = [a for a in current if a not in legacy]
        views = []
        for idx,(abi,mask,items) in enumerate(selectors(legacy, more)):
            if items == existing or not any(a in added for a in items):
                continue
            view_id = 47 if not views else 100 + idx
            views.append(dict(id=view_id, abi=abi, features=mask))
            order = ['aster.reader', 'aster.touchtest', 'aster.xiangqi', 'aster.goldminer.party']
            items.sort(key=lambda a: (order.index(a['id']) if a['id'] in order else len(order), a['id']))
            write_pages(f'v{view_id}-', items)
        if not views or len(pages(folder, board, 'v47-')) != len(current):
            raise ValueError('Missing full view for ' + board)
        write_pages('', legacy, dict(selector, catalog_views=views))
        print(board, 'legacy',len(legacy),'extended',len(existing),'latest',len(current),'views',len(views))
    checksums = ''.join(f'{digest_file(p)}  {p.name}\n' for p in sorted(folder.iterdir())
                        if p.name != 'SHA256SUMS')
    (folder/'SHA256SUMS').write_bytes(checksums.encode())
    validate_export(folder, REPO, folder.name, ORIGIN)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('previous', type=Path)
    args = p.parse_args()
    finalize(args.folder, args.previous)
