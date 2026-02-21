import asyncio
from bleak import BleakClient, BleakScanner

# These must match the UUIDs and Name in your Arduino code
DEVICE_NAME = "ESP32_BLE_Node"
CHARACTERISTIC_UUID = "beb5483e-36e1-4688-b7f5-ea07361b26a8"


def notification_handler(sender, data):
    """Callback function triggered whenever the ESP32 sends a notification."""
    print(f">> Received from ESP32: {data.decode('utf-8')}")


async def main():
    print(f"Scanning for {DEVICE_NAME}...")

    # Find the ESP32 by its broadcasted name
    device = await BleakScanner.find_device_by_name(DEVICE_NAME)

    if not device:
        print(
            f"Could not find {DEVICE_NAME}. Make sure the ESP32 is powered on and advertising."
        )
        return

    print(f"Found {DEVICE_NAME}. Connecting...")

    # Connect to the ESP32
    async with BleakClient(device) as client:
        print("Connected successfully!")

        # Subscribe to notifications to receive data from ESP32
        await client.start_notify(CHARACTERISTIC_UUID, notification_handler)

        # Send 5 messages to the ESP32
        for i in range(1, 6):
            message = f"Hello ESP32! Message {i}"
            print(f"<< Sending to ESP32: {message}")

            # Write data to the characteristic
            await client.write_gatt_char(CHARACTERISTIC_UUID, message.encode("utf-8"))

            # Wait a bit between writes so we can also see the incoming notifications
            await asyncio.sleep(2.5)

        # Keep listening for a few more seconds before exiting
        print("Done sending. Listening for 5 more seconds...")
        await asyncio.sleep(5)

        # Cleanly unsubscribe before disconnecting
        await client.stop_notify(CHARACTERISTIC_UUID)
        print("Disconnecting...")


if __name__ == "__main__":
    # Run the asynchronous main loop
    asyncio.run(main())
