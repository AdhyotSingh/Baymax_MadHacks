#!/usr/bin/env python3
"""
Quick Gripper Test - Verify gripper commands work

This is a simple test to verify the gripper fix works.
Just tests grab/release without any tracking.
"""

import socket
import json
import time

PI_IP_ADDRESS = "10.141.54.76"
PI_PORT = 5005

def send_command(cmd):
    """Send UDP command to Pi"""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    message = json.dumps(cmd).encode('utf-8')
    sock.sendto(message, (PI_IP_ADDRESS, PI_PORT))
    sock.close()

def test_gripper():
    print("="*60)
    print("🤏 GRIPPER TEST")
    print("="*60)
    print(f"📡 Sending commands to {PI_IP_ADDRESS}:{PI_PORT}")
    print()

    # Test 1: Wake
    print("1️⃣  Sending WAKE command...")
    send_command({"cmd": "WAKE"})
    print("   ✅ Sent (robot should move to home)")
    time.sleep(3)

    # Test 2: Release (open gripper)
    print("\n2️⃣  Sending RELEASE command (open gripper)...")
    send_command({"cmd": "RELEASE"})
    print("   ✅ Sent (gripper should open in 1 second)")
    time.sleep(2)

    # Test 3: Grab (close gripper)
    print("\n3️⃣  Sending GRAB command (close gripper)...")
    send_command({"cmd": "GRAB"})
    print("   ✅ Sent (gripper should close in 2 seconds)")
    time.sleep(3)

    # Test 4: Release again
    print("\n4️⃣  Sending RELEASE command again...")
    send_command({"cmd": "RELEASE"})
    print("   ✅ Sent (gripper should open)")
    time.sleep(2)

    print("\n" + "="*60)
    print("✅ TEST COMPLETE")
    print("="*60)
    print()
    print("Did the gripper open and close?")
    print("  YES → Gripper fix works! 🎉")
    print("  NO  → Check Pi server logs for errors")
    print()

if __name__ == "__main__":
    try:
        test_gripper()
    except Exception as e:
        print(f"\n❌ Error: {e}")
        print("Make sure Pi server is running!")
