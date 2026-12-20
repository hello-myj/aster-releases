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

## Publish

Open Actions → **Publish static Aster distribution** → **Run workflow**.
The GitHub mirror defaults to the SDK 4.5.0 commit for compatibility with older
RV32 loaders. Leave `sdk_ref` blank to use this default. CI uses a mock OBS
client for its tests. Only the separate OBS activation command switches the
device channel.
The workflow builds and verifies the RISC-V and Xtensa packages, exports static JSON and
content-addressed payloads, uploads a draft, then publishes it as the latest release.
If building/uploading fails, the prior latest release stays available. A rerun uses
a different tag. Do not overwrite existing assets.

For local export, use `aster-apps/tools/prepare-publication.py`; uploading uses
`aster-sdk/tools/aster.py distribute publish` with an operator `gh` login. Devices
never use the GitHub REST API or embed a token.

[publication.json](publication.json) selects 18 applications for the OBS market. The [December 20 release](docs/obs-distribution.md#store-035-and-abi-specific-catalogs-2026-12-20) installs Store 0.3.5 separately. With the 4.7 firmware and Store 0.3.5, the full catalogs are:

| Device | Apps | Included |
| --- | ---: | --- |
| OSPTEK P4C5 | 18 | All projects in the publication list |
| LCKFB ESP32-S3 | 7 | TouchTest, GoldMiner, GoldMinerParty, OutRun, PixelWheels, PAL, Xiangqi |
| FAKE POD NANO PRO | 5 | TouchTest, HiFiPlayer, NovelReader, VoiceRecorder, TidalRecords |

The base and extended catalogs remain available to older clients. Updating the firmware alone does not replace an installed Store. Store 0.3.4 can check for an update in Settings on firmware that supports self-installation. Earlier clients and the original 4.5.0 firmware require a serial Store upgrade or compatible firmware.

For OBS use the staged [market instructions](docs/obs-distribution.md#store-035-and-abi-specific-catalogs-2026-12-20). The separate GitHub mirror workflow publishes only TouchTest. Its 1,000-asset limit is below the size of this market snapshot.

## Limits and licensing

A GitHub release currently exports at most 1,000 assets, each below 2 GiB. Large game
resource trees may need a future bundled-resource format or separate channels.
The current channel publishes system fonts, Store and the compatible apps listed above. Font notices
and project licenses remain in their source repositories; retain those licenses
when redistributing downloaded files. GitHub hosting terms also apply.
