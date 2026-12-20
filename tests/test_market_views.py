import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from market_views import check_aot, check_removals, selectors, tokens


class CatalogCompatibility(unittest.TestCase):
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
            dict(id='music', abi_min=[4,5,0], requires=['media-player']),
            dict(id='record', abi_min=[4,7,0], requires=['audio-in']),
            dict(id='reader', abi_min=[4,7,0], requires=['display']),
        ]
        choices = selectors(base, extra)

        def select(abi, bits):
            for minimum, flags, apps in choices:
                if minimum <= abi and flags & bits == flags:
                    return [a['id'] for a in apps]
            return ['touch']

        media, mic, screen = 1 << 23, 1 << 5, 1
        self.assertEqual(select(0x40500, media | mic | screen), ['touch', 'music'])
        self.assertEqual(select(0x40700, media | screen), ['touch', 'music', 'reader'])
        self.assertEqual(select(0x40700, screen), ['touch', 'reader'])
        self.assertEqual(select(0x40700, media | mic | screen), ['touch', 'music', 'record', 'reader'])
        self.assertEqual(select(0x40300, media | mic | screen), ['touch'])

    def test_rv32_requires_private_memory_watchdog_and_correct_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp) / 'store.ast'
            manifest = json.dumps(dict(abi={'min':'4.7','target':'4.7.0'}, target_id='riscv')).encode()
            for flags, threaded, target, watchdog in [(1,4,2,128), (3,4,2,128), (1,0,2,128),
                                                        (1,4,1,128), (1,4,2,0)]:
                aot = b'\0aot' + struct.pack('<I',6)
                aot += struct.pack('<II16xI3xB',0,24,threaded,watchdog)
                aot += struct.pack('<8I',1,24,0,1,flags,65536,24,512)
                header = bytearray(64)
                struct.pack_into('<II',header,12,64,len(manifest))
                struct.pack_into('<III',header,28,64+len(manifest),len(aot),target)
                package.write_bytes(header + manifest + aot)
                if (flags, threaded, target, watchdog) == (1,4,2,128):
                    check_aot(package, 'riscv')
                else:
                    with self.assertRaises(ValueError):
                        check_aot(package, 'riscv')

    def test_token_budget_includes_object_keys(self):
        self.assertEqual(tokens({'items': [{'id': 'a'}]}), 6)
