# OBS static distribution

## Public channels

The official bucket has two independent entry points. Each descriptor pins one immutable release under `releases/<tag>/`. The descriptor **inside** that release is always named `aster-source.json`.

| Device ABI | Mutable entry | Snapshot on 2026-12-28 |
| --- | --- | --- |
| 5.0 | [aster-source-v5.json](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/aster-source-v5.json) | [obs-abi5-20261228-party026](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-abi5-20261228-party026/aster-source.json) |
| 4.7 | [aster-source.json](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/aster-source.json) | [obs-20261220-impact](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-20261220-impact/aster-source.json) |

Both firmware generations request `setup-<board>-<target>.json` under the selected base URL. That request has no ABI parameter. Firmware checks the ABI after reading the plan, so replacing the older root would break setup for older devices. Catalog capability views take effect later, inside the Store.

## Device setup and upgrades

Use firmware and applications from the same ABI generation. On ABI 5 firmware, normal resource setup downloads ten shared CPFont files and Store 0.3.11 for the selected CPU. The resource version is `1.3.0`. Healthy installations may skip setup, including a desktop configured to boot with fonts alone.

The ABI 5 [firmware configuration](https://github.com/hello-myj/aster-firmware/blob/aaed3137021da040a2d803deaf35d1bc8f1944c1/config/distribution.json) supplies the factory source. During setup, firmware recognizes an exact match for the previous official URL and uses the current default. It retains custom setup URLs and persists the selected source after successful installation. Setup also saves the plan’s `market_url` as the Store catalog source.

Store 0.3.11 independently recognizes the exact previous factory address in `store.url` at launch. It uses the ABI 5 address without rewriting that setting. Custom catalog addresses remain effective. Store self-update always uses the official ABI 5 channel.

For an earlier ABI 5 Store that still checks the old endpoint, changing the catalog in Settings only fixes browsing. Install Store 0.3.11 over serial or run resource repair with the Store closed on matching firmware. This device-console command installs the selected setup resources and Store, including the catalog URL.

```text
aster sys setup-source https://aster-releases.obs.cn-south-1.myhuaweicloud.com/aster-source-v5.json
```

Keep ABI 4 devices on the original channel. Cross-major migration requires matching firmware, Store and rebuilt applications.

## GoldMinerParty direct play on 2026-12-28

[obs-abi5-20261228-party026](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-abi5-20261228-party026/SHA256SUMS) updates only [GoldMinerParty](https://github.com/hello-myj/aster-apps/tree/37188671204f9bb407aaa25fb536acb6d3607acc/GoldMinerParty) from 0.2.4 to 0.2.6. Both targets use SDK 5.0.3. The board catalogs still contain 13, 4 and 4 apps for P4C5, LCKFB S3 and FAKE POD S31 respectively. Setup plans, Store 0.3.11, fonts, the optional WebSocket room server and the ABI 4 channel are unchanged.

| Board | Program | Unchanged resources | Complete Store install |
| --- | ---: | ---: | ---: |
| P4C5 | 665,116 bytes | 17 files | 6,865,112 bytes |
| LCKFB S3 | 503,052 bytes | 16 files | 4,077,370 bytes |

The Store may reuse verified resources on a supported upgrade. Update the host and guests together for smoother direct play. P4C5 requires the [UDP fix](https://github.com/hello-myj/aster-firmware/blob/31aeac5719b087953a4e779c117fa9da2070d0aa/systems/espidf/components/aster_transport/port.c) after firmware 5.0.1. The [source archive](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-abi5-20261228-party026/aster-apps-abi5-source.zip) and [notices](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-abi5-20261228-party026/LICENSES.txt) accompany the programs.

The 198-object snapshot has descriptor SHA256 `85371a7b0b4df172b791eb4364f74cc99c899e46df35f6707145b2558fabd1a4`. The SHA256 of `SHA256SUMS` is `1e07f40bdbc2bdc2fb71b97526b9258d0fa57e2391632b0751466906a199ad1c`.

To replay the actual Store WASM with simulated hardware, run these commands from the repository root with the two verified snapshots. The optional board and application arguments select first-screen update and fresh install checks. Replace `local` with `stage` to test the uploaded snapshot or `live` to follow the official ABI 5 entry after activation.

```sh
old=build/market-abi5-ready/obs-abi5-20261227-postaldrift
new=build/market-abi5-ready/obs-abi5-20261228-party026
node tools/test-store-flows.cjs "$old" "$new" local osptek-p4 aster.goldminer.party
node tools/test-store-flows.cjs "$old" "$new" local lckfb-s3 aster.goldminer.party
```

## Postal Drift release on 2026-12-27

[obs-abi5-20261227-postaldrift](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-abi5-20261227-postaldrift/SHA256SUMS) adds [Postal Drift 1.1.1](https://github.com/hello-myj/aster-apps/tree/65777df5042ae7745fa5e13384af7a58f5c152e2/PostalDrift) to the 480×480 P4C5 profile. This release retains Store 0.3.11, all font packages, all 20 existing board entries and the multiplayer room server. Full-capability catalogs now contain 13 apps on P4C5, 4 on LCKFB S3 and 4 on FAKE POD S31.

| Snapshot item | SHA256 |
| --- | --- |
| ABI 5 descriptor | `2953c50f064bafea42cc09e98176621165c466d24868f499360a374b7370b373` |
| SHA256SUMS | `b6ac71d2da379146e6b83a2b87cd220fd51d2e342e6ae1a7a4344fd33f85b58a` |
| RISC-V program | `40851f5e9222cc1a5b4d11a17b114972ed59e99b335de9cffefe247dd5a4da35` |

The catalog program is 808,508 bytes. Keep the 34 resources (25,721,478 bytes) under `resources/res/`. The five manifest pages describe 8, 8, 8, 8 and 3 files. Install the program with its resources. The desktop bundle incorporates those files in a separate AST. Both builds were reproduced from the committed source and matched the verified inputs.

The Store 0.3.11 replay checked 32 capability profiles and 247 successful installations. Four intentionally corrupted transfers were rejected. A full-capability P4C5 displays Postal Drift on page 3 of 4. A P4C5 without in-memory sound effects, LCKFB S3 and FAKE POD S31 do not receive this entry. The source archive includes the final game track and its synchronized captions.

[Source archive](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-abi5-20261227-postaldrift/aster-apps-abi5-source.zip) · [Asset and license notices](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-abi5-20261227-postaldrift/LICENSES.txt) · [Build and verification](https://github.com/hello-myj/aster-apps/blob/65777df5042ae7745fa5e13384af7a58f5c152e2/PostalDrift/docs/verification.md)

## Multiplayer release on 2026-12-27

[obs-abi5-20261227-party](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-abi5-20261227-party/SHA256SUMS) contains 149 objects totaling 128,974,963 bytes. It adds GoldMinerParty 0.2.4 for P4C5 and LCKFB. The 12 earlier applications, Store 0.3.11, system fonts, and ABI 4 channel remain unchanged.

| Board | Full catalog | Added program | Separate resources |
| --- | ---: | ---: | ---: |
| OSPTEK P4C5 | 12 | 609,688 bytes | 17 files, 6,199,996 bytes |
| LCKFB S3 | 4 | 438,436 bytes | 16 files, 3,574,318 bytes |
| FAKE POD S31 | 4 | None | None |

[Application sources](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-abi5-20261227-party/aster-apps-abi5-source.zip) · [Room server](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-abi5-20261227-party/aster-goldminer-party-room-0.2.4.zip) · [Notices](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-abi5-20261227-party/LICENSES.txt)

The activation descriptor has SHA256 `ceeed731be39188c1c73af89201ee1ce29ac286738b26ebcd4d19cc96e3d0f8a`. The SHA256 of `SHA256SUMS` is `8e0845cf680e06886c84609da8d0df430303a0d2b153b355e0ca9bc31df10458`. Anonymous verification covered 87 metadata, source, license and checksum files, 72 range responses and all 20 distinct multiplayer program or resource blobs. Store WASM replay covered 181 successful installations across 26 capability profiles and rejected corrupted final resources for both builds.

The version-pinned CI checks [SDK 5.0.3](https://github.com/hello-myj/aster-sdk/releases/tag/sdk-v5.0.3), ABI 5.0.0 and the host-side distribution tests on every push and pull request. The separate GitHub mirror only runs by manual dispatch. It only uploads a historical release if the operator explicitly selects `publish_mirror`. Neither workflow changes OBS.

## Verify the first ABI 5 snapshot

The [publication list](../publication-abi5.json) contains 12 application projects. The three full catalogs have 11 apps on P4C5, 4 on FAKE POD and 3 on LCKFB. Their base catalogs contain 8, 2 and 2 respectively. Store 0.3.11 selects the first matching `catalog_views` entry using the firmware ABI and feature mask. The full view uses `v50-`. The [board matrix](../README.md#abi-5-catalog) excludes the Store itself.

The first snapshot contains **115 files, 108,954,631 bytes**. Public readback checked 73 metadata and checksum files, plus the first 128 bytes and last 131 bytes of each of the 16 distinct application and Store packages. All 32 range requests returned the expected HTTP 206 response, `Content-Range` and bytes. These checks cover distribution. Verify installation, launch and peripheral behavior separately on hardware.

| File | SHA-256 at activation |
| --- | --- |
| ABI 5 root and matching immutable descriptor | `86c2cfa7b1ca022a10952cc3e3130741c06ec166427c90c46cb63dae9c202d91` |
| Previous root, unchanged | `60cb460cf5cadbf52b34bbc3c5d410384b59503a1183d3eb59a91743db1ca91d` |
| [SHA256SUMS](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-abi5-20261227-first/SHA256SUMS) | `f3aa9918ec59368a2d58fb5885c0d76c298107ff014eecd409f103e9f8e441ee` |

Use Python 3.12 from the `aster-releases` checkout. Keep the sibling [SDK checkout](https://github.com/hello-myj/aster-sdk/tree/4b22401ed09984cf6956fc0f6a2e6d97664f856d) with its 5.0.0 publication manifest. The [standalone SDK archives](https://github.com/hello-myj/aster-sdk/releases/tag/sdk-v5.0.0) were built from `e119482`. The other first-release inputs are [applications](https://github.com/hello-myj/aster-apps/tree/6fd5d25ed51d399e07d5e062aeffaf616aaad636) and [firmware](https://github.com/hello-myj/aster-firmware/tree/aaed3137021da040a2d803deaf35d1bc8f1944c1).

For offline verification, copy the complete snapshot into a directory named after its tag. Include `SHA256SUMS` and all files it lists, including `LICENSES.txt` and `aster-apps-abi5-source.zip`.

```sh
export ASTER_SDK="$PWD/../aster-sdk"
SNAPSHOT=build/obs-abi5-20261227-first
printf '%s  %s\n' f3aa9918ec59368a2d58fb5885c0d76c298107ff014eecd409f103e9f8e441ee "$SNAPSHOT/SHA256SUMS" | sha256sum -c -
(cd "$SNAPSHOT" && sha256sum -c SHA256SUMS)
python tools/market_views.py "$SNAPSHOT" --verify-only
```

To audit the historical transition, place a complete copy of the 4.7 snapshot in `build/obs-20261220-impact`. The following read-only comparison lists the ten projects left on the earlier channel. It does not remove anything from that channel.

```sh
python tools/market_views.py "$SNAPSHOT" build/obs-20261220-impact --check-only \
  --delist aster.goldminer --delist aster.goldminer.party --delist aster.outrun \
  --delist aster.pixelwheels --delist aster.pal --delist aster.openomf \
  --delist aster.opentyrian --delist aster.tidalrecords --delist aster.freedoom \
  --delist aster.chromaimpact
```

## Prepare a subsequent ABI 5 release

Use the [SDK 5.0.3 checkout](https://github.com/hello-myj/aster-sdk/tree/9a1af19e0dcb3a2057280682924a0063d0f6f96a), a fresh `TAG` and a complete local copy of the **currently active ABI 5** snapshot as `PREVIOUS`. Keep its original directory name. Use the same source tree layout as above. Supply prebuilt, verified native packages from the per-project build tools. Set `PROJECTS` to the build root containing `<project>/<package path from store.toml>`, and `PACKAGES` to the separate `<CPU>/<app-id>.ast` tree including both `aster.store.ast` variants. Keep declared external resources in the application projects.

```sh
APPS="$PWD/../aster-apps"
ORIGIN=https://aster-releases.obs.cn-south-1.myhuaweicloud.com
CANDIDATE="build/$TAG"
python tools/market_views.py "$PACKAGES/riscv" --verify-packages riscv
python tools/market_views.py "$PACKAGES/xtensa" --verify-packages xtensa
python "$APPS/tools/prepare-publication.py" --sdk "$ASTER_SDK" --firmware ../aster-firmware \
  --catalog publication-abi5.json --skip-build --package-root "$PROJECTS" \
  --store-dist "$PACKAGES" --resource-version 1.3.0 \
  --origin "$ORIGIN" --tag "$TAG" --output "$CANDIDATE"
python tools/market_views.py "$CANDIDATE" "$PREVIOUS"
```

Include the corresponding application source archive and notices. After the last change, regenerate `SHA256SUMS` over all files except itself and repeat the read-only checks. In a flat export directory with the standard generated filenames, use the following Linux commands.

```sh
(cd "$CANDIDATE" && find . -maxdepth 1 -type f ! -name SHA256SUMS -printf '%f\0' |
  LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS)
python tools/market_views.py "$CANDIDATE" --verify-only
python tools/market_views.py "$CANDIDATE" "$PREVIOUS" --check-only
```

The transition check preserves the ten fonts, rejects downgrades and requires newer versions for changed payloads, including the Store. For deliberate removals, update `publication-abi5.json` and add one `--delist APP_ID` per removed ID to **both** commands that take `PREVIOUS`. Never reuse the exclusions from the initial migration.

For a full rebuild where every existing version must advance, use `python tools/version_preflight.py "$PREVIOUS" --apps "$APPS" --catalog publication-abi5.json --packages "$PACKAGES"`. Optional `--installed` accepts a local JSON map of application IDs to installed versions. Keep newer private builds and their data. An unchanged app may keep its version in an ordinary release.

## Stage and activate

Use `tools/publish_market.py` for the official bucket. The generic `tools/obs_distribution.py` refuses that bucket. Install the Python dependencies in `requirements-obs.txt`. Both phases accept `--credentials-file` with a path outside the repository or use the publisher's configured environment. Public reads require no credentials.

```sh
python tools/publish_market.py stage "$CANDIDATE" "$PREVIOUS"
```

Staging uploads or copies objects into a fresh `releases/<tag>/` prefix, verifies anonymous readback and writes the immutable `aster-source.json` completion marker last. Before activation, test that descriptor against all three profiles, verify the setup plans and package digests, and check both ends of each payload with byte-range requests. Test Store self-update separately with compatible versions and a staged endpoint. A custom catalog in Settings does not change the updater.

```sh
python tools/publish_market.py activate "$CANDIDATE" "$PREVIOUS"
```

Activation checks the staged descriptor and checksums, rechecks the previous public descriptor, then writes only `aster-source-v5.json` at the root. Serialize publishers. Confirm that the new channel matches the staged descriptor and that the older root is unchanged. If the final write or readback is uncertain, inspect both roots before retrying. Keep completed snapshots immutable.

**Do not pass `--first` for updates.** The 2026-12-27 bootstrap used it in both phases with `obs-20261220-impact` as a read-only reference. It requires an authenticated 404 for the ABI 5 channel. That channel now exists.

The previous GitHub mirror retains its historical source and tool pins.

## Store 0.3.6 and SDK 4.7.0

The [ABI 4.7 snapshot](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-20261220-impact/SHA256SUMS) lists 16 apps for P4C5, 7 for LCKFB S3 and 5 for FAKE POD. Only [ChromaImpact](https://github.com/hello-myj/aster-apps/tree/896532af6f4c2f2fd575747bcc66905444bf0a22/ChromaImpact) remains in the Chroma series. All retained packages, Store 0.3.6, fonts and existing immutable snapshots are unchanged.

The ABI 4.7 application list is preserved in [publication.json](../publication.json). The [archived instructions](https://github.com/hello-myj/aster-releases/blob/bd6b801583d11dc951fbcea3f7b0613041cfd0b8/docs/obs-distribution.md) document the earlier toolchain. Use the ABI 5 procedure above for new releases.

Use firmware 4.7.0 before installing from this channel. The initial [SDK 4.7.0 snapshot](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-20261220-sdk470/SHA256SUMS) contains Store 0.3.6, 18 P4C5 apps, 7 LCKFB S3 apps and 5 FAKE POD apps. The 10 existing CPFont files are unchanged. Resource version 1.3.0 identifies the bootstrap.

The [APP source](https://github.com/hello-myj/aster-apps/tree/e4723e56fdd49f1e806531fdf53968759db074d1) uses ABI 4.7. The migration rebuilt Store, TouchTest, Xiangqi, HiFiPlayer and PAL from source. Both PAL targets use 0.13.2. The other target variants requiring a toolchain update were recompiled from their verified WASM payloads with the corresponding SDK 4.7 compiler. Already current packages kept their bytes and versions. The GitHub mirror used a separate build for the Store and TouchTest.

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

The 0.3.5 build used the SDK 4.5.0 Store toolchain, five pinned application packages from `tools/refresh-store-metadata.py` and the SDK 4.7.0 variants produced by `tools/build-store-variants.py`. Tests used simulator 1.2.0 with the application IDs and version expectations for that release. The historical transition compared the preceding immutable snapshot and exercised local, staged and live Store flows. These inputs and test cases are specific to the archived release.

The three board profiles passed old-client, old-ABI, Store self-update, pagination, update and new-install tests against the public source. The tests use real Store WASM and simulated devices. On P4C5, a temporary build with automated taps used the Store download and install paths for Reader 0.1.8 and TouchTest 1.0.1 to 1.0.2. The test app was uninstalled. Store 0.3.5 was installed over serial and the three installed applications were started using AOT. S3 and FAKE POD checks were simulated.
