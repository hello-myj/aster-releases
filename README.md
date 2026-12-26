# Aster public distribution

Free, anonymous device downloads for the Aster firmware and application ecosystem.
Source code remains in `hello-myj/aster-firmware`, `aster-sdk` and `aster-apps`.
This repository contains publishing automation and documentation, not a running backend.

First boot installs the board-specific Store and shared fonts. Applications such as Aster Music have their own versions and compatibility rules. Developers can install their own builds directly over serial using the [SDK](https://github.com/hello-myj/aster-sdk).

Device source URL:

```text
https://aster-releases.obs.cn-south-1.myhuaweicloud.com/aster-source.json
```

The OBS channel is published with this repository's `tools/obs_distribution.py`.
Credentials stay outside repositories. All immutable release files are uploaded
and anonymously read back with SHA256 verification before the root channel entry
is switched. See `docs/obs-distribution.md` for local export/publication.
The GitHub workflow below remains a separate mirror and is not automatically
synchronized to OBS. Its channel is still available at
`https://github.com/hello-myj/aster-releases/releases/latest/download/aster-source.json`.

Each immutable release contains the full SD fonts, matching RISC-V/Xtensa Store
packages, the selected application catalog, icons and independent resource files.
SHA256SUMS lists the assets. The source descriptor pins metadata/downloads to one
release so an update cannot mix pages or switch resource versions mid-install.
Public assets contain no Wi-Fi credentials, personal tokens or device identifiers.

## ABI 5.0.0 preview

Use a local SDK checkout with the six service domains in `contract/api.json`.
The following checks run offline. Set `ASTER_SDK` if the SDK is outside `../aster-sdk`.

```sh
python -m unittest discover -s tests -v
python tools/market_views.py "$P4_PACKAGES" --verify-packages riscv
python tools/market_views.py "$XTENSA_PACKAGES" --verify-packages xtensa
python tools/market_views.py "$EXPORTED_SNAPSHOT" --verify-only
```

Package checks read every `.ast` directly in the specified directory. Snapshot
checks require all three board profiles. Both check WASM imports and signatures,
native targets and the RV32 private-memory watchdog profile. Snapshot verification
also checks the permissions displayed in every catalog view against each package,
including IPC and input method access. The SDK checks application handler declarations.

### Offline upgrade checks

For an ABI migration that rebuilds every app, compare the source manifests in the
application checkout and the separate bootstrap Store with a local copy of the
previous complete OBS snapshot. Use the original snapshot directory name. The
first two commands below expect every selected version to advance. They print
one JSON report listing all conflicts and exit with status 1 if any are found.

```sh
python tools/version_preflight.py "$PREVIOUS" --apps "$APPS"
python tools/version_preflight.py "$PREVIOUS" --apps "$APPS" --packages "$PACKAGES" --installed "$INVENTORY"
python tools/market_views.py "$EXPORTED_SNAPSHOT" "$PREVIOUS" --check-only
```

`--packages` is optional. The current project's `store.toml` variants,
`app.toml` board restrictions and the channel's board, CPU and screen
profiles determine which native packages are required, including for first
releases. The Store needs every CPU in the channel. Multiple boards may use
one `<root>/<target>/<id>.ast`. Missing native packages, incompatible board
restrictions and projects with no matching native variant fail the check.
Simulator-only variants are excluded. The previous snapshot supplies version
floors, and each package must match the ABI, AOT, ID and candidate version.
`--installed` is an optional local JSON map of app IDs to versions, also
accepted under an `apps` key. A board with a newer private build must keep
that build and its data. For example, a public 0.1.3 upgrade from 0.1.2
cannot replace a local 0.2.3. Do not relabel an older source line to clear
this check.

The last command verifies the actual export without rewriting its files.
It applies the same removal, font and upgrade rules as catalog generation.
An unchanged release may keep its version. A different application release,
changed package or resource descriptors under a reused release ID, or a
different Store package requires a newer version. Comparison uses numeric
version components, so `1.2` and `1.2.0` are equal. The bootstrap Store
version comes from the package itself, independently of the font version.

The GitHub workflow still pins the last published SDK. Its release manifest
fails the 5.0.0 gate, as does the OBS publisher with that SDK. Before publishing,
pin the verified SDK release commit with the Linux archive digest and both
compiler hashes. Use reachable matching firmware and application commits,
increment Store and changed app versions, and rebuild all targets. Validate
the export and P4C5 installation before switching any channel. An earlier
snapshot supplies inventory and fonts for comparison only. The Store update
tests need two ABI 5.0 snapshots with different versions.

## Published channel

The GitHub mirror builds Store and TouchTest, verifies both architectures and
uploads a draft before switching the latest release. Failed builds leave the
previous release available. Reruns use fresh tags. Only the separate OBS
activation command switches the device channel.

[publication.json](publication.json) selects 16 applications for the OBS market. The [December 20 release](docs/obs-distribution.md#store-036-and-sdk-470) installs Store 0.3.6 separately. With the 4.7 firmware and Store 0.3.6, the full catalogs are:

| Device | Apps | Included |
| --- | ---: | --- |
| OSPTEK P4C5 | 16 | All projects in the publication list |
| LCKFB ESP32-S3 | 7 | TouchTest, GoldMiner, GoldMinerParty, OutRun, PixelWheels, PAL, Xiangqi |
| FAKE POD NANO PRO | 5 | TouchTest, HiFiPlayer, NovelReader, VoiceRecorder, TidalRecords |

The current Store and applications require firmware ABI 4.7. Upgrade firmware first. On firmware 4.7, open Settings in Store 0.3.4 or 0.3.5 and check for Store updates. Updating firmware alone does not replace an installed Store.

For OBS use the staged [market instructions](docs/obs-distribution.md#store-036-and-sdk-470). The separate GitHub mirror workflow publishes only TouchTest. Its 1,000-asset limit is below the size of this market snapshot.

## Limits and licensing

A GitHub release currently exports at most 1,000 assets, each below 2 GiB. Large game
resource trees may need a future bundled-resource format or separate channels.
The current channel publishes system fonts, Store and the compatible apps listed above. Font notices
and project licenses remain in their source repositories; retain those licenses
when redistributing downloaded files. GitHub hosting terms also apply.
