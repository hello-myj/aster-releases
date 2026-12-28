# Aster public distribution

Aster devices download the Store, system fonts and compatible applications from public OBS snapshots. Downloads require no account. This repository contains the release tools and publication lists.

## Choose the device channel

| Firmware ABI | Public source | Store | Current snapshot |
| --- | --- | --- | --- |
| 5.0 | [aster-source-v5.json](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/aster-source-v5.json) | 0.3.11 | [obs-abi5-20261228-party026](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-abi5-20261228-party026/SHA256SUMS) |
| 4.7 | [aster-source.json](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/aster-source.json) | 0.3.6 | [obs-20261220-impact](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-20261220-impact/SHA256SUMS) |

**Keep ABI 4 devices on their existing source.** The ABI 5 launch left the previous channel unchanged. A Store or application built for a different ABI major version requires a matching firmware and package.

- **New ABI 5 installation.** The matching firmware uses the ABI 5 source for resource setup. Setup installs the board-specific Store and ten shared fonts. A healthy installation can skip setup. Some firmware builds also allow startup without the Store.
- **Existing ABI 5 installation.** Store 0.3.11 recognizes the exact old factory URL and uses the new channel. Custom catalog URLs remain in effect. The Store checks its own updates against the built-in official channel.
- **Earlier ABI 5 Store.** In 0.3.10, changing the catalog URL can restore browsing, but the updater still uses the old address. Install the matching 0.3.11 package over serial or run [resource setup](docs/obs-distribution.md#device-setup-and-upgrades) on ABI 5 firmware. A firmware update alone can leave the installed Store unchanged.

## ABI 5 catalog

The GoldMinerParty update on 2026-12-28 contains [14 application projects](publication-abi5.json). The Store is installed separately. The counts below are for each board’s full capability view. Devices with fewer available features can see a smaller catalog.

| Device | CPU | Apps | Projects |
| --- | --- | ---: | --- |
| OSPTEK P4C5 | RISC-V | 13 | NovelReader, TouchTest, Xiangqi, GoldMinerParty, Files, GraphicsBench, HiFiPlayer, Keyboard, NES, Notes, PostalDrift, VoiceRecorder, Video |
| FAKE POD NANO PRO | RISC-V | 4 | NovelReader, TouchTest, HiFiPlayer, VoiceRecorder |
| LCKFB ESP32-S3 | Xtensa | 4 | TouchTest, Xiangqi, GoldMinerParty, Camera |

[Application source archive](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-abi5-20261228-party026/aster-apps-abi5-source.zip) · [Licenses and notices](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-abi5-20261228-party026/LICENSES.txt) · [Checksums](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-abi5-20261228-party026/SHA256SUMS)

### Postal Drift 1.1.1 · 弯道邮差

On a 480×480 OSPTEK P4C5 with ABI 5, refresh Store 0.3.11 and select **弯道邮差**. The Store installs one RISC-V AOT program and 34 resources together. The download is 26,529,986 bytes. The game runs offline and only requests private file access. See [controls and installation](https://github.com/hello-myj/aster-apps/tree/65777df5042ae7745fa5e13384af7a58f5c152e2/PostalDrift) and [board verification](https://github.com/hello-myj/aster-apps/blob/65777df5042ae7745fa5e13384af7a58f5c152e2/PostalDrift/docs/verification.md).

### GoldMinerParty 0.2.6 · 黄金矿工多人版

Update both devices in the ABI 5 Store. Connect them to the same trusted LAN and select **局域网联机 → 设备直连**. One device creates a room. Others join with the eight-digit code, including leading zeros. Once everyone is ready, the host starts the match. This supports two to four devices without a computer.

P4C5 direct play requires firmware with the [UDP receive fix](https://github.com/hello-myj/aster-firmware/blob/31aeac5719b087953a4e779c117fa9da2070d0aa/systems/espidf/components/aster_transport/port.c). The original 5.0.0 and 5.0.1 P4C5 images lack this fix. LCKFB S3 can host on its existing ABI 5 firmware.

Local play, shared-screen play and the optional four-digit [WebSocket room server 0.2.4](https://aster-releases.obs.cn-south-1.myhuaweicloud.com/releases/obs-abi5-20261228-party026/aster-goldminer-party-room-0.2.4.zip) remain available. See the [play and build guide](https://github.com/hello-myj/aster-apps/tree/37188671204f9bb407aaa25fb536acb6d3607acc/GoldMinerParty) for controls, installation and credits.

## Develop and verify

[SDK 5.0.3](https://github.com/hello-myj/aster-sdk/releases/tag/sdk-v5.0.3) improves serial transfer recovery and includes updated offline manuals, the developer skill and firmware download commands for Linux x64 and Windows x64. Both hosts build RISC-V and Xtensa AOT applications. [Firmware 5.0.1](https://github.com/hello-myj/aster-firmware/releases/tag/firmware-v5.0.1) includes three full images and two offline SD packages. The S31 image fixes dropped USB serial acknowledgements and enables the USB card reader. The [simulator source](https://github.com/hello-myj/aster-sim) can be used via `ASTER_SIM_ROOT`.

Check the [SDK source and publication manifest](https://github.com/hello-myj/aster-sdk/tree/9a1af19e0dcb3a2057280682924a0063d0f6f96a), [application source](https://github.com/hello-myj/aster-apps/tree/37188671204f9bb407aaa25fb536acb6d3607acc) and [firmware source](https://github.com/hello-myj/aster-firmware/tree/31aeac5719b087953a4e779c117fa9da2070d0aa). See the [OBS guide](docs/obs-distribution.md) for offline verification, version checks, staging and activation.

## Previous releases

[publication.json](publication.json) records the ABI 4.7 selection of 16 projects. Its full catalogs contained 16 apps on P4C5, 7 on LCKFB and 5 on FAKE POD. The [release history](docs/obs-distribution.md#store-036-and-sdk-470) preserves the earlier snapshots and verification notes.

Pushes and pull requests run [read-only catalog checks](.github/workflows/check.yml). The [manually triggered GitHub mirror workflow](.github/workflows/publish.yml) is a separate historical build for the Store and TouchTest. It retains an older SDK pin and does not synchronize either OBS channel. Use the device source for the installed firmware ABI.
