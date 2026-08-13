#!/usr/bin/env python3
"""MCCGQ02HL（米家門窗感應器 2）純 Python 接收器 — 不需要 Home Assistant。

    pip install xiaomi-ble bleak

    # 1) 從小米雲端撈 bindkey（裝置需先用米家 APP 配對過一次）
    python mccgq02hl_watch.py key <小米帳號> <密碼> <MAC>

    # 2) 持續監聽開關門
    python mccgq02hl_watch.py watch <MAC> <bindkey-32hex>

macOS 注意：CoreBluetooth 不給 raw MAC，BLEDevice.address 是隨機 UUID。
解密的 AES-CCM nonce 需要真 MAC，所以下面用 _fake_device() 把已知 MAC
塞回去餵給 parser。Linux 上不需要這招，但這樣寫兩邊都能跑。
"""

import asyncio
import sys

import aiohttp
from bleak import BleakScanner
from bleak.backends.device import BLEDevice
from home_assistant_bluetooth import BluetoothServiceInfo
from xiaomi_ble import XiaomiBluetoothDeviceData, XiaomiCloudTokenFetch

FE95 = "0000fe95-0000-1000-8000-00805f9b34fb"


async def fetch_key(username: str, password: str, mac: str) -> None:
    async with aiohttp.ClientSession() as session:
        dev = await XiaomiCloudTokenFetch(username, password, session).get_device_info(mac)
    if dev is None:
        sys.exit(f"找不到 {mac}，確認帳號與 MAC 是否正確、裝置是否已配對")
    print(f"name    = {dev.name}\nmac     = {dev.mac}\nbindkey = {dev.bindkey}")


async def watch(mac: str, bindkey: str) -> None:
    mac = mac.upper()
    parser = XiaomiBluetoothDeviceData(bindkey=bytes.fromhex(bindkey))
    last: bool | None = None

    def on_adv(device: BLEDevice, adv) -> None:
        nonlocal last
        if FE95 not in adv.service_data:
            return
        # 用已知 MAC 重建 BLEDevice，繞過 macOS 的 UUID address。
        # str() 不可省：macOS 回的 name 是 objc.pyobjc_unicode，habluetooth 會拒收
        si = BluetoothServiceInfo.from_advertisement(
            BLEDevice(mac, str(device.name or ""), {}), adv, "local"
        )
        if not parser.supported(si):
            return
        update = parser.update(si)
        for key, value in update.binary_entity_values.items():
            if key.key == "opening" and value.native_value != last:
                last = value.native_value
                print(f"門 {'開' if last else '關'}  rssi={adv.rssi}", flush=True)

    print(f"監聽 {mac} 中，Ctrl-C 結束…", flush=True)
    async with BleakScanner(on_adv):
        await asyncio.Future()


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["key", user, pw, mac]:
            asyncio.run(fetch_key(user, pw, mac))
        case ["watch", mac, bindkey]:
            asyncio.run(watch(mac, bindkey))
        case _:
            sys.exit(__doc__)
