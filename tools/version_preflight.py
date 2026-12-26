#!/usr/bin/env python3
"""Offline preflight of a release batch against a published snapshot and optional app inventory."""
import argparse
import json
from pathlib import Path
import sys
import tomllib

from market_views import (
    ABI, BOARDS, ORIGIN, REPO, ROOT, check_aot, digest_file, full_catalog,
    numeric_version, read, store_record, validate_export, version_conflict,
)


def inventory(path):
    """Read app versions only. Ignore unrelated fields in a device backup."""
    doc = read(path)
    items = doc.get('apps', doc)
    if not isinstance(items, dict):
        raise ValueError('Expected an object mapping app IDs to installed versions')
    for version in items.values():
        numeric_version(version)
    return items


def publication_targets(project, app, channel):
    """Map this batch's CPU targets to their intended channel boards."""
    if app['id'] == 'aster.store':
        # Bootstrap packages are independent of the application catalog.
        variants = [{'target': cpu} for cpu in {p['target'] for p in channel}]
    else:
        path = project / 'store.toml'
        if path.is_symlink():
            raise ValueError('Unexpected store.toml symlink')
        config = tomllib.loads(path.read_text(encoding='utf-8-sig'))
        if config.get('schema') != 1 or config.get('id') != app['id']:
            raise ValueError('store.toml schema or ID differs from project')
        variants = config['variants']
    declared = app.get('supported_boards', [])
    targets = {}
    for variant in variants:
        cpu = variant['target']
        boards = variant.get('boards', [])
        screens = variant.get('screens', [])
        for plan in channel:
            board = plan['board']
            if cpu != plan['target'] or (boards and board not in boards):
                continue
            if declared and board not in declared:
                if boards or app['id'] == 'aster.store':
                    raise ValueError(f'supported_boards excludes publication board {board}')
                continue
            if screens:
                size = [plan['width'], plan['height']]
                if size not in screens and size[::-1] not in screens:
                    continue
            targets.setdefault(cpu, set()).add(board)
    if not targets:
        raise ValueError('no compatible native variant for this channel')
    return targets


def audit(previous, apps, catalog, packages=None, installed=None):
    """This batch consists of new builds, so every prior version must advance."""
    baseline, channel = {}, []
    for board in BOARDS:
        plan = read(previous / f'setup-{board}.json')
        if f"{plan['board']}-{plan['target']}" != board:
            raise ValueError(f'Unexpected channel profile: {board}')
        channel.append(plan)
        prior = full_catalog(previous, board, snapshot=True)
        for item in [*prior, store_record(previous, plan)]:
            entry = baseline.setdefault(item['id'], {})
            if board in entry:
                raise ValueError(f"Duplicate prior app: {board} {item['id']}")
            entry[board] = item['version']

    projects = read(catalog)
    if projects.get('schema') != 1 or not isinstance(projects.get('apps'), list) or not projects['apps']:
        raise ValueError('Invalid publication catalog')
    records = {}
    for name in [*projects['apps'], 'AppStore']:
        path = (apps / name / 'app.toml').resolve(strict=True)
        if not path.is_relative_to(apps.resolve()):
            raise ValueError('Project outside app root')
        app = tomllib.loads(path.read_text(encoding='utf-8-sig'))['app']
        app_id, version = app['id'], app['version']
        if app_id in records or (name == 'AppStore') != (app_id == 'aster.store'):
            raise ValueError(f'Duplicate or invalid project identity: {app_id}')
        numeric_version(version)
        prior = baseline.get(app_id, {})
        published = max(prior.values(), key=numeric_version, default=None)
        local = (installed or {}).get(app_id)
        reasons = []
        if app.get('abi') != ABI or app.get('abi_min') != ABI.rsplit('.', 1)[0]:
            reasons.append('incorrect ABI')
        for label, old in [('published', published), ('installed', local)]:
            if old is not None and version_conflict(old, version, False):
                reasons.append(f'{label} {old} >= candidate {version}')
        checked, targets = {}, {}
        if packages:
            try:
                targets = publication_targets(path.parent, app, channel)
            except (ValueError, OSError, KeyError) as error:
                reasons.append(f'publication targets: {error}')
            for target in sorted(targets):
                pkg = (packages / target / (app_id + '.ast')).resolve()
                if not pkg.is_relative_to((packages / target).resolve()):
                    raise ValueError('Package outside target directory')
                try:
                    manifest = check_aot(pkg, target)
                    if manifest['id'] != app_id or manifest['version'] != version:
                        raise ValueError('package ID/version differs from source')
                    allowed = manifest.get('supported_boards', [])
                    if allowed and not targets[target].issubset(allowed):
                        raise ValueError('package excludes a publication board')
                    checked[target] = digest_file(pkg)
                except (ValueError, OSError, KeyError) as error:
                    reasons.append(f'{target}: {error}')
        records[app_id] = dict(project=name, version=version, published=published, installed=local,
                               targets={t: sorted(boards) for t, boards in sorted(targets.items())},
                               packages=checked, conflicts=reasons)
    return dict(abi=ABI, projects=records,
                blocked=sorted(key for key, item in records.items() if item['conflicts']))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('previous', type=Path, help='previous immutable OBS export')
    parser.add_argument('--apps', type=Path, required=True, help='ABI 5 application source root')
    parser.add_argument('--catalog', type=Path, default=ROOT / 'publication.json')
    parser.add_argument('--packages', type=Path, help='also verify <root>/<target>/<app-id>.ast')
    parser.add_argument('--installed', type=Path, help='JSON map of app ID to version, optionally under apps')
    args = parser.parse_args(argv)
    validate_export(args.previous, REPO, args.previous.name, ORIGIN)
    report = audit(args.previous, args.apps, args.catalog, args.packages,
                   inventory(args.installed) if args.installed else None)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return int(bool(report['blocked']))


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, KeyError, ValueError) as error:
        sys.exit(f'Invalid preflight input: {error}')
