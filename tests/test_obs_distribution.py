import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import obs_distribution as obs
import publish_market
import install_release_backends as backends


class SdkReleaseSelection(unittest.TestCase):
    def test_sdk_patch_and_abi_are_independent(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / 'release').mkdir()
            (root / 'contract').mkdir()
            api = {'abi': '5.0.0', 'imports': {'env': list(backends.DOMAINS)},
                   'domains': dict.fromkeys(backends.DOMAINS),
                   'signatures': dict.fromkeys(backends.DOMAINS, '(iiiiii)i')}
            (root / 'contract/api.json').write_text(json.dumps(api))
            path = root / 'release/manifest.json'
            base = {'abi': '5.0.0', 'tag': 'sdk-v5.0.0'}
            patch_version = dict(base, sdk_version='5.0.1', tag='sdk-v5.0.1')
            for manifest in (base, patch_version):
                path.write_text(json.dumps(manifest))
                self.assertEqual(backends.release_manifest(root), manifest)
            for bad in (dict(base, tag='sdk-v5.0.1'), dict(patch_version, abi='5.0.1'),
                        dict(base, sdk_version='5.1.0', tag='sdk-v5.1.0'),
                        dict(base, sdk_version='5.0.00', tag='sdk-v5.0.00')):
                path.write_text(json.dumps(bad))
                with self.assertRaisesRegex(ValueError, 'published SDK'):
                    backends.release_manifest(root)


class OBSPublication(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.origin = 'https://bucket.obs.cn-south-1.myhuaweicloud.com'
        (self.root / 'aster-source.json').write_text(
            json.dumps(
                {
                    'schema': 1,
                    'kind': 'aster-static-source',
                    'base_url': self.origin + '/releases/test-1',
                }
            )
        )
        (self.root / 'blob-test').write_bytes(b'public fixture')
        (self.root / 'SHA256SUMS').write_text(
            ''.join(
                hashlib.sha256(p.read_bytes()).hexdigest() + '  ' + p.name + '\n'
                for p in sorted(self.root.iterdir())
            )
        )
        self.calls = []
        self.client = SimpleNamespace(
            getObjectMetadata=lambda *args: SimpleNamespace(status=404),
            putFile=lambda bucket, key, path: (
                self.calls.append(key) or SimpleNamespace(status=200)
            ),
        )

    def tearDown(self):
        self.temp.cleanup()

    def publish(self, verifier=lambda *args: None):
        with patch('builtins.print'), patch.object(obs, 'check_market'):
            obs.publish(
                self.client, 'bucket', self.root, 'owner/repo', 'test-1', self.origin, verifier
            )

    def test_incompatible_market_never_uploads(self):
        with patch.object(obs, 'release_manifest', side_effect=ValueError('SDK mismatch')):
            with self.assertRaisesRegex(ValueError, 'SDK mismatch'):
                obs.publish(self.client, 'bucket', self.root, 'owner/repo', 'test-1', self.origin)
            with patch.object(publish_market, 'sdk_tools'), patch.object(publish_market, 'urlopen') as fetch:
                for phase in ('stage', 'activate'):
                    with self.assertRaisesRegex(ValueError, 'SDK mismatch'):
                        publish_market.publish(self.client, self.root, self.root / 'old', phase)
                fetch.assert_not_called()
        self.assertEqual(self.calls, [])

    def test_switches_channel_only_after_immutable_release(self):
        self.publish()
        self.assertEqual(
            self.calls[-2:], ['releases/test-1/aster-source.json', 'aster-source.json']
        )

    def test_generic_command_cannot_switch_the_official_bucket(self):
        with patch.object(obs, 'check_market'), self.assertRaisesRegex(ValueError, 'publish_market'):
            obs.publish(self.client, 'aster-releases', self.root, 'owner/repo',
                        'test-1', self.origin)
        self.assertEqual(self.calls, [])

    def run_transition(self, *, first=True, active=False, phase='activate', status=404,
                       moved=False, verify_error=False):
        prior = self.root / 'previous'
        prior.mkdir()
        before = b'previous source'
        marker = 'aster-source.json'
        channel = 'aster-source-v5.json'
        (prior / marker).write_bytes(before)
        (prior / 'SHA256SUMS').write_bytes(b'')
        url = publish_market.ORIGIN + '/' + (channel if active else marker)
        (prior / 'setup-board-riscv.json').write_text(json.dumps({'market_url': url}))
        def get(request, timeout):
            self.assertEqual(request.full_url, url)
            return io.BytesIO(b'moved' if moved else before)
        def head(bucket, key):
            self.assertEqual(bucket, 'aster-releases')
            return SimpleNamespace(status=status if key == channel else 404)
        self.client.getObjectMetadata = head
        checked = []
        def verify(url, path):
            checked.append(url)
            if verify_error:
                raise RuntimeError('failed verification')
        with patch.object(publish_market, 'check_market'), patch.object(
            publish_market, 'urlopen', side_effect=get
        ), patch.object(obs.sdk_tools(), 'validate_export'), patch.object(
            publish_market, 'verify_public', side_effect=verify
        ), patch.object(publish_market.time, 'sleep'), patch('builtins.print'):
            publish_market.publish(self.client, self.root, prior, phase, first=first)
        return checked

    def test_first_stage_never_writes_a_mutable_channel(self):
        self.run_transition(phase='stage')
        self.assertTrue(all(k.startswith('releases/' + self.root.name + '/') for k in self.calls))
        self.assertEqual(self.calls[-1], 'releases/' + self.root.name + '/aster-source.json')

    def test_first_activation_only_writes_the_new_key(self):
        verified = self.run_transition()
        self.assertEqual(self.calls, ['aster-source-v5.json'])
        self.assertEqual([u.rsplit('/', 1)[1] for u in verified],
                         ['aster-source.json', 'SHA256SUMS', 'aster-source-v5.json'])

    def test_subsequent_activation_requires_the_abi5_predecessor(self):
        self.run_transition(first=False, active=True, status=200)
        self.assertEqual(self.calls, ['aster-source-v5.json'])

    def test_old_snapshot_cannot_be_used_as_a_regular_update(self):
        with self.assertRaisesRegex(ValueError, 'different channel'):
            self.run_transition(first=False)
        self.assertFalse(self.calls)

    def test_first_activation_refuses_existing_key(self):
        with self.assertRaisesRegex(ValueError, 'already exists'):
            self.run_transition(status=200)
        self.assertFalse(self.calls)

    def test_first_activation_rejects_moved_reference(self):
        with self.assertRaisesRegex(ValueError, 'moved'):
            self.run_transition(moved=True)
        self.assertFalse(self.calls)

    def test_missing_snapshot_never_activates(self):
        with self.assertRaisesRegex(RuntimeError, 'failed verification'):
            self.run_transition(verify_error=True)
        self.assertFalse(self.calls)

    def test_public_read_failure_keeps_channel_untouched(self):
        def fail(*args):
            raise RuntimeError('read failed')

        with self.assertRaises(RuntimeError):
            self.publish(fail)
        self.assertNotIn('aster-source.json', self.calls)

    def test_existing_tag_is_not_overwritten(self):
        self.client.getObjectMetadata = lambda *args: SimpleNamespace(status=200)
        with self.assertRaises(ValueError):
            self.publish()
        self.assertEqual(self.calls, [])

    def test_modified_local_export_never_uploads(self):
        (self.root / 'blob-test').write_bytes(b'changed')
        with self.assertRaises(ValueError):
            self.publish()
        self.assertEqual(self.calls, [])

    def test_credential_parser_and_error_redaction(self):
        credential = self.root / 'credentials.csv'
        credential.write_text('Access Key Id,Secret Access Key\nfixture-ak,fixture-sk\n')
        self.assertEqual(obs.credentials(credential), ('fixture-ak', 'fixture-sk'))
        with (
            patch.object(obs, '_main', side_effect=RuntimeError('private detail')),
            patch('builtins.print') as output,
        ):
            self.assertEqual(obs.main([]), 1)
        self.assertNotIn('private detail', str(output.call_args_list))
