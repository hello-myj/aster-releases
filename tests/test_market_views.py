import hashlib
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from install_release_backends import install
from market_views import check_aot, check_removals, selectors, tokens, verify_current


def package(app='aster.store', *, version='1.0.0', minimum='5.0', target='5.0.0', symbol='aster_gfx_call',
            argc=6, flags=1, threaded=4, machine=2, watchdog=128, cpu=243, **fields):
    """Small ASTP fixture exercising the SDK verifier and RV32 memory checks."""
    def name(value):
        return bytes([len(value)]) + value.encode()

    # Keep the domain import separate from the four typed lifecycle functions.
    signature = bytes([4, 0x60, argc]) + b'\x7f' * argc + b'\x01\x7f'
    signature += b'\x60\0\1\x7f\x60\0\0\x60\1\x7f\0'
    imports = b'\x01' + name('env') + name(symbol) + b'\0\0'
    exports = b'\x04' + b''.join(name('aster_app_' + event) + bytes([0, index])
                                for index, event in enumerate(('init', 'start', 'stop', 'event'), 1))
    functions = bytes([4, 1, 2, 2, 3])
    code = b'\x04\x04\0\x41\0\x0b' + b'\x02\0\x0b' * 3
    wasm = b'\0asm\x01\0\0\0' + b''.join(bytes([kind, len(data)]) + data
                                        for kind, data in [(1, signature), (2, imports),
                                                           (3, functions), (7, exports), (10, code)])
    aot = b'\0aot' + struct.pack('<I', 6)
    aot += struct.pack('<II6xH8xI3xB', 0, 24, cpu, threaded, watchdog)
    aot += struct.pack('<8I', 1, 24, 0, 1, flags, 65536, 24, 512)
    manifest = json.dumps(dict(id=app, name='Test', product='aster', version=version,
                               memory=dict(initial=65536, stack=1024), target_id='riscv',
                               abi=dict(min=minimum, target=target), **fields)).encode()
    header = bytearray(64)
    struct.pack_into('<4sHH', header, 0, b'ASTP', 1, 64)
    struct.pack_into('<7I', header, 12, 64, len(manifest), 64 + len(manifest), len(wasm),
                     64 + len(manifest) + len(wasm), len(aot), machine)
    return header + manifest + wasm + aot


class CatalogCompatibility(unittest.TestCase):
    def test_handler_manifest_is_checked_before_distribution(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'handler.ast'
            path.write_bytes(package(permissions=['ipc', 'ime', 'fs', 'sd'],
                                     input_method=True, file_types=['264', 'h264']))
            self.assertTrue(check_aot(path, 'riscv')['input_method'])
            for fields in [dict(input_method=True), dict(permissions=['fs'], file_types=['nes']),
                           dict(permissions=['fs', 'sd'], file_types=['nes', 'nes']),
                           dict(permissions=['ipc', 'ipc'])]:
                with self.subTest(fields=fields), self.assertRaises(ValueError):
                    path.write_bytes(package(**fields))
                    check_aot(path, 'riscv')

    def test_removing_apps_requires_an_exact_list(self):
        old = {'kept', 'one', 'two'}
        check_removals(old, {'kept'}, {'one', 'two'})
        for current, allowed in [({'kept'}, set()), ({'kept', 'two'}, {'one', 'two'}),
                                 (set(), {'one', 'two'}), (old, {'typo'})]:
            with self.assertRaises(ValueError):
                check_removals(old, current, allowed)

    def test_views_retain_media_without_recording_or_new_abi(self):
        base = [{'id': 'touch'}]
        extra = [
            dict(id='music', abi_min=[5,0,0], requires=['media-player']),
            dict(id='record', abi_min=[5,1,0], requires=['audio-in']),
            dict(id='reader', abi_min=[5,1,0], requires=['display']),
        ]
        choices = selectors(base, extra)

        def select(abi, bits):
            for minimum, flags, apps in choices:
                if minimum <= abi and flags & bits == flags:
                    return [a['id'] for a in apps]
            return ['touch']

        media, mic, screen = 1 << 23, 1 << 5, 1
        self.assertEqual(select(0x50000, media | mic | screen), ['touch', 'music'])
        self.assertEqual(select(0x50100, media | screen), ['touch', 'music', 'reader'])
        self.assertEqual(select(0x50100, screen), ['touch', 'reader'])
        self.assertEqual(select(0x50100, media | mic | screen), ['touch', 'music', 'record', 'reader'])
        self.assertEqual(select(0x50000, screen), ['touch'])

    def test_rv32_requires_private_memory_watchdog_and_correct_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'store.ast'
            path.write_bytes(package())
            check_aot(path, 'riscv')
            for params in [dict(flags=3), dict(threaded=0), dict(machine=1), dict(cpu=94),
                           dict(watchdog=0)]:
                with self.subTest(params=params), self.assertRaises(ValueError):
                    path.write_bytes(package(**params))
                    check_aot(path, 'riscv')

    def test_reject_old_mixed_or_relabelled_packages(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'store.ast'
            for params in [dict(minimum='4.7', target='4.7.0'), dict(minimum='4.7'),
                           dict(target='6.0.0'), dict(target='5.1.0'),
                           dict(symbol='aster_app_set_framerate'), dict(argc=5)]:
                with self.subTest(params=params), self.assertRaises(ValueError):
                    path.write_bytes(package(**params))
                    check_aot(path, 'riscv')

    def test_release_gate_rejects_old_manifest_before_download(self):
        with tempfile.TemporaryDirectory() as tmp, patch('install_release_backends.urlopen') as fetch:
            sdk = Path(tmp)
            (sdk / 'release').mkdir()
            (sdk / 'release/manifest.json').write_text('{"abi":"4.7.0","tag":"sdk-v4.7.0"}')
            with self.assertRaisesRegex(ValueError, 'release manifest'):
                install(sdk)
            fetch.assert_not_called()

    def test_all_channel_layers_require_abi_five(self):
        with tempfile.TemporaryDirectory() as tmp, patch('market_views.BOARDS', ['p4-riscv']):
            root = Path(tmp)

            def blob(data):
                sha = hashlib.sha256(data).hexdigest()
                (root / ('blob-' + sha)).write_bytes(data)
                return dict(sha256=sha, bytes=len(data), url='blob-' + sha)

            setup, release = 'a' * 64, 'b' * 64
            plan = dict(board='p4', target='riscv', abi_min=0x50000, files=11,
                        market_url='https://test.invalid/aster-source.json', release=setup)
            app = dict(id='aster.demo', version='1.0.0', release=release, boards=['p4'],
                       target='riscv', abi_min=[5, 0, 0], requires=[], screens=[], permissions=[])
            catalog = dict(board='p4', target='riscv', items=[app], total=1, next=-1)
            docs = {
                'aster-source': dict(base_url='https://test.invalid/releases/test'),
                'setup-p4-riscv': plan,
                **{f'setup-{setup}-{i}': {} for i in range(10)},
                f'setup-{setup}-10': dict(kind='store', **blob(package())),
                'catalog-p4-riscv-0': dict(catalog, catalog_views=[dict(id=50, abi=0x50000)]),
                'catalog-v50-p4-riscv-0': catalog,
                f'manifest-{release}-0': dict(app, files=[blob(package('aster.demo'))], next=1),
                f'manifest-{release}-1': dict(app, files=[], next=-1),
            }
            for key, value in docs.items():
                (root / (key + '.json')).write_text(json.dumps(value))
            verify_current(root)
            for key, changed in [
                ('setup-p4-riscv', dict(abi_min=0x40700)),
                ('setup-p4-riscv', dict(market_url='https://other.invalid/aster-source.json')),
                ('catalog-p4-riscv-0', dict(catalog_views=[dict(id=50, abi=0x40700)])),
                ('catalog-v50-p4-riscv-0', dict(items=[dict(app, abi_min=[4, 7, 0])])),
                ('catalog-v50-p4-riscv-0', dict(items=[dict(app, permissions=['ime'])])),
                (f'manifest-{release}-0', dict(files=[blob(package('aster.demo', permissions=['ipc']))])),
                (f'manifest-{release}-1', dict(abi_min=[6, 0, 0])),
                (f'manifest-{release}-0', dict(files=[blob(package('aster.demo', minimum='4.7'))])),
            ]:
                path = root / (key + '.json')
                path.write_text(json.dumps(docs[key] | changed))
                with self.subTest(key=key), self.assertRaises(ValueError):
                    verify_current(root)
                path.write_text(json.dumps(docs[key]))

    def test_token_budget_includes_object_keys(self):
        self.assertEqual(tokens({'items': [{'id': 'a'}]}), 6)
