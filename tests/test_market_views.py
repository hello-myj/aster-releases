import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from market_views import check_legacy, selectors, tokens


class CatalogCompatibility(unittest.TestCase):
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

    def test_bootstrap_rv32_rejects_private_memory_and_non_threaded_builds(self):
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp) / 'store.ast'
            for flags, threaded, target, limit in [(3,4,2,128), (1,4,2,128),
                                                      (3,0,2,128), (3,4,1,128), (3,4,2,129)]:
                aot = b'\0aot' + struct.pack('<I',6)
                aot += struct.pack('<II4x12xI4x',0,24,threaded)
                aot += struct.pack('<8I',1,24,0,1,flags,65536,24,limit)
                package.write_bytes(bytes(28) + struct.pack('<III',64,len(aot),target) + bytes(24) + aot)
                if (flags, threaded, target, limit) == (3,4,2,128):
                    check_legacy(package, 'riscv')
                else:
                    with self.assertRaises(ValueError):
                        check_legacy(package, 'riscv')

    def test_token_budget_includes_object_keys(self):
        self.assertEqual(tokens({'items': [{'id': 'a'}]}), 6)
