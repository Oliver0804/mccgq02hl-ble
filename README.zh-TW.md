# mccgq02hl-ble

在電腦上直接接收 **小米 MCCGQ02HL**（米家門窗感應器 2）的開關門狀態 —— 不用米家 APP 常駐、不用 Home Assistant、不用網關。

兩支小腳本：一支從小米雲端撈加密金鑰，一支監聽廣播並在本機解密。

English: [README.md](README.md)

## 為什麼有這個

MCCGQ02HL 把狀態當作 BLE 廣播送出（service UUID `0xFE95`、MiBeacon v5、product id `0x098B`），不需要連線，射程內的任何裝置都收得到。但 payload 是 **AES-CCM 加密**的，要解就得有該裝置的 `bindkey`。

網路上多數教學都把你導向 Home Assistant。其實不必。[`xiaomi-ble`](https://github.com/Bluetooth-Devices/xiaomi-ble) 是獨立的 PyPI 套件（HA 只是它的下游使用者），負責解析與解密，而且內建小米雲端 client —— 撈金鑰跟解碼一支 Python 檔就能收工。

**唯一躲不掉的一步**：bindkey 只在感應器被米家 APP 配對時產生，並存放在小米雲端，所以必須配對**一次**。之後 APP 可以刪掉，感應器照樣一直廣播。這個型號目前沒有可用的 custom firmware 能繞過。

## 需求

- Python **3.11 以上**（`xiaomi-ble` 的下限）
- 一張支援 BLE 的藍牙介面
- 感應器至少用米家帳號配對過一次

## 安裝

```bash
git clone https://github.com/Oliver0804/mccgq02hl-ble.git
cd mccgq02hl-ble
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
```

## 使用

### 1. 撈 bindkey（一次就好）

```bash
./venv/bin/python mccgq02hl_watch.py key <小米帳號> <密碼> <MAC>
```

```
name    = Door/Window Sensor
mac     = XX:XX:XX:XX:XX:XX
bindkey = 0123456789abcdef0123456789abcdef
```

把這串 32 位 hex 存起來。只有在感應器被 reset 或重新配對時才需要重撈 —— **重新配對會換一把新的 bindkey**，舊的直接失效。

### 2. 監聽

```bash
./venv/bin/python mccgq02hl_watch.py watch <MAC> <bindkey>
```

```
監聽 XX:XX:XX:XX:XX:XX 中，Ctrl-C 結束…
門 開  rssi=-62
門 關  rssi=-64
```

這顆是**事件驅動**的：狀態改變才發包，中間只有很稀疏的心跳。乾等可能很久都沒東西，測試時直接開關一下門。

### 3. 掃環境

```bash
./venv/bin/python scan_env.py 60
```

列出射程內所有 BLE 裝置，並把 MiBeacon（`0xFE95`）的挑出來，顯示 product id、MAC、以及 payload 是否加密。用來確認藍牙介面正常，或在還沒拿到金鑰前先找出感應器的 MAC。

MCCGQ02HL 會顯示 `pid=0x098B` 且標示「加密」。

## macOS 的兩個坑

`mccgq02hl_watch.py` 裡都處理掉了，但你自己寫的話一定會踩到：

**1. CoreBluetooth 不給 MAC address。** `BLEDevice.address` 是每台主機隨機的 UUID，長這樣：`4C1A9F3E-7B20-4E55-9C81-2D6F0A3B1E88`。而 AES-CCM 的 nonce 需要真 MAC，所以直接把 bleak 給的東西丟進 parser 是解不開的。解法是用已知的 MAC 重建一個 `BLEDevice`：

```python
si = BluetoothServiceInfo.from_advertisement(
    BLEDevice(known_mac, str(device.name or ""), {}), adv, "local"
)
```

這寫法在 Linux 上也正確，不需要針對平台分支。

**2. `device.name` 是 `objc.pyobjc_unicode` 不是 `str`。** `habluetooth` 的 Cython 型別檢查會直接打回：

```
TypeError: Expected str, got objc.pyobjc_unicode
```

包一層 `str()` 就好。這個只有在 macOS 上執行時才會炸。

如果可以選，Linux 配 USB 藍牙 dongle 會順很多；要 24 小時不漏包的話，拿一顆 ESP32 跑 [esphome-xiaomi_mccgq02hl](https://github.com/Fabian-Schmidt/esphome-xiaomi_mccgq02hl) 貼近門邊放，遠比筆電內建天線可靠。ESPHome 一樣不需要 Home Assistant：把 `api:` 拿掉、只留 `mqtt:` 即可。

## 疑難排解

| 症狀 | 原因 |
| --- | --- |
| `XiaomiCloudTwoFactorAuthenticationException` | 帳號開了兩階段驗證。例外裡帶了一個 URL，開啟完成驗證後重試。 |
| `key` 找不到裝置 | 伺服器區域不對，或該帳號下這台不是 BLE（`blt`）裝置。查詢會掃過 `cn`、`de`、`us`、`ru`、`tw`、`sg`、`in`、`i2`。 |
| `bindkey_verified` 一直是 `False` | 金鑰錯了，或撈完之後感應器又被重新配對過。重撈一次。 |
| 完全沒有輸出 | 事件驅動的關係，去開一下門。也順便用 `scan_env.py` 確認掃得到東西。 |
| 收得到廣播但解不開 | 先確認 `pid=0x098B`。其他小米感應器共用 `0xFE95`，但各自有自己的金鑰。 |

把小米密碼當命令列參數傳會留在 shell history 裡。用完記得清掉，或在指令前加一個空格（若你的 shell 有設定略過）。

## 為什麼不用 Theengs / OpenMQTTGateway？

它們做 BLE-to-MQTT 很好用，Theengs Gateway 也確實支援用 `--bindkeys` 解密 —— 但 **MCCGQ02HL 不在 Theengs Decoder 的裝置表裡**。維護者在 2022 年說過因為加密所以不支援，至今仍沒有對應的 decoder。對照過目前的 `src/devices/` 清單。

## 致謝

- [Bluetooth-Devices/xiaomi-ble](https://github.com/Bluetooth-Devices/xiaomi-ble)（Apache-2.0）—— 解析、解密與小米雲端 client。本 repo 只是它的薄封裝。
- [ble_monitor 的 MiBeacon 協定筆記](https://home-is-where-you-hang-your-hack.github.io/ble_monitor/MiBeacon_protocol) —— 逆向工程參考。
- `tests/test_decode.py` 裡的測試向量取自 xiaomi-ble 自己的測試套件。

## 授權

MIT
