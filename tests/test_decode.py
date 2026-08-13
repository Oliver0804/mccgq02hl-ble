#!/usr/bin/env python3
"""離線驗證解密流程 — 不需要實體裝置。

    python tests/test_decode.py

測試向量（payload、MAC、bindkey）取自 Bluetooth-Devices/xiaomi-ble 的公開
測試套件 tests/test_parser.py::test_Xiaomi_MCCGQ02HL。
"""

import sys

from bleak.backends.device import BLEDevice
from bleak.backends.scanner import AdvertisementData
from home_assistant_bluetooth import BluetoothServiceInfo
from xiaomi_ble import XiaomiBluetoothDeviceData

FE95 = "0000fe95-0000-1000-8000-00805f9b34fb"

PAYLOAD = b"XX\x8b\t\xa3\xae!\x81\xec\xaa\xe4\x0e,U<\x04\x00\x00\xd2\x8aP\x0c"
MAC = "E4:AA:EC:81:21:AE"
BINDKEY = "017e52d2684779298709b117c0a75a7b"


def main() -> int:
    adv = AdvertisementData(
        local_name="test",
        manufacturer_data={},
        service_data={FE95: PAYLOAD},
        service_uuids=[FE95],
        tx_power=-127,
        rssi=-60,
        platform_data=(),
    )
    si = BluetoothServiceInfo.from_advertisement(
        BLEDevice(MAC, "test", {}), adv, "local"
    )

    parser = XiaomiBluetoothDeviceData(bindkey=bytes.fromhex(BINDKEY))
    assert parser.supported(si), "parser 不認得這筆廣播"
    assert parser.bindkey_verified, "bindkey 驗證失敗（AES-CCM MIC 對不上）"

    update = parser.update(si)
    assert update.title == "Door/Window Sensor 21AE (MCCGQ02HL)", update.title

    values = {k.key: v.native_value for k, v in update.binary_entity_values.items()}
    assert values.get("opening") is True, values

    print(f"OK  {update.title}")
    for key, value in values.items():
        print(f"    {key} = {value}")
    for k, v in update.entity_values.items():
        print(f"    {k.key} = {v.native_value}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
