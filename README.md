# Aster public distribution

Aster devices download the Store, system fonts and compatible applications from public OBS snapshots. Downloads require no account. This repository contains the release tools and publication lists.

## Choose the device channel

| Firmware ABI | Public source | Store | Current snapshot |
| --- | --- | --- | --- |
| 5.0 | [aster-source-v5.json](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/aster-source-v5.json) | 0.3.11 | [obs-abi5-20261227-party](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-abi5-20261227-party/SHA256SUMS) |
| 4.7 | [aster-source.json](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/aster-source.json) | 0.3.6 | [obs-20261220-impact](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-20261220-impact/SHA256SUMS) |

**Keep ABI 4 devices on their existing source.** The ABI 5 launch left the previous channel unchanged. A Store or application built for a different ABI major version requires a matching firmware and package.

- **New ABI 5 installation.** The matching firmware uses the ABI 5 source for resource setup. Setup installs the board-specific Store and ten shared fonts. A healthy installation can skip setup. Some firmware builds also allow startup without the Store.
- **Existing ABI 5 installation.** Store 0.3.11 recognizes the exact old factory URL and uses the new channel. Custom catalog URLs remain in effect. The Store checks its own updates against the built-in official channel.
- **Earlier ABI 5 Store.** In 0.3.10, changing the catalog URL can restore browsing, but the updater still uses the old address. Install the matching 0.3.11 package over serial or run [resource setup](docs/obs-distribution.md#device-setup-and-upgrades) on ABI 5 firmware. A firmware update alone can leave the installed Store unchanged.

## ABI 5 catalog

The multiplayer release on 2026-12-27 contains [13 application projects](publication-abi5.json). The Store is installed separately. The counts below are for each board’s full capability view. Devices with fewer available features can see a smaller catalog.

| Device | CPU | Apps | Projects |
| --- | --- | ---: | --- |
| OSPTEK P4C5 | RISC-V | 12 | NovelReader, TouchTest, Xiangqi, GoldMinerParty, Files, GraphicsBench, HiFiPlayer, Keyboard, NES, Notes, VoiceRecorder, Video |
| FAKE POD NANO PRO | RISC-V | 4 | NovelReader, TouchTest, HiFiPlayer, VoiceRecorder |
| LCKFB ESP32-S3 | Xtensa | 4 | TouchTest, Xiangqi, GoldMinerParty, Camera |

[Application source archive](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-abi5-20261227-party/aster-apps-abi5-source.zip) · [Licenses and notices](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-abi5-20261227-party/LICENSES.txt) · [Checksums](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-abi5-20261227-party/SHA256SUMS)

### GoldMinerParty 0.2.4

P4C5 and LCKFB users can play locally or start a two-player game on one screen. For two to four devices, download the [room server](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-abi5-20261227-party/aster-goldminer-party-room-0.2.4.zip), unzip it on a computer and run the following commands with Node.js 22 or later on a trusted LAN.

```sh
npm --prefix server ci
node server/index.cjs
```

Enter the computer’s LAN address in the game. The default WebSocket port is 17881. See [the Chinese play and build guide](https://github.com/hello-myj/aster-apps/tree/e9312e3350edb7de87c9711b0ecaf070e2fdd3b3/GoldMinerParty) for controls, settings, source materials and third-party notices.

## Develop and verify

[SDK 5.0.2](https://github.com/hello-myj/aster-sdk/releases/tag/sdk-v5.0.2) includes the updated developer skill, offline manuals and firmware download commands for Linux x64 and Windows x64. Both hosts build RISC-V and Xtensa AOT applications. [Firmware 5.0.0](https://github.com/hello-myj/aster-firmware/releases/tag/firmware-v5.0.0) includes three full images and two offline SD packages. The [simulator source](https://github.com/hello-myj/aster-sim) can be used via `ASTER_SIM_ROOT`.

Check the [SDK source and publication manifest](https://github.com/hello-myj/aster-sdk/tree/73c23f20cf38bfc7c9f569c8859925eea36216f7), [application source](https://github.com/hello-myj/aster-apps/tree/e9312e3350edb7de87c9711b0ecaf070e2fdd3b3) and [firmware source](https://github.com/hello-myj/aster-firmware/tree/9436c7bde8653f774e16e2a34909bf4ba26dce5c). See the [OBS guide](docs/obs-distribution.md) for offline verification, version checks, staging and activation.

## Previous releases

[publication.json](publication.json) records the ABI 4.7 selection of 16 projects. Its full catalogs contained 16 apps on P4C5, 7 on LCKFB and 5 on FAKE POD. The [release history](docs/obs-distribution.md#store-036-and-sdk-470) preserves the earlier snapshots and verification notes.

Pushes and pull requests run [read-only catalog checks](.github/workflows/check.yml). The [manually triggered GitHub mirror workflow](.github/workflows/publish.yml) is a separate historical build for the Store and TouchTest. It retains an older SDK pin and does not synchronize either OBS channel. Use the device source for the installed firmware ABI.
