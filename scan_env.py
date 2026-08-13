#!/usr/bin/env python3
"""掃描環境中的 BLE 裝置，特別標出 MiBeacon（0xFE95）小米裝置。

    python scan_env.py [秒數]
"""

import asyncio
import sys

from bleak import BleakScanner
from bleak.backends.device import BLEDevice
from home_assistant_bluetooth import BluetoothServiceInfo
from xiaomi_ble import XiaomiBluetoothDeviceData

FE95 = "0000fe95-0000-1000-8000-00805f9b34fb"

xiaomi: dict[str, dict] = {}
others: dict[str, dict] = {}


def on_adv(device: BLEDevice, adv) -> None:
    addr = device.address
    name = str(device.name or adv.local_name or "")
    if FE95 in adv.service_data:
        raw = adv.service_data[FE95]
        # MiBeacon: frame_control(2) + product_id(2, LE) + counter(1) + mac(6, LE)
        # 這個偏移假設 frame_control 的 hasMacAddress bit 有設；MCCGQ02HL 一定有，
        # 但別的裝置未必。這是診斷用腳本，真正的解析交給 xiaomi-ble。
        pid = int.from_bytes(raw[2:4], "little")
        mac = ":".join(f"{b:02X}" for b in reversed(raw[5:11])) if len(raw) >= 11 else "?"
        frame_ctrl = int.from_bytes(raw[0:2], "little")
        encrypted = bool(frame_ctrl & 0x0008)
        model = "?"
        try:
            p = XiaomiBluetoothDeviceData()
            si = BluetoothServiceInfo.from_advertisement(BLEDevice(mac, name, {}), adv, "local")
            if p.supported(si):
                u = p.update(si)
                dev = u.devices.get(None)
                if dev:
                    model = f"{dev.model} / {dev.name}"
        except Exception as e:  # 未帶 bindkey 時解不開內容是正常的
            model = f"(parser: {type(e).__name__})"
        xiaomi[addr] = dict(mac=mac, pid=pid, enc=encrypted, model=model,
                            rssi=adv.rssi, raw=raw.hex())
    else:
        others[addr] = dict(name=name, rssi=adv.rssi,
                            mfr=list(adv.manufacturer_data.keys()),
                            svc=len(adv.service_data))


async def main(seconds: float) -> None:
    print(f"掃描 {seconds:.0f} 秒…", flush=True)
    async with BleakScanner(on_adv):
        await asyncio.sleep(seconds)

    print(f"\n=== MiBeacon / 小米裝置（0xFE95）：{len(xiaomi)} 台 ===")
    for addr, d in xiaomi.items():
        lock = "加密" if d["enc"] else "明文"
        print(f"  MAC {d['mac']}  pid=0x{d['pid']:04X}  {lock}  rssi={d['rssi']}")
        print(f"      型號: {d['model']}")
        print(f"      raw : {d['raw']}")

    print(f"\n=== 其他 BLE 裝置：{len(others)} 台 ===")
    for addr, d in sorted(others.items(), key=lambda kv: -kv[1]["rssi"])[:15]:
        mfr = ",".join(f"0x{m:04X}" for m in d["mfr"]) or "-"
        print(f"  {d['rssi']:>4} dBm  {d['name'][:28]:28} mfr={mfr}")


if __name__ == "__main__":
    asyncio.run(main(float(sys.argv[1]) if len(sys.argv) > 1 else 30.0))
