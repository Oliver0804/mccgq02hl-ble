# mccgq02hl-ble

Read a **Xiaomi MCCGQ02HL** (Mi Door and Window Sensor 2) from your computer — no Mi Home app running, no Home Assistant, no hub.

Two small scripts. One fetches the encryption key from Xiaomi cloud, the other listens for open/close events and decrypts them locally.

繁體中文說明：[README.zh-TW.md](README.zh-TW.md)

## Why this exists

The MCCGQ02HL broadcasts its state as BLE advertisements (service UUID `0xFE95`, MiBeacon v5, product id `0x098B`). No connection needed — anything within radio range can hear it. But the payload is **AES-CCM encrypted**, so you need the device's `bindkey`.

Most guides route you through Home Assistant for this. You don't need to. The [`xiaomi-ble`](https://github.com/Bluetooth-Devices/xiaomi-ble) library is a standalone PyPI package that does the parsing and decryption, and it ships a Xiaomi cloud client too — so key retrieval and decoding both fit in one Python file.

**One thing you cannot avoid:** the bindkey only comes into existence when the sensor is paired with the Mi Home app, and it lives in Xiaomi's cloud. So you must pair it *once*. After that the app can be deleted and the sensor keeps broadcasting forever. There is no custom-firmware escape hatch for this model.

## Requirements

- Python **3.11+** (`xiaomi-ble` requires it)
- A Bluetooth LE adapter
- The sensor paired to a Mi Home account at least once

## Install

```bash
git clone https://github.com/Oliver0804/mccgq02hl-ble.git
cd mccgq02hl-ble
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
```

## Usage

### 1. Fetch the bindkey (once)

```bash
./venv/bin/python mccgq02hl_watch.py key <xiaomi-account> <password> <MAC>
```

```
name    = Door/Window Sensor
mac     = XX:XX:XX:XX:XX:XX
bindkey = 0123456789abcdef0123456789abcdef
```

Store that 32-hex string. You only need to do this again if the sensor is reset or re-paired — **re-pairing regenerates the bindkey** and the old one stops working.

### 2. Listen

```bash
./venv/bin/python mccgq02hl_watch.py watch <MAC> <bindkey>
```

```
監聽 XX:XX:XX:XX:XX:XX 中，Ctrl-C 結束…
門 開  rssi=-62
門 關  rssi=-64
```

The sensor is **event-driven** — it transmits on state change, with a sparse heartbeat in between. If you sit and wait, you may see nothing for a long time. Open the door to test.

### 3. Survey your environment

```bash
./venv/bin/python scan_env.py 60
```

Lists every BLE device in range and separates out MiBeacon (`0xFE95`) ones, showing product id, MAC, and whether the payload is encrypted. Useful for confirming your adapter works and finding a sensor's MAC before you have its key.

An MCCGQ02HL shows up as `pid=0x098B` with `encrypted`.

## macOS gotchas

Both are handled in `mccgq02hl_watch.py`, but they will bite you in any code you write yourself:

**1. CoreBluetooth does not expose the MAC address.** `BLEDevice.address` is a per-host random UUID like `4C1A9F3E-7B20-4E55-9C81-2D6F0A3B1E88`. The AES-CCM nonce needs the real MAC, so the parser cannot work from what bleak hands you. The fix is to reconstruct a `BLEDevice` with the MAC you already know:

```python
si = BluetoothServiceInfo.from_advertisement(
    BLEDevice(known_mac, str(device.name or ""), {}), adv, "local"
)
```

This is also correct on Linux, so there is no need to branch on platform.

**2. `device.name` is `objc.pyobjc_unicode`, not `str`.** `habluetooth`'s Cython type check rejects it outright:

```
TypeError: Expected str, got objc.pyobjc_unicode
```

Wrap it in `str()`. This one only shows up at runtime on macOS.

If you have the choice, Linux with a USB BT dongle is a smoother host — and for always-on reliability, an ESP32 running [esphome-xiaomi_mccgq02hl](https://github.com/Fabian-Schmidt/esphome-xiaomi_mccgq02hl) placed near the door beats a laptop's internal radio. ESPHome does not require Home Assistant either: drop the `api:` block and keep `mqtt:`.

## Troubleshooting

| Symptom | Cause |
| --- | --- |
| `XiaomiCloudTwoFactorAuthenticationException` | Your Xiaomi account has 2FA. The exception carries a URL — open it, complete the check, retry. |
| `key` returns "device not found" | Wrong server region, or the sensor is not a BLE (`blt`) device on that account. The lookup sweeps `cn`, `de`, `us`, `ru`, `tw`, `sg`, `in`, `i2`. |
| `bindkey_verified` stays `False` | Wrong key, or the sensor was re-paired after you fetched it. Fetch again. |
| Nothing prints, ever | Event-driven radio — open the door. Also check `scan_env.py` sees *anything* at all. |
| Adverts seen but never decode | Confirm `pid=0x098B`. Other Xiaomi sensors share `0xFE95` but need their own keys. |

Passing your Xiaomi password as a command-line argument puts it in your shell history. Clear it afterwards, or prefix the command with a space if your shell is configured to skip those.

## Why not Theengs / OpenMQTTGateway?

They are excellent for BLE-to-MQTT in general, and Theengs Gateway does support bindkey decryption via `--bindkeys` — but **MCCGQ02HL is not in Theengs Decoder's device table**. The maintainer noted in 2022 that encryption blocked support, and no decoder for it has landed since. Checked against the current `src/devices/` listing.

## Credits

- [Bluetooth-Devices/xiaomi-ble](https://github.com/Bluetooth-Devices/xiaomi-ble) (Apache-2.0) — parsing, decryption, and the Xiaomi cloud client. This repo is a thin wrapper around it.
- [ble_monitor's MiBeacon protocol notes](https://home-is-where-you-hang-your-hack.github.io/ble_monitor/MiBeacon_protocol) — reverse-engineering reference.
- The test vector in `tests/test_decode.py` comes from xiaomi-ble's own test suite.

## License

MIT
