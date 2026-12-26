"""Check whole-batch version admission, including the separately installed Store."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_market_views import package
import market_views
import version_preflight


def write(path, value):
    path.write_text(json.dumps(value), encoding='utf-8')


class VersionPreflight(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.old, self.new = self.root / 'old', self.root / 'new'
        self.boards = ('first-riscv', 'second-riscv')
        for mod in (market_views, version_preflight):
            replacement = patch.object(mod, 'BOARDS', self.boards)
            replacement.start()
            self.addCleanup(replacement.stop)
        self.channel(self.old)

    def channel(self, root, *, store='0.3.6', app='0.1.2', changed=False, second='1.2.0'):
        root.mkdir(exist_ok=True)
        setup = 'a' * 64
        for i in range(10):
            write(root / f'setup-{setup}-{i}.json', dict(kind='font', index=i))
        blob = package(version=store, description='new' if changed else 'old')
        digest = hashlib.sha256(blob).hexdigest()
        (root / ('blob-' + digest)).write_bytes(blob)
        write(root / f'setup-{setup}-10.json',
              dict(kind='store', sha256=digest, bytes=len(blob), url='blob-' + digest))
        apps = [dict(id='demo.party', version=app, release=('c' if changed else 'b') * 64),
                dict(id='demo.other', version=second, release='d' * 64)]
        for item in apps:
            write(root / f"manifest-{item['release']}-0.json", dict(files=[dict(index=0)], next=-1))
        for key in self.boards:
            board = key.split('-')[0]
            write(root / f'setup-{key}.json', dict(board=board, target='riscv', release=setup, files=11))
            catalog = dict(board=board, target='riscv', items=apps, total=len(apps), next=-1)
            write(root / f'catalog-{key}-0.json', dict(catalog, catalog_views=[dict(id=47)]))
            write(root / f'catalog-v47-{key}-0.json', catalog)

    def test_all_conflicts_before_any_catalog_change(self):
        self.channel(self.new, changed=True, second='1.1.255')
        before = {f.name: f.read_bytes() for f in self.new.iterdir()}
        with self.assertRaises(ValueError) as failure:
            market_views.check_transitions(self.new, self.old)
        for board in self.boards:
            for app in ('aster.store', 'demo.party', 'demo.other'):
                self.assertIn(board + ' ' + app, str(failure.exception))
        self.assertEqual(before, {f.name: f.read_bytes() for f in self.new.iterdir()})

    def test_same_version_with_new_resource_under_reused_release_is_rejected(self):
        self.channel(self.new)
        self.assertEqual(set(market_views.check_transitions(self.new, self.old)), set(self.boards))
        write(self.new / ('manifest-' + 'd'*64 + '-0.json'), dict(files=[dict(index=0), dict(index=1)], next=-1))
        with self.assertRaisesRegex(ValueError, 'demo.other'):
            market_views.check_transitions(self.new, self.old)

    def test_store_downgrade_rejected_and_check_only_never_rewrites(self):
        self.channel(self.new, store='0.3.5', app='0.1.3')
        with self.assertRaisesRegex(ValueError, 'aster.store.*downgrade'):
            market_views.check_transitions(self.new, self.old)
        self.channel(self.new, store='0.3.7', app='0.1.3', changed=True)
        with patch.object(market_views, 'validate_export') as export, \
                patch.object(market_views, 'verify_current') as checks:
            market_views.finalize(self.new, self.old, check_only=True)
        self.assertEqual(export.call_count, 2)
        checks.assert_called_once_with(self.new)
        self.assertFalse((self.new / 'SHA256SUMS').exists())

    def test_local_newer_version_blocks_public_candidate(self):
        self.assertIsNone(market_views.version_conflict('1.2', '1.2.0', True))
        self.assertIsNotNone(market_views.version_conflict('1.2', '1.2.0', False))
        catalog = self.root / 'publication.json'
        write(catalog, dict(schema=1, apps=['Party', 'Other']))
        installed = self.root / 'installed.json'
        write(installed, dict(apps={'demo.party': '0.2.3'}))
        dist = self.root / 'dist'
        (dist / 'riscv').mkdir(parents=True)

        def stage(name, app, version):
            project = self.root / name
            project.mkdir(exist_ok=True)
            (project / 'app.toml').write_text(
                f'[app]\nid="{app}"\nversion="{version}"\nabi="5.0.0"\nabi_min="5.0"\n')
            if name != 'AppStore':
                (project / 'store.toml').write_text(
                    f'schema=1\nid="{app}"\n[[variants]]\ntarget="riscv"\n')
            (dist / 'riscv' / (app + '.ast')).write_bytes(package(app, version=version))

        def audit(local=None):
            return version_preflight.audit(self.old, self.root, catalog, dist, local)['blocked']

        stage('AppStore', 'aster.store', '0.3.6')
        stage('Party', 'demo.party', '0.1.2')
        stage('Other', 'demo.other', '1.2.0')
        self.assertEqual(audit(), ['aster.store', 'demo.other', 'demo.party'])
        stage('AppStore', 'aster.store', '0.3.7')
        stage('Party', 'demo.party', '0.1.3')
        stage('Other', 'demo.other', '1.2.1')
        self.assertEqual(audit(), [])
        self.assertEqual(audit(version_preflight.inventory(installed)), ['demo.party'])
        stage('Party', 'demo.party', '0.2.4')
        self.assertEqual(audit(version_preflight.inventory(installed)), [])
        (dist / 'riscv/demo.party.ast').write_bytes(package('demo.party', version='0.1.3'))
        self.assertEqual(audit(), ['demo.party'])

    def test_first_release_checks_the_expected_package_without_a_previous_version(self):
        catalog = self.root / 'first.json'
        write(catalog, dict(schema=1, apps=['First']))
        dist = self.root / 'dist'
        (dist / 'riscv').mkdir(parents=True)
        for name, app in [('First', 'demo.first'), ('AppStore', 'aster.store')]:
            project = self.root / name
            project.mkdir()
            (project / 'app.toml').write_text(
                f'[app]\nid="{app}"\nversion="1.0.0"\nabi="5.0.0"\nabi_min="5.0"\n')
        (self.root / 'First/store.toml').write_text(
            'schema=1\nid="demo.first"\n[[variants]]\ntarget="riscv"\n'
            '[[variants]]\ntarget="wasm"\nboards=["aster.simulator"]\n')
        (dist / 'riscv/aster.store.ast').write_bytes(package())

        def first():
            report = version_preflight.audit(self.old, self.root, catalog, dist)
            return report['blocked'], report['projects']['demo.first']

        blocked, item = first()
        self.assertEqual(blocked, ['demo.first'])
        self.assertIsNone(item['published'])
        self.assertEqual(item['targets'], {'riscv': ['first', 'second']})
        self.assertIn('demo.first.ast', item['conflicts'][0])
        path = dist / 'riscv/demo.first.ast'
        path.write_bytes(package('demo.first', supported_boards=['first']))
        self.assertIn('excludes', first()[1]['conflicts'][0])
        path.write_bytes(package('demo.first'))
        self.assertEqual(first()[0], [])

    def test_current_variants_include_new_targets_and_filter_screens(self):
        channel = [dict(board='first', target='riscv', width=480, height=480),
                   dict(board='second', target='riscv', width=460, height=460),
                   dict(board='third', target='xtensa', width=240, height=320)]
        app = dict(id='demo.party')
        path = self.root / 'store.toml'
        path.write_text('schema=1\nid="demo.party"\n[[variants]]\ntarget="riscv"\n'
                        'screens=[[480,480]]\n[[variants]]\ntarget="xtensa"\n'
                        'boards=["third"]\nscreens=[[320,240]]\n')
        self.assertEqual(version_preflight.publication_targets(self.root, app, channel),
                         {'riscv': {'first'}, 'xtensa': {'third'}})
        self.assertEqual(version_preflight.publication_targets(self.root, dict(id='aster.store'), channel),
                         {'riscv': {'first', 'second'}, 'xtensa': {'third'}})
        with self.assertRaisesRegex(ValueError, 'excludes'):
            version_preflight.publication_targets(self.root, dict(app, supported_boards=['first']), channel)
        path.write_text('schema=1\nid="demo.party"\n[[variants]]\ntarget="riscv"\nboards=["other"]\n')
        with self.assertRaisesRegex(ValueError, 'no compatible native variant'):
            version_preflight.publication_targets(self.root, app, channel)
