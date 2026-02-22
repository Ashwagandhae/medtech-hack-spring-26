import asyncio
import json
import os
import threading

from asgiref.sync import sync_to_async
from django.apps import AppConfig

DEVICE_NAME = "ESP32_BLE_Node"
CHAR_UUID   = "beb5483e-36e1-4688-b7f5-ea07361b26a8"


class DispenserConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "dispenser"

    def ready(self):
        # Django's dev-server autoreloader calls ready() twice (parent + child
        # process).  RUN_MAIN="true" is only set in the child, which is the one
        # that actually serves requests — so we start the bridge only there.
        if os.environ.get("RUN_MAIN") != "true":
            return

        t = threading.Thread(target=_run_bridge_thread, daemon=True, name="ble-bridge")
        t.start()
        print("[bridge] background thread started")


# ---------------------------------------------------------------------------
# Background thread entry-point
# ---------------------------------------------------------------------------

def _run_bridge_thread():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(_bridge_main())


# ---------------------------------------------------------------------------
# Async bridge logic
# ---------------------------------------------------------------------------

async def _on_lid_open():
    """Called when the ESP32 reports a lid-open event. Updates the DB directly."""
    from django.db import close_old_connections
    from .models import PillEvent, StreakTracker

    def _db_work():
        close_old_connections()
        tracker = StreakTracker.get()
        tracker.streak += 1
        tracker.save()
        PillEvent.objects.create(
            event_type=PillEvent.EventType.TAKEN,
            streak_at_event=tracker.streak,
            note="Lid opened (ESP32 BLE)",
        )
        return tracker.streak

    try:
        streak = await sync_to_async(_db_work)()
        print(f"[bridge] lid_open → streak={streak}")
    except Exception as e:
        print(f"[bridge] ERROR handling lid_open: {e}")


async def _on_cap_event(attached: bool):
    """Called when the ESP32 reports a cap_attached or cap_removed event."""
    from django.db import close_old_connections
    from .models import StreakTracker

    def _db_work():
        close_old_connections()
        tracker = StreakTracker.get()
        tracker.cap_attached = attached
        tracker.save(update_fields=["cap_attached"])

    try:
        await sync_to_async(_db_work)()
        print(f"[bridge] cap_{'attached' if attached else 'removed'}")
    except Exception as e:
        print(f"[bridge] ERROR handling cap event: {e}")


async def _poll_vibrations(ble_client):
    """Forward any pending vibration commands from the DB to the ESP32."""
    from django.db import close_old_connections
    from .models import PendingVibration

    def _next_cmd():
        close_old_connections()
        cmd = PendingVibration.objects.first()
        if cmd is None:
            return None
        data = {"duration_ms": cmd.duration_ms, "intensity": cmd.intensity}
        cmd.delete()
        return data

    while ble_client.is_connected:
        try:
            cmd = await sync_to_async(_next_cmd)()
            if cmd:
                payload = json.dumps({"type": "vibrate", **cmd}).encode("utf-8")
                await ble_client.write_gatt_char(CHAR_UUID, payload)
                print(f"[bridge] → ESP32 vibrate: {cmd['duration_ms']}ms @ {cmd['intensity']}%")
        except Exception as e:
            print(f"[bridge] ERROR in vibration poll: {e}")
        await asyncio.sleep(0.5)


async def _bridge_main():
    """Scan → connect → listen. Reconnects automatically on disconnect."""
    from bleak import BleakClient, BleakScanner

    while True:
        try:
            print(f"[bridge] scanning for '{DEVICE_NAME}' …")
            device = await BleakScanner.find_device_by_name(DEVICE_NAME, timeout=15)
            if device is None:
                print("[bridge] not found, retrying in 10 s …")
                await asyncio.sleep(10)
                continue

            print(f"[bridge] found {device.address}, connecting …")
            async with BleakClient(device) as client:
                # Capture the running loop so the sync callback can schedule tasks.
                loop = asyncio.get_running_loop()

                def notification_handler(sender, data):
                    msg = data.decode("utf-8").strip()
                    print(f"[bridge] ← ESP32: {msg}")
                    try:
                        payload = json.loads(msg)
                    except json.JSONDecodeError:
                        return
                    t = payload.get("type")
                    if t == "lid_open":
                        loop.create_task(_on_lid_open())
                    elif t in ("cap_attached", "cap_removed"):
                        loop.create_task(_on_cap_event(t == "cap_attached"))

                await client.start_notify(CHAR_UUID, notification_handler)
                print("[bridge] connected, listening …")
                await _poll_vibrations(client)

            print("[bridge] disconnected, reconnecting …")

        except Exception as e:
            print(f"[bridge] error: {e}, retrying in 5 s …")
            await asyncio.sleep(5)
