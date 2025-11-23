#!/usr/bin/env python3
import serial.tools.list_ports
import sys

print("="*60)
print("uArm Connection Tester")
print("="*60)

print("\nStep 1: Listing all serial ports...")
ports = list(serial.tools.list_ports.comports())

if not ports:
    print("❌ NO SERIAL PORTS FOUND!")
    print("\nTroubleshooting:")
    print("1. Is the robot USB cable plugged in?")
    print("2. Is the robot powered ON (check LED)?")
    print("3. Try a different USB port on the Pi")
    print("4. Run: lsusb (should see 'uArm' device)")
    sys.exit(1)

print(f"\n✅ Found {len(ports)} port(s):")
for port in ports:
    print(f"\n  Port: {port.device}")
    print(f"  Description: {port.description}")
    print(f"  Hardware ID: {port.hwid}")

    if 'USB' in port.device or 'ACM' in port.device:
        print(f"  ⭐ This looks like a USB device!")

print("\n" + "="*60)
print("Step 2: Testing uArm Swift API...")
print("="*60)

try:
    from uarm.wrapper import SwiftAPI
    print("✅ uarm package imported")

    print("\nAttempting to connect...")
    print("(This may take 10-15 seconds...)")

    try:
        swift = SwiftAPI()
        print("✅ CONNECTED!")

        print("\nTesting basic commands...")
        pos = swift.get_position()
        print(f"  Current position: {pos}")

        swift.set_buzzer(frequency=1000, duration=0.2)
        print("  ✅ Buzzer test (did you hear a beep?)")

        swift.disconnect()
        print("\n🎉 CONNECTION SUCCESSFUL!")

    except Exception as e:
        print(f"❌ Connection failed: {e}")
        print("\nCommon fixes:")
        print("1. Add user to dialout group:")
        print("   sudo usermod -a -G dialout $USER")
        print("   (then logout/login)")
        print("\n2. Stop ModemManager interference:")
        print("   sudo systemctl stop ModemManager")
        print("\n3. Check permissions:")
        print("   ls -la /dev/ttyUSB* /dev/ttyACM*")
        print("   (should be: crw-rw---- root dialout)")

except ImportError:
    print("❌ uarm package not installed!")
    print("\nInstall with:")
    print("  pip3 install pyuf-uarm")
    sys.exit(1)

print("\n" + "="*60)
