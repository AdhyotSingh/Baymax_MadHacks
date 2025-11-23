#!/usr/bin/env python3
"""
Raspberry Pi Server - uArm Swift Pro Control Bridge (Production Grade)
Receives JSON commands over WiFi and controls robot using uArm Python SDK.

Architecture: Headless server running on Raspberry Pi connected to uArm via USB.
Protocol: UDP socket listening on port 5005 for low-latency control (30 Hz).
SDK: Official uarm-python-sdk with SwiftAPI wrapper.

Author: Production-Grade Telekinetic Robot System
"""

import socket
import json
import time
import threading
from typing import Optional

# uArm Python SDK
try:
    from uarm.wrapper import SwiftAPI
except ImportError:
    print("❌ FATAL: uarm-python-sdk not installed!")
    print("   Run: cd uArm-Python-SDK && sudo python3 setup.py install")
    exit(1)

# ============================================================================
# CONFIGURATION
# ============================================================================

UDP_IP = "0.0.0.0"  # Listen on all interfaces
UDP_PORT = 5005     # Port for receiving commands

# Robot Safety Limits (millimeters)
X_MIN, X_MAX = 120, 280  # Near to far reach
Y_MIN, Y_MAX = -150, 150  # Left to right
Z_MIN, Z_MAX = 0, 150     # Bottom to top

# Movement speed (mm/min)
DEFAULT_SPEED = 100000  # Fast for real-time tracking

# ============================================================================
# ROBOT CONTROLLER
# ============================================================================

class uArmController:
    """
    Handles communication with uArm Swift Pro using official SDK.
    Auto-reconnects if USB connection drops.
    """

    def __init__(self):
        self.swift: Optional[SwiftAPI] = None
        self.connected = False
        self.connect()

    def connect(self):
        """Connect to uArm with auto-retry"""
        while not self.connected:
            try:
                print("🔌 Connecting to uArm Swift Pro...")

                # Initialize SwiftAPI (auto-detects USB port)
                self.swift = SwiftAPI()

                # CRITICAL: Wait for device to be ready
                print("⏳ Waiting for device ready...")
                self.swift.waiting_ready()

                # Set mode to normal position mode (mode=0)
                self.swift.set_mode(mode=0)
                time.sleep(0.5)

                # Get device info to verify connection
                device_info = self.swift.get_device_info()

                self.connected = True
                print(f"✅ Connected to uArm!")
                print(f"   Device: {device_info}")

                # Wake up the robot and open gripper
                print("🏠 Resetting to home position...")
                self.swift.reset(wait=True)
                time.sleep(1)

                # Open gripper on startup
                print("👐 Opening gripper...")
                self.swift.set_gripper(catch=False)
                time.sleep(1)

                print("🤖 Robot ready!")

            except Exception as e:
                print(f"⚠️ Connection failed: {e}")
                print(f"   Retrying in 3 seconds...")
                time.sleep(3)

    def move_to(self, x: float, y: float, z: float, speed: int = DEFAULT_SPEED):
        """
        Move to XYZ coordinates using SwiftAPI.

        Args:
            x: Forward/backward (120-280mm)
            y: Left/right (-150 to +150mm)
            z: Up/down (0-150mm)
            speed: Movement speed in mm/min

        SDK translates this to: G0 X{x} Y{y} Z{z} F{speed}
        """
        if not self.connected or not self.swift:
            print(f"❌ Not connected to uArm")
            return False

        try:
            # Clamp to safe ranges
            x = max(X_MIN, min(X_MAX, x))
            y = max(Y_MIN, min(Y_MAX, y))
            z = max(Z_MIN, min(Z_MAX, z))

            # Send position command (non-blocking by default)
            # wait=False means "fire and forget" for smooth tracking
            self.swift.set_position(
                x=x,
                y=y,
                z=z,
                speed=speed,
                wait=False  # Don't wait for completion (real-time mode)
            )

            return True

        except Exception as e:
            print(f"❌ Move error: {e}")
            self.connected = False
            # Attempt reconnection in background
            threading.Thread(target=self.connect, daemon=True).start()
            return False

    def get_position(self):
        """
        Get current robot position.

        Returns:
            tuple: (x, y, z) in millimeters or None if error
        """
        if not self.connected or not self.swift:
            return None

        try:
            position = self.swift.get_position()
            if position:
                # position is [x, y, z, rotation]
                return (position[0], position[1], position[2])
            return None
        except Exception as e:
            print(f"❌ Position read error: {e}")
            return None

    def grab(self):
        """
        Execute grab sequence using gripper.
        Closes gripper to catch object.
        """
        if not self.connected or not self.swift:
            print(f"❌ Not connected to uArm")
            return

        try:
            print("🤏 GRAB: Closing gripper...")

            # Close gripper to catch object
            self.swift.set_gripper(catch=True)
            time.sleep(2)  # IMPORTANT: Give motor time to physically squeeze

            print("✅ GRAB complete - Gripper closed")

        except Exception as e:
            print(f"❌ Grab error: {e}")
            import traceback
            traceback.print_exc()

    def release(self):
        """
        Release object by opening gripper.
        """
        if not self.connected or not self.swift:
            print(f"❌ Not connected to uArm")
            return

        try:
            print("👋 RELEASE: Opening gripper...")

            # Open gripper to release object
            self.swift.set_gripper(catch=False)
            time.sleep(1)

            print("✅ RELEASE complete - Gripper opened")

        except Exception as e:
            print(f"❌ Release error: {e}")
            import traceback
            traceback.print_exc()

    def rotate(self, angle: float):
        """
        Rotate base servo to specified angle.

        Args:
            angle: Rotation angle in degrees (-150 to 150)
        """
        if not self.connected or not self.swift:
            print(f"❌ Not connected to uArm")
            return

        try:
            angle = max(-150, min(150, angle))

            self.swift.set_servo_angle(servo_id=0, angle=90 + angle, wait=False)

        except Exception as e:
            print(f"❌ Rotate error: {e}")

    def wake(self):
        """
        Wake up / reset robot to home position.

        SDK translates to: M2400
        """
        if not self.connected or not self.swift:
            print(f"❌ Not connected to uArm")
            return

        try:
            print("🏠 WAKE: Resetting to home position...")

            # Reset (blocking call)
            self.swift.reset(wait=True)
            time.sleep(1)

            print("✅ WAKE complete - Robot at home position")

        except Exception as e:
            print(f"❌ Wake error: {e}")
            import traceback
            traceback.print_exc()

    def disconnect(self):
        """Safely disconnect from robot"""
        if self.swift:
            try:
                self.swift.disconnect()
                print("🔌 Disconnected from uArm")
            except:
                pass

# ============================================================================
# NETWORK SERVER
# ============================================================================

class CommandServer:
    """
    UDP server that receives JSON commands from Mac client.

    Protocol:
    - MOVE: {"cmd": "MOVE", "x": 200, "y": 0, "z": 100}
    - GRAB: {"cmd": "GRAB"}
    - RELEASE: {"cmd": "RELEASE"}
    - WAKE: {"cmd": "WAKE"}
    """

    def __init__(self, robot: uArmController):
        self.robot = robot
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)  # UDP
        self.sock.bind((UDP_IP, UDP_PORT))

        # Stats
        self.packets_received = 0
        self.last_stats_time = time.time()

        print(f"🌐 UDP Server listening on {UDP_IP}:{UDP_PORT}")

    def start(self):
        """Main server loop - runs forever"""
        print(f"🚀 Server ready! Waiting for commands from Mac...")
        print(f"   Send CTRL+C to stop\n")

        while True:
            try:
                # Receive UDP packet (non-blocking after first packet)
                data, addr = self.sock.recvfrom(1024)  # 1KB buffer

                self.packets_received += 1

                # Parse JSON command
                message = data.decode('utf-8')
                command = json.loads(message)

                # Handle command
                self.handle_command(command, addr)

                # Print stats every 5 seconds
                current_time = time.time()
                if current_time - self.last_stats_time >= 5.0:
                    packets_per_sec = self.packets_received / (current_time - self.last_stats_time)
                    print(f"📊 Stats: {packets_per_sec:.1f} packets/sec")
                    self.packets_received = 0
                    self.last_stats_time = current_time

            except json.JSONDecodeError as e:
                print(f"⚠️ Invalid JSON: {e}")
            except KeyboardInterrupt:
                print(f"\n🛑 Server stopped by user")
                break
            except Exception as e:
                print(f"❌ Server error: {e}")

    def handle_command(self, cmd: dict, addr):
        """Process incoming command"""
        cmd_type = cmd.get("cmd", "").upper()

        if cmd_type == "MOVE":
            # Move command: {"cmd": "MOVE", "x": 200, "y": 0, "z": 100}
            x = cmd.get("x", 200)
            y = cmd.get("y", 0)
            z = cmd.get("z", 100)

            # Don't print every MOVE (too verbose)
            # Uncomment for debugging:
            # print(f"📍 MOVE -> X:{x:.0f} Y:{y:.0f} Z:{z:.0f}")

            self.robot.move_to(x, y, z)

        elif cmd_type == "ROTATE":
            # Rotate command: {"cmd": "ROTATE", "angle": 90}
            angle = cmd.get("angle", 0)
            self.robot.rotate(angle)

        elif cmd_type == "GET_POSITION":
            # Get position command: {"cmd": "GET_POSITION"}
            position = self.robot.get_position()
            if position:
                # Send response back (optional, for future bidirectional protocol)
                response = json.dumps({
                    "type": "POSITION",
                    "x": position[0],
                    "y": position[1],
                    "z": position[2]
                }).encode('utf-8')
                self.sock.sendto(response, addr)

        elif cmd_type == "GRAB":
            print(f"🤏 GRAB command from {addr[0]}")
            self.robot.grab()

        elif cmd_type == "RELEASE":
            print(f"👋 RELEASE command from {addr[0]}")
            self.robot.release()

        elif cmd_type == "WAKE":
            print(f"🏠 WAKE command from {addr[0]}")
            self.robot.wake()

        else:
            print(f"⚠️ Unknown command: {cmd_type}")

# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

def main():
    print("=" * 60)
    print("🤖 RASPBERRY PI - UARM CONTROL SERVER")
    print("=" * 60)
    print("Production-Grade Telekinetic Robot System")
    print("=" * 60 + "\n")

    # Initialize robot
    robot = uArmController()

    # Start network server
    server = CommandServer(robot)

    try:
        server.start()
    except KeyboardInterrupt:
        print("\n🛑 Shutting down...")
    finally:
        robot.disconnect()

if __name__ == "__main__":
    main()
