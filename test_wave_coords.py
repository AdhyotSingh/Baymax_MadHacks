#!/usr/bin/env python3
"""
🤚 QUICK WAVE COORDINATE TESTER
Test wave gesture at specific coordinates to find the perfect position
"""

import socket
import json
import time
import sys

# Pi configuration
PI_IP = "10.141.54.76"
PI_PORT = 5005

# ⚠️ ADJUST THESE COORDINATES TO TEST DIFFERENT POSITIONS ⚠️
# Format: (x, y, z)
# x: Forward/back (higher = more forward)
# y: Left/right (negative = left, positive = right)
# z: Up/down (higher = higher up)

TEST_HOME_POSITION = (100, 0, 100)  # Starting position
TEST_WAVE_HEIGHT = 100               # Z coordinate for wave
TEST_WAVE_AMPLITUDE = 80             # How far left/right to wave

# Wave sequence will be:
# 1. Move to home position
# 2. Wave left
# 3. Wave right
# 4. Wave left
# 5. Wave right
# 6. Return to home


class QuickRobotTest:
    def __init__(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.settimeout(0.1)
        print(f"📡 Connecting to Pi at {PI_IP}:{PI_PORT}")

    def send_command(self, command: dict):
        try:
            message = json.dumps(command).encode('utf-8')
            self.sock.sendto(message, (PI_IP, PI_PORT))
            print(f"  ✅ Sent: {command}")
        except Exception as e:
            print(f"  ❌ Error: {e}")

    def move(self, x: int, y: int, z: int, duration: float = 0.5):
        """Move to position and wait"""
        print(f"\n🤖 Moving to: ({x}, {y}, {z})")
        self.send_command({"cmd": "MOVE", "x": x, "y": y, "z": z})
        time.sleep(duration)

    def test_wave_sequence(self):
        """Test the wave gesture at configured coordinates"""
        x, y, z = TEST_HOME_POSITION

        print("\n" + "="*60)
        print("🤚 TESTING WAVE GESTURE")
        print("="*60)
        print(f"\nHome Position: ({x}, {y}, {z})")
        print(f"Wave Height: {TEST_WAVE_HEIGHT}")
        print(f"Wave Amplitude: ±{TEST_WAVE_AMPLITUDE}")
        print("\n" + "="*60)

        # Move to home position
        print("\n1️⃣ Moving to HOME position...")
        self.move(x, y, z, 1.0)
        time.sleep(0.5)

        # Wave left
        print("\n2️⃣ Waving LEFT...")
        self.move(x, -TEST_WAVE_AMPLITUDE, TEST_WAVE_HEIGHT, 0.3)

        # Wave right
        print("\n3️⃣ Waving RIGHT...")
        self.move(x, TEST_WAVE_AMPLITUDE, TEST_WAVE_HEIGHT, 0.3)

        # Wave left
        print("\n4️⃣ Waving LEFT...")
        self.move(x, -TEST_WAVE_AMPLITUDE, TEST_WAVE_HEIGHT, 0.3)

        # Wave right
        print("\n5️⃣ Waving RIGHT...")
        self.move(x, TEST_WAVE_AMPLITUDE, TEST_WAVE_HEIGHT, 0.3)

        # Return to home
        print("\n6️⃣ Returning to HOME...")
        self.move(x, y, z, 0.5)

        print("\n" + "="*60)
        print("✅ WAVE SEQUENCE COMPLETE!")
        print("="*60)

    def test_single_position(self, x: int, y: int, z: int):
        """Test a single position"""
        print(f"\n🎯 Testing position: ({x}, {y}, {z})")
        self.move(x, y, z, 1.0)

    def home(self):
        """Send robot to safe home position"""
        print("\n🏠 Sending robot to HOME/WAKE position...")
        self.send_command({"cmd": "WAKE"})
        time.sleep(1.0)


def print_menu():
    """Print interactive menu"""
    print("\n" + "="*60)
    print("🤚 WAVE COORDINATE TESTER")
    print("="*60)
    print("\nCurrent Settings:")
    print(f"  Home Position: {TEST_HOME_POSITION}")
    print(f"  Wave Height: {TEST_WAVE_HEIGHT}")
    print(f"  Wave Amplitude: ±{TEST_WAVE_AMPLITUDE}")
    print("\nOptions:")
    print("  1 - Test full wave sequence")
    print("  2 - Test home position only")
    print("  3 - Test left position")
    print("  4 - Test right position")
    print("  5 - Test custom position (you input x,y,z)")
    print("  h - Send to home/wake")
    print("  q - Quit")
    print("="*60)


def main():
    print("\n🚀 Quick Wave Coordinate Tester")
    print("Use this to find the perfect wave position for your demo!\n")

    robot = QuickRobotTest()

    # Check if Pi is reachable
    print("\n📡 Testing Pi connection...")
    try:
        import subprocess
        result = subprocess.run(['ping', '-c', '1', '-W', '1', PI_IP],
                              capture_output=True, timeout=2)
        if result.returncode == 0:
            print(f"✅ Pi is reachable at {PI_IP}")
        else:
            print(f"⚠️ Warning: Cannot ping Pi at {PI_IP}")
            print("   Continuing anyway - robot may not respond")
    except:
        print("⚠️ Could not test Pi connection")

    # Interactive mode
    while True:
        print_menu()
        choice = input("\nEnter choice: ").strip().lower()

        if choice == '1':
            robot.test_wave_sequence()

        elif choice == '2':
            x, y, z = TEST_HOME_POSITION
            robot.test_single_position(x, y, z)

        elif choice == '3':
            x, y, _ = TEST_HOME_POSITION
            robot.test_single_position(x, -TEST_WAVE_AMPLITUDE, TEST_WAVE_HEIGHT)

        elif choice == '4':
            x, y, _ = TEST_HOME_POSITION
            robot.test_single_position(x, TEST_WAVE_AMPLITUDE, TEST_WAVE_HEIGHT)

        elif choice == '5':
            try:
                coords = input("Enter x,y,z (e.g., 100,0,100): ").strip()
                x, y, z = map(int, coords.split(','))
                robot.test_single_position(x, y, z)
            except Exception as e:
                print(f"❌ Invalid input: {e}")
                print("   Format: x,y,z (e.g., 100,0,100)")

        elif choice == 'h':
            robot.home()

        elif choice == 'q':
            print("\n👋 Goodbye!")
            break

        else:
            print("❌ Invalid choice")

        time.sleep(1)


if __name__ == "__main__":
    print("\n" + "="*60)
    print("⚙️  CONFIGURATION")
    print("="*60)
    print("\nTo change test coordinates, edit this file:")
    print(f"  {__file__}")
    print("\nLines to modify:")
    print(f"  TEST_HOME_POSITION = {TEST_HOME_POSITION}")
    print(f"  TEST_WAVE_HEIGHT = {TEST_WAVE_HEIGHT}")
    print(f"  TEST_WAVE_AMPLITUDE = {TEST_WAVE_AMPLITUDE}")
    print("="*60)

    input("\nPress ENTER to continue...")

    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️ Interrupted by user")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
