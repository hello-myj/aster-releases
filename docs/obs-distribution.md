# OBS static distribution

This preview validates ABI 5.0.0 locally. See the [offline checks and release
prerequisites](../README.md#abi-500-preview). The publication commands below
describe the earlier published channel and require its matching source revisions.

The SDK exports the same board-filtered static protocol to an HTTPS bucket.
GitHub export/publishing remains available. An OBS deployment uses:

- `aster-source.json`: mutable public channel entry.
- `releases/<tag>/`: complete immutable release, including metadata, SHA256SUMS,
  content-addressed fonts/packages/resources, icons and source/license notices.

Use standard storage and public read/private write. Configure credentials only
on the publishing machine (or in CI secrets), never in source or device files.
The device requires no account or storage key.

## Store 0.3.6 and SDK 4.7.0

The [current market](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-20261220-impact/SHA256SUMS) lists 16 apps for P4C5, 7 for LCKFB S3 and 5 for FAKE POD. Only [ChromaImpact](https://github.com/hello-myj/aster-apps/tree/896532af6f4c2f2fd575747bcc66905444bf0a22/ChromaImpact) remains in the Chroma series. All retained packages, Store 0.3.6, fonts and existing immutable snapshots are unchanged.

For a deliberate removal, take the project out of `publication.json` and pass `--delist APP_ID` to `market_views.py` once per retired ID for that transition only. The tool compares the catalog against the preceding snapshot for each board. Unexpected omissions, IDs that remain available and unknown removal requests stop the export.

Use firmware 4.7.0 before installing from this channel. The initial [SDK 4.7.0 snapshot](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-20261220-sdk470/SHA256SUMS) contains Store 0.3.6, 18 P4C5 apps, 7 LCKFB S3 apps and 5 FAKE POD apps. The 10 existing CPFont files are unchanged. Resource version 1.3.0 identifies the bootstrap.

The [APP source](https://github.com/hello-myj/aster-apps/tree/e4723e56fdd49f1e806531fdf53968759db074d1) uses ABI 4.7. The migration rebuilt Store, TouchTest, Xiangqi, HiFiPlayer and PAL from source. Both PAL targets use 0.13.2. The other target variants requiring a toolchain update were recompiled from their verified WASM payloads with the corresponding SDK 4.7 compiler. Already current packages kept their bytes and versions. The GitHub mirror builds the Store and TouchTest independently from the same SDK release.

### Prepare the current market

Use a new snapshot directory and tag. Keep the previous verified snapshot for comparison. Build with the official SDK 4.7.0 compilers and the project-specific scripts. For isolated build outputs, keep the paths from each project’s store.toml under "$PACKAGES/<project>" and keep external resources in the project directories. Run these commands from this repository with the sibling SDK, applications, firmware and simulator source trees available.

```sh
python ../aster-apps/tools/prepare-publication.py --catalog publication.json --skip-build \
  --store-dist "$PACKAGES/AppStore/dist" --package-root "$PACKAGES" --resource-version 1.3.0 \
  --origin https://aster-releases.obs.cn-south-1.myhuaweicloud.com --tag "$TAG" --output "build/$TAG"
python tools/market_views.py "build/$TAG" "build/$PREVIOUS"
node tools/test-store-flows.cjs "build/$PREVIOUS" "build/$TAG" local
python tools/publish_market.py stage "build/$TAG" "build/$PREVIOUS" --credentials-file "$OBS_CSV"
node tools/test-store-flows.cjs "build/$PREVIOUS" "build/$TAG" stage
python tools/publish_market.py activate "build/$TAG" "build/$PREVIOUS" --credentials-file "$OBS_CSV"
node tools/test-store-flows.cjs "build/$PREVIOUS" "build/$TAG" live
```

Include source archives and notices before staging, and regenerate SHA256SUMS after adding files. The exporter checks the APP ABI, AOT target, RV32 private memory, watchdog and unchanged fonts. Test the staged URL before activating. Only the live test uses the public root descriptor.

## Choose the update

A bootstrap Store change affects the Store downloaded during first boot. Updating a catalog application changes its entry for compatible boards. When updating only the Store, compare the preceding per-board catalogs, application release IDs and font digests before switching the channel. Verify the Store ID, version and AOT target from the publicly downloaded package for each board. The public descriptor resolves the active snapshot; dated entries below record earlier snapshots.

## Build and export

From the workspace, first build the selected APPS projects using their individual
build tools and resource preparation steps. Then verify/export those packages:

```sh
python aster-apps/tools/prepare-publication.py \
  --tag obs-YYYYMMDD-N --output aster-apps/build/publication/obs-YYYYMMDD-N \
  --catalog aster-releases/publication.json --skip-build \
  --origin https://aster-releases.obs.cn-south-1.myhuaweicloud.com
```

Alternatively, export already staged releases with `aster distribute export`,
passing `--origin` and the usual setup/store data, repository, tag and boards.
Origin must be a plain HTTPS bucket origin, without credentials/query/fragment.

## Publish

From the `aster-releases` checkout, install `pip install -r requirements-obs.txt`.
The SDK is found in the sibling `aster-sdk` checkout by default. Set `ASTER_SDK`
to its checkout path for another layout (for example `build/aster-sdk` in CI).

```sh
python tools/obs_distribution.py --output /path/to/export --tag obs-YYYYMMDD-N \
  --bucket aster-releases --region cn-south-1 \
  --credentials-file /private/path/credentials.csv
```

Or omit `--credentials-file` and set `OBS_ACCESS_KEY_ID` and
`OBS_SECRET_ACCESS_KEY` in the environment. Credential values are never command
arguments or printed. Do not enable SDK debug logging on a credentialed publisher.

The publisher validates every local checksum before network writes, refuses an
already completed release tag, uploads each file and anonymously downloads it
to verify full size and SHA256. Only after all files pass does it PUT the root
`aster-source.json`. Readback itself consumes public download traffic.

If a release fails, use a fresh tag. Failed staging prefixes can be removed by
the operator later; the publisher does not delete existing releases. If the
last PUT succeeds but its verification fails, inspect the channel before retrying.
Rollback consists of republishing a prior verified release's source descriptor
to the root entry, while leaving immutable release files in place.

## Device checks

Use HTTPS with certificate verification. OBS Guangzhou currently chains to
GlobalSign Root CA - R3; firmware includes that public root alongside existing
GitHub roots. Existing devices retain their saved source until explicitly changed;
fresh firmware uses the OBS channel as the first-boot default. Existing local HTTP
resource servers and GitHub channels still work.

Firmware defaults and PEM trust roots are configurable in
`aster-firmware/config/distribution.json`; see that repository's
`docs/distribution-config.md`. Store defaults come from its `app.toml`, not C code.

Validate on each supported board: time synchronization, catalog hardware filtering, Range
206/Content-Range, actual payload SHA256, Store install and an AOT app launch.
Passing desktop upload/readback does not establish hardware compatibility.

## Early public snapshots (2026-11-13 to 2026-11-15)

The `obs-20261115-xiangqi021` snapshot contained Store 0.3.1. Xiangqi 0.2.1 is included for P4 480×480 and portrait lckfb 240×320 (8 P4 / 6 lckfb catalog entries). All 871 objects passed anonymous full size/SHA256 readback before channel publication; both Xiangqi packages also passed Range 206 validation. Both boards were installed and loaded their OBS catalogs using AOT. The three-size real-WASM UI test covers initial URL prefix visibility, single-step caret movement, long-press acceleration, release/drag-out cancellation, source persistence, size units and download speed. Static download validation and pagination tests also passed. All publication objects passed anonymous full readback before switching the root descriptor.


Published `obs-20261114-apps2` to the Guangzhou bucket with Store 0.2.3. The
catalog is exclusively from `aster-apps`: TouchTest, GoldMiner, OutRun,
PixelWheels, PAL, OpenOMF and OpenTyrian. The last two are P4-only (7 P4 / 5 lckfb
entries). SDK examples and StoreDemo are excluded. All 865 exported objects (about 310 MiB)
passed anonymous full SHA256 readback; Range 206 and returned bytes also matched.
Ten publisher/export tests and the real Store WASM static-flow tests passed,
including old non-NUL-terminated source settings, transient EBUSY/ENOSPC/EAGAIN,
corrupt resources and incompatible hardware rejection. Store request admission
retries transient busy/full conditions for at most 15 seconds.

Both P4 and lckfb were flashed and completed the native resource repair/install
flow (phase 9) over verified OBS HTTPS, using existing SD contents. This was not
an empty-card test: existing fonts were rehashed, not downloaded again. New Store
payloads were actually downloaded: P4 178012 bytes / 1095 ms, lckfb 167952 bytes /
1482 ms (individual transfer measurements, not general throughput guarantees).
Both Store startup tests confirmed the OBS source and loaded catalog/icons.
Manual app installation/launch through the new channel remains a user check.


## ESP32-S31 bootstrap (2026-11-15)

Published `obs-20261115-s31-1`. Added `fakepod-s31` / RISC-V / 460×460 bootstrap resources and an initial TouchTest catalog. P4 and lckfb catalogs retain the preceding release contents. The immutable snapshot reuses 869 existing objects through OBS server-side copies and uploads 16 new objects; new S31 metadata and payloads passed anonymous full SHA256 readback, as did the P4/lckfb bootstrap descriptors and first catalog pages. The root source was switched last. Device bootstrap validation was still in progress when this snapshot was published.

## FAKE POD NANO PRO music player, 2026-11-21

Snapshot `obs-20261121-hifi0419` introduced Aster Music 0.4.19 in Store 0.3.2 for `fakepod-s31`, RISC-V AOT, 460×460, firmware ABI 4.5 and the `media-player` capability. The package is 5,146,316 bytes with SHA-256 `604a161e4a0dc07d2f5a3b29253b321336c4384346885415ac528bf9179d6b5e`. The two Noto lyric fonts and their notices are inside the package. [Player source and credits](https://github.com/hello-myj/aster-apps/tree/40eaf8315bb30b2ce18c38761ae64990d1905222/HiFiPlayer)

In that snapshot, first boot on FAKE POD installed Store 0.3.2. Existing 0.3.1 installations can use SDK serial deployment to upgrade the Store. Both catalogs are available under the same channel. The older Store reads the TouchTest catalog. A compatible 0.3.2 client follows the extended catalog and can download the player. [Store source](https://github.com/hello-myj/aster-apps/tree/5167721d345ab7a98017841b37280cfb345021e3/AppStore) · [Static export source](https://github.com/hello-myj/aster-sdk/blob/310b7d5690a58a7397a7dcc3eb6c6c8456875c95/tools/static_distribution.py)

Anonymous readback verified the complete player package and a 206 byte-range response. The FAKE POD loaded the public listing and its icon. The Guangzhou bucket serves the same fish-eagle P4C5 and lckfb catalog contents as the preceding release (8 and 6 entries respectively). All ten FAKE POD system font hashes match the preceding bootstrap profile.

## Aster Music 0.4.25, 2026-11-21

The Guangzhou OBS channel was switched to `obs-20261121-hifi0425`. The FAKE POD NANO PRO extended catalog offers the player for `fakepod-s31` only. The RISC-V AOT package is 5,192,168 bytes with SHA-256 `3f22b11f44c4796eab113b1436399830a96629a1fa3ed95a032b8064d412e054`. [Player source and credits](https://github.com/hello-myj/aster-apps/tree/a5b706543767c5d2f71dfd99e2b1f05f97dc7967/HiFiPlayer)

## Public snapshot checked on 2026-11-22

The public source descriptor resolved to `obs-20261122-hifi0427`. Its extended FAKE POD catalog listed Aster Music 0.4.27 and TouchTest. The OSPTEK P4C5 catalog listed eight applications and the lckfb catalog listed six. PAL was 0.13.0 on OSPTEK and 0.12.3 on lckfb. The bootstrap package was Store 0.3.2 for FAKE POD and 0.3.1 for OSPTEK and lckfb. These are versions in the published snapshot; a new source commit does not change a device's download. [Public channel descriptor](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/aster-source.json)

## Bootstrap Store 0.3.3, 2026-11-22

The public channel now points to `obs-20261122-store033`. All three first-boot profiles install Store 0.3.3. Devices that completed setup keep their installed Store until it is updated. The OSPTEK and FAKE POD RISC-V package is 188,624 bytes (SHA-256 `381b83196a8b39314422df54bd8e70e7b3bb368a10e3464e8002b1f776a95d0a`). The lckfb Xtensa package is 178,188 bytes (SHA-256 `4bcb633820d0097ef1f3330caef934cb113640c13a0557d905bd0efaf2e8c064`).

Anonymous HTTPS downloads confirmed each package's ID, version, AOT target, full digest and HTTP 206 byte ranges. Each board retains the same ten system fonts and catalog app releases. The extended FAKE POD catalog lists two apps, including Aster Music 0.4.27. OSPTEK lists eight and lckfb six. [Public channel](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/aster-source.json) · [Snapshot checksums](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-20261122-store033/SHA256SUMS)

## Store 0.3.5 and ABI-specific catalogs, 2026-12-20

The [OBS descriptor](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/aster-source.json) was switched from `obs-20261203-system-fonts` to [obs-20261220-store035](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-20261220-store035/SHA256SUMS). The snapshot has 1,151 objects. All ten CPFont files keep their previous bytes and hashes. Resource version 1.2.1 identifies the updated bootstrap including Store 0.3.5. [Application source](https://github.com/hello-myj/aster-apps/tree/beb55db04cc4aa9bf901e2cc58f9b94941e9fb78) includes the Store, app manifests, packaging scripts and the [LAN room server](https://github.com/hello-myj/aster-apps/tree/beb55db04cc4aa9bf901e2cc58f9b94941e9fb78/GoldMinerParty/server).

| Device | Base | Legacy extended | Store 0.3.5 with firmware 4.7 |
| --- | ---: | ---: | ---: |
| OSPTEK P4C5 | 8 | 9 | 18 |
| LCKFB S3 | 6 | 6 | 7 |
| FAKE POD NANO PRO | 1 | 2 | 5 |

- Updated Store 0.3.5, Xiangqi 0.2.2, TouchTest 1.0.2, Aster Music 0.4.29 and PAL 0.13.1 (P4) / 0.12.4 (S3). The S3 package retains its own engine and memory settings.
- Added NovelReader, VoiceRecorder, TidalRecords, GoldMinerParty, Freedoom, GraphicsBench, ChromaNightwalk, ChromaRush and ChromaImpact. Large payloads are separate resources. Multiplayer requires the LAN server.
- The original 4.5.0 firmware rejects Store self-replacement. Install a matching compatible Store over serial or upgrade the firmware first. Store versions before 0.3.4 have no self-update menu. Existing healthy cards keep their installed Store.
- Store 0.3.5 reads ordered `catalog_views` on the first base page. It chooses the first matching minimum ABI and capability mask. Each view retains the base applications. Clients that do not recognize this field continue to use the base and extended pages. The new private-memory RV32 packages require 4.7. The Store and legacy-visible RV32 builds still use threaded shared-memory AOT.

### Historical 0.3.5 verification

Keep an intact local copy of the previous immutable snapshot including its SHA256SUMS. These instructions describe the previous release. Use the SDK 4.7.0 procedure above for current builds. Check out the matching SDK, firmware and applications next to this repository.

1. Build the two Store variants with `AppStore/tools/build.py --sdk <4.5.0-sdk> --target <riscv-or-xtensa>` and Xiangqi with that compatible SDK. Use the new Store's default OBS URL. For this publication, `tools/refresh-store-metadata.py` in aster-apps repacks the five pinned original packages. Keep all unchanged game packages and their matching resources.
2. From aster-apps, prepare game assets per project, then run `python tools/build-store-variants.py` with SDK 4.7. The script accepts `ASTER_WAMRC_RISCV` and `ASTER_WAMRC_XTENSA`. Check the manifest, icon, supported boards, AOT and resource hashes.
3. From this repository, use the commands below. Set `STORE_DIST` to the compatible Store dist directory containing both target directories. Set `ASTER_SIM_ROOT` to the simulator 1.2.0 source with Node dependencies installed. For a new publication revise the test expectations, program IDs and previous versions as appropriate.

```sh
python ../aster-apps/tools/prepare-publication.py --catalog publication.json --skip-build \
  --store-dist "$STORE_DIST" --resource-version 1.2.1 --origin https://aster-releases.obs.cn-south-1.myhuaweicloud.com \
  --tag "$TAG" --output "build/$TAG"
python tools/market_views.py "build/$TAG" "build/$PREVIOUS"
node tools/test-store-flows.cjs "build/$PREVIOUS" "build/$TAG" local
python tools/publish_market.py stage "build/$TAG" "build/$PREVIOUS" --credentials-file "$OBS_CSV"
node tools/test-store-flows.cjs "build/$PREVIOUS" "build/$TAG" stage
python tools/publish_market.py activate "build/$TAG" "build/$PREVIOUS" --credentials-file "$OBS_CSV"
node tools/test-store-flows.cjs "build/$PREVIOUS" "build/$TAG" live
```

Include corresponding sources and notices before staging and refresh SHA256SUMS if any file changes. Stage copies unchanged objects on OBS and verifies each published file anonymously before writing the completion marker. Check the staged channel before activation. Activation checks the root still matches the previous snapshot. Keep the prior snapshot for rollback.

The three board profiles passed old-client, old-ABI, Store self-update, pagination, update and new-install tests against the public source. The tests use real Store WASM and simulated devices. On P4C5, a temporary build with automated taps used the Store download and install paths for Reader 0.1.8 and TouchTest 1.0.1 to 1.0.2. The test app was uninstalled. Store 0.3.5 was installed over serial and the three installed applications were started using AOT. S3 and FAKE POD checks were simulated.
