"""
BLE bridge – standalone script (for testing without Django).

The bridge is now auto-started inside Django via dispenser/apps.py.
You only need to run this script directly if you want to test the
BLE connection independently of the web server.

    uv run ble_bridge.py
"""

import asyncio
import json
import sys

import httpx
from bleak import BleakClient, BleakScanner

DEVICE_NAME = "ESP32_BLE_Node"
CHAR_UUID   = "beb5483e-36e1-4688-b7f5-ea07361b26a8"
DJANGO_BASE = "http://127.0.0.1:8000"

# ---------------------------------------------------------------------------
# Notification handler (ESP32 → Mac)
# ---------------------------------------------------------------------------

def notification_handler(sender, data: bytearray):
    msg = data.decode("utf-8").strip()
    print(f"[bridge] ← ESP32: {msg}")
    try:
        payload = json.loads(msg)
    except json.JSONDecodeError:
        return  # not JSON, ignore

    if payload.get("type") == "lid_open":
        asyncio.get_event_loop().create_task(_on_lid_open())


async def _on_lid_open():
    try:
        async with httpx.AsyncClient() as client:
            r = await client.post(f"{DJANGO_BASE}/api/pill-taken/")
            data = r.json()
            print(f"[bridge] lid_open → pill-taken: streak={data.get('streak')}")
    except Exception as e:
        print(f"[bridge] ERROR posting pill-taken: {e}")


# ---------------------------------------------------------------------------
# Vibration polling (Mac → ESP32)
# ---------------------------------------------------------------------------

async def _poll_vibrations(ble_client: BleakClient):
    """Poll Django every 500 ms; forward any pending vibration command to ESP32."""
    async with httpx.AsyncClient() as http:
        while ble_client.is_connected:
            try:
                r = await http.get(f"{DJANGO_BASE}/api/vibrate/next/")
                if r.status_code == 200:
                    cmd = r.json()
                    payload = json.dumps({
                        "type":        "vibrate",
                        "duration_ms": cmd["duration_ms"],
                        "intensity":   cmd["intensity"],
                    }).encode("utf-8")
                    await ble_client.write_gatt_char(CHAR_UUID, payload)
                    print(f"[bridge] → ESP32 vibrate: {cmd}")
            except Exception as e:
                print(f"[bridge] ERROR in vibration poll: {e}")
            await asyncio.sleep(0.5)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

async def main():
    print(f"[bridge] scanning for '{DEVICE_NAME}' …")
    device = await BleakScanner.find_device_by_name(DEVICE_NAME, timeout=15)
    if device is None:
        print(f"[bridge] '{DEVICE_NAME}' not found. Is the ESP32 powered on?")
        sys.exit(1)

    print(f"[bridge] found device at {device.address}")
    async with BleakClient(device) as client:
        print(f"[bridge] connected. Listening for events …")
        await client.start_notify(CHAR_UUID, notification_handler)
        await _poll_vibrations(client)  # runs until disconnected

    print("[bridge] disconnected.")


if __name__ == "__main__":
    asyncio.run(main())
