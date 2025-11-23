#!/usr/bin/env python3
"""
IMPROVED Robot Tracking Test - Production Grade with Motor Protection

Key Improvements:
- Deadband threshold: Only sends commands if moved >5 pixels (prevents motor spam)
- Reduced update rate: 10 Hz instead of 30 Hz (motor protection)
- Movement smoothing: Averages last 5 positions (reduces jitter)
- Rigorous IK validation: Validates all coordinates are reachable
- Better diagnostics: Shows skipped commands, movement deltas, validation status
"""

import asyncio
import cv2
import numpy as np
import socket
import json
import time
import csv
from datetime import datetime
from typing import Optional, Tuple, List
from collections import deque

# Import IK validation
import sys
sys.path.append('/Users/revanshphull/spoovis')
from modules.kinematics import compute_inverse_kinematics

# ============================================================================
# CONFIGURATION
# ============================================================================

PI_IP_ADDRESS = "10.141.54.76"  # Your Pi's IP
PI_PORT = 5005

# Camera Settings
CAMERA_INDEX = 0
FRAME_WIDTH = 640
FRAME_HEIGHT = 480

# Coordinate Mapping (millimeters)
ROBOT_X_MIN, ROBOT_X_MAX = 120, 280
ROBOT_Y_MIN, ROBOT_Y_MAX = -150, 150
ROBOT_Z_HOVER = 100

# Blue Detection
BLUE_HSV_LOWER = np.array([90, 80, 80])
BLUE_HSV_UPPER = np.array([140, 255, 255])

# MOTOR PROTECTION SETTINGS
DEADBAND_PIXELS = 5  # Only send command if moved >5 pixels
UPDATE_RATE_HZ = 10  # 10 Hz instead of 30 Hz (safer for motors)
SMOOTHING_WINDOW = 5  # Average last 5 positions

# ============================================================================
# COORDINATE VALIDATOR
# ============================================================================

class CoordinateValidator:
    """
    Rigorous mathematical validation of robot coordinates using IK system.
    Ensures all commands are physically reachable before sending.
    """

    def __init__(self):
        self.valid_count = 0
        self.invalid_count = 0
        self.last_error = None

    def validate_position(self, x_mm: float, y_mm: float, z_mm: float) -> Tuple[bool, str]:
        """
        Validate if position is reachable using inverse kinematics.

        Args:
            x_mm, y_mm, z_mm: Position in millimeters

        Returns:
            (is_valid, message)
        """
        try:
            # Convert mm to meters for IK
            x_m = x_mm / 1000.0
            y_m = y_mm / 1000.0
            z_m = z_mm / 1000.0

            # Attempt to compute IK solution
            # If this succeeds, position is reachable
            joint_angles = compute_inverse_kinematics(x_m, y_m, z_m, include_gripper=False)

            self.valid_count += 1
            return True, "Position reachable"

        except ValueError as e:
            self.invalid_count += 1
            self.last_error = str(e)
            return False, str(e)

    def get_stats(self):
        """Get validation statistics"""
        total = self.valid_count + self.invalid_count
        if total == 0:
            return {"valid": 0, "invalid": 0, "success_rate": 0.0}
        return {
            "valid": self.valid_count,
            "invalid": self.invalid_count,
            "success_rate": self.valid_count / total * 100
        }

# ============================================================================
# DATA LOGGER
# ============================================================================

class MovementLogger:
    """Enhanced logger with motor protection metrics"""

    def __init__(self):
        self.filename = f"robot_test_improved_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        self.data_points = []

        # Create CSV file with headers
        with open(self.filename, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([
                'timestamp',
                'pixel_x', 'pixel_y',
                'robot_x', 'robot_y', 'robot_z',
                'distance_from_center',
                'command_sent',  # True if command actually sent
                'skip_reason',   # Why command was skipped (if any)
                'ik_valid'       # IK validation result
            ])

        print(f"📝 Logging to: {self.filename}")

    def log_movement(self, pixel_x: int, pixel_y: int,
                     robot_x: int, robot_y: int, robot_z: int,
                     command_sent: bool, skip_reason: str = "",
                     ik_valid: bool = True):
        """Log a single movement data point with enhanced metrics"""

        # Calculate distance from screen center
        center_x, center_y = FRAME_WIDTH // 2, FRAME_HEIGHT // 2
        distance = np.sqrt((pixel_x - center_x)**2 + (pixel_y - center_y)**2)

        data = [
            datetime.now().isoformat(),
            pixel_x, pixel_y,
            robot_x, robot_y, robot_z,
            round(distance, 2),
            command_sent,
            skip_reason,
            ik_valid
        ]

        self.data_points.append(data)

        # Write to CSV every 10 points (1 second at 10 Hz)
        if len(self.data_points) >= 10:
            with open(self.filename, 'a', newline='') as f:
                writer = csv.writer(f)
                writer.writerows(self.data_points)
            self.data_points = []

# ============================================================================
# ROBOT REMOTE WITH MOTOR PROTECTION
# ============================================================================

class RobotRemote:
    """Enhanced robot remote with deadband and rate limiting"""

    def __init__(self, pi_ip: str, pi_port: int):
        self.pi_ip = pi_ip
        self.pi_port = pi_port
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

        # State tracking
        self.commands_sent = 0
        self.commands_skipped = 0
        self.last_pixel_pos = None
        self.last_robot_pos = None
        self.last_send_time = 0

        # Movement smoothing
        self.position_buffer = deque(maxlen=SMOOTHING_WINDOW)

        # Coordinate validator
        self.validator = CoordinateValidator()

        print(f"🌐 Connected to Pi: {pi_ip}:{pi_port}")
        print(f"🛡️  Motor protection enabled:")
        print(f"   - Deadband: {DEADBAND_PIXELS} pixels")
        print(f"   - Update rate: {UPDATE_RATE_HZ} Hz")
        print(f"   - Smoothing: {SMOOTHING_WINDOW} samples")

    def send_command(self, command: dict):
        """Send JSON command via UDP"""
        try:
            message = json.dumps(command).encode('utf-8')
            self.sock.sendto(message, (self.pi_ip, self.pi_port))
            self.commands_sent += 1
        except Exception as e:
            print(f"❌ Network error: {e}")

    def should_send_update(self, pixel_x: int, pixel_y: int) -> Tuple[bool, str]:
        """
        Determine if we should send an update based on deadband and rate limiting.

        Returns:
            (should_send, skip_reason)
        """
        current_time = time.time()

        # Check rate limit (10 Hz = 0.1 second minimum interval)
        time_since_last = current_time - self.last_send_time
        if time_since_last < (1.0 / UPDATE_RATE_HZ):
            return False, "rate_limit"

        # Check deadband (only send if moved >5 pixels)
        if self.last_pixel_pos is not None:
            dx = abs(pixel_x - self.last_pixel_pos[0])
            dy = abs(pixel_y - self.last_pixel_pos[1])

            if dx < DEADBAND_PIXELS and dy < DEADBAND_PIXELS:
                self.commands_skipped += 1
                return False, "deadband"

        return True, ""

    def update_position(self, pixel_x: int, pixel_y: int):
        """
        Convert pixels to robot coords with smoothing and validation.

        Returns:
            (robot_coords, command_sent, skip_reason, ik_valid)
        """
        # Map screen coordinates to robot (millimeters)
        robot_y = np.interp(pixel_x, [0, FRAME_WIDTH], [ROBOT_Y_MAX, ROBOT_Y_MIN])
        robot_x = np.interp(pixel_y, [0, FRAME_HEIGHT], [ROBOT_X_MAX, ROBOT_X_MIN])
        robot_z = ROBOT_Z_HOVER

        # Add to smoothing buffer
        self.position_buffer.append((robot_x, robot_y, robot_z))

        # Calculate smoothed position (average of last N samples)
        if len(self.position_buffer) >= 2:
            avg_x = sum(p[0] for p in self.position_buffer) / len(self.position_buffer)
            avg_y = sum(p[1] for p in self.position_buffer) / len(self.position_buffer)
            avg_z = sum(p[2] for p in self.position_buffer) / len(self.position_buffer)
            robot_x, robot_y, robot_z = avg_x, avg_y, avg_z

        # Round for cleaner values
        robot_x = round(robot_x)
        robot_y = round(robot_y)
        robot_z = round(robot_z)

        # Validate with IK system
        ik_valid, ik_message = self.validator.validate_position(robot_x, robot_y, robot_z)

        if not ik_valid:
            return (robot_x, robot_y, robot_z), False, f"ik_invalid:{ik_message}", False

        # Check if we should send update
        should_send, skip_reason = self.should_send_update(pixel_x, pixel_y)

        if should_send:
            # Send command
            self.move(robot_x, robot_y, robot_z)
            self.last_send_time = time.time()
            self.last_pixel_pos = (pixel_x, pixel_y)
            self.last_robot_pos = (robot_x, robot_y, robot_z)
            return (robot_x, robot_y, robot_z), True, "", True
        else:
            return (robot_x, robot_y, robot_z), False, skip_reason, True

    def move(self, x: float, y: float, z: float):
        """Send MOVE command"""
        self.send_command({"cmd": "MOVE", "x": x, "y": y, "z": z})

    def grab(self):
        """Send GRAB command"""
        self.send_command({"cmd": "GRAB"})
        print(f"🤏 GRAB command sent")

    def release(self):
        """Send RELEASE command"""
        self.send_command({"cmd": "RELEASE"})
        print(f"👋 RELEASE command sent")

    def wake(self):
        """Send WAKE command"""
        self.send_command({"cmd": "WAKE"})
        print(f"🏠 WAKE command sent")

    def get_stats(self):
        """Get robot remote statistics"""
        total = self.commands_sent + self.commands_skipped
        skip_rate = (self.commands_skipped / total * 100) if total > 0 else 0
        return {
            "sent": self.commands_sent,
            "skipped": self.commands_skipped,
            "skip_rate": skip_rate,
            "validator": self.validator.get_stats()
        }

# ============================================================================
# VISION TRACKER (unchanged)
# ============================================================================

class VisionTracker:
    """Enhanced vision tracker with diagnostic overlays"""

    def __init__(self, camera_index: int = 0):
        self.cap = cv2.VideoCapture(camera_index)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_WIDTH)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_HEIGHT)

        self.blue_position: Optional[Tuple[int, int]] = None
        self.last_frame: Optional[np.ndarray] = None

        print(f"📹 Camera ready: {FRAME_WIDTH}x{FRAME_HEIGHT}")

    def get_frame(self):
        """Capture frame"""
        ret, frame = self.cap.read()
        if ret:
            self.last_frame = frame
            return frame
        return None

    def track_blue_object(self, frame: np.ndarray):
        """Track blue object with enhanced visualization"""

        # Convert BGR → HSV
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

        # Create blue mask
        mask = cv2.inRange(hsv, BLUE_HSV_LOWER, BLUE_HSV_UPPER)

        # Morphological operations
        kernel = np.ones((5, 5), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)

        # Find contours
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        if contours:
            # Get largest contour
            largest_contour = max(contours, key=cv2.contourArea)
            area = cv2.contourArea(largest_contour)

            if area > 500:
                # Calculate centroid
                M = cv2.moments(largest_contour)
                if M["m00"] != 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])

                    # Draw visualization
                    cv2.drawContours(frame, [largest_contour], -1, (0, 255, 0), 3)
                    cv2.circle(frame, (cx, cy), 15, (0, 255, 0), -1)
                    cv2.circle(frame, (cx, cy), 20, (255, 255, 255), 2)
                    cv2.line(frame, (cx-30, cy), (cx+30, cy), (0, 255, 0), 3)
                    cv2.line(frame, (cx, cy-30), (cx, cy+30), (0, 255, 0), 3)

                    self.blue_position = (cx, cy)
                    return (cx, cy)

        self.blue_position = None
        return None

    def release(self):
        """Release camera"""
        self.cap.release()

# ============================================================================
# IMPROVED TEST SYSTEM
# ============================================================================

class ImprovedTestSystem:
    """Production-grade testing system with motor protection"""

    def __init__(self):
        self.remote = RobotRemote(PI_IP_ADDRESS, PI_PORT)
        self.vision = VisionTracker(CAMERA_INDEX)
        self.logger = MovementLogger()

        # Stats
        self.running = True
        self.tracking_active = False
        self.frame_count = 0
        self.start_time = time.time()

        print(f"\n{'='*70}")
        print(f"🧪 IMPROVED ROBOT TRACKING TEST - MOTOR PROTECTION ENABLED")
        print(f"{'='*70}")
        print(f"📍 Point webcam at robot with blue can")
        print(f"⌨️  Controls:")
        print(f"   Q - Quit")
        print(f"   W - Wake/Home")
        print(f"   G - Grab")
        print(f"   R - Release")
        print(f"   SPACE - Toggle tracking on/off")
        print(f"{'='*70}\n")

    async def test_loop(self):
        """Main test loop with reduced update rate"""

        while self.running:
            # Get frame
            frame = self.vision.get_frame()
            if frame is None:
                continue

            self.frame_count += 1

            # Draw grid overlay
            self.draw_grid(frame)

            # Track blue object
            blue_pos = self.vision.track_blue_object(frame)

            if blue_pos and self.tracking_active:
                # Convert to robot coords with motor protection
                result = self.remote.update_position(blue_pos[0], blue_pos[1])
                robot_coords, command_sent, skip_reason, ik_valid = result

                # Log movement (even if skipped, for analysis)
                self.logger.log_movement(
                    blue_pos[0], blue_pos[1],
                    robot_coords[0], robot_coords[1], robot_coords[2],
                    command_sent, skip_reason, ik_valid
                )

                # Display info on frame
                self.draw_tracking_info(frame, blue_pos, robot_coords,
                                       command_sent, skip_reason, ik_valid)

            # Draw status overlay
            self.draw_status_overlay(frame)

            # Show frame
            cv2.imshow("Improved Robot Tracking Test - Press Q to quit", frame)

            # Handle keyboard
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                self.running = False
            elif key == ord('w'):
                self.remote.wake()
            elif key == ord('g'):
                self.remote.grab()
            elif key == ord('r'):
                self.remote.release()
            elif key == ord(' '):  # Spacebar
                self.tracking_active = not self.tracking_active
                status = "ON" if self.tracking_active else "OFF"
                print(f"🎯 Tracking: {status}")

            await asyncio.sleep(0.001)

    def draw_grid(self, frame):
        """Draw reference grid on frame"""
        center_x, center_y = FRAME_WIDTH // 2, FRAME_HEIGHT // 2
        cv2.line(frame, (center_x, 0), (center_x, FRAME_HEIGHT), (128, 128, 128), 1)
        cv2.line(frame, (0, center_y), (FRAME_WIDTH, center_y), (128, 128, 128), 1)

    def draw_tracking_info(self, frame, pixel_pos, robot_pos,
                          command_sent, skip_reason, ik_valid):
        """Draw enhanced tracking information with motor protection status"""

        px, py = pixel_pos
        rx, ry, rz = robot_pos

        # Background box
        cv2.rectangle(frame, (5, 5), (450, 180), (0, 0, 0), -1)

        # Color based on status
        border_color = (0, 255, 0) if command_sent else (128, 128, 128)
        cv2.rectangle(frame, (5, 5), (450, 180), border_color, 2)

        # Text overlays
        y_offset = 30
        cv2.putText(frame, f"Screen: ({px}, {py})", (10, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

        y_offset += 30
        cv2.putText(frame, f"Robot: X={rx} Y={ry} Z={rz}", (10, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

        y_offset += 30
        # Command status
        if command_sent:
            status_text = "COMMAND SENT"
            status_color = (0, 255, 0)
        else:
            status_text = f"SKIPPED: {skip_reason}"
            status_color = (128, 128, 128)
        cv2.putText(frame, status_text, (10, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, status_color, 2)

        y_offset += 30
        # IK validation status
        ik_text = "IK: VALID" if ik_valid else "IK: INVALID"
        ik_color = (0, 255, 0) if ik_valid else (0, 0, 255)
        cv2.putText(frame, ik_text, (10, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, ik_color, 2)

    def draw_status_overlay(self, frame):
        """Draw system status with motor protection metrics"""

        # Calculate FPS
        elapsed = time.time() - self.start_time
        fps = self.frame_count / elapsed if elapsed > 0 else 0

        # Get stats
        stats = self.remote.get_stats()

        # Status box (top right)
        box_x = FRAME_WIDTH - 280
        cv2.rectangle(frame, (box_x, 5), (FRAME_WIDTH - 5, 220), (0, 0, 0), -1)
        cv2.rectangle(frame, (box_x, 5), (FRAME_WIDTH - 5, 220), (255, 255, 255), 2)

        # Status text
        y_offset = 25
        status_color = (0, 255, 0) if self.tracking_active else (128, 128, 128)
        status_text = "TRACKING" if self.tracking_active else "PAUSED"
        cv2.putText(frame, f"Status: {status_text}", (box_x + 10, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, status_color, 1)

        y_offset += 25
        cv2.putText(frame, f"FPS: {fps:.1f}", (box_x + 10, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

        y_offset += 25
        cv2.putText(frame, f"Commands sent: {stats['sent']}", (box_x + 10, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

        y_offset += 25
        cv2.putText(frame, f"Commands skipped: {stats['skipped']}", (box_x + 10, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 128, 0), 1)

        y_offset += 25
        cv2.putText(frame, f"Skip rate: {stats['skip_rate']:.1f}%", (box_x + 10, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 1)

        y_offset += 30
        val_stats = stats['validator']
        cv2.putText(frame, f"IK Valid: {val_stats['valid']}", (box_x + 10, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

        y_offset += 25
        cv2.putText(frame, f"IK Invalid: {val_stats['invalid']}", (box_x + 10, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 1)

        y_offset += 30
        cv2.putText(frame, f"Press SPACE", (box_x + 10, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 0), 1)
        y_offset += 18
        cv2.putText(frame, f"to start/stop", (box_x + 10, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 0), 1)

    def cleanup(self):
        """Cleanup and show detailed summary"""
        print(f"\n{'='*70}")
        print(f"📊 IMPROVED TEST SUMMARY")
        print(f"{'='*70}")

        elapsed = time.time() - self.start_time
        print(f"⏱️  Duration: {elapsed:.1f} seconds")
        print(f"📸 Frames captured: {self.frame_count}")
        print(f"📈 Average FPS: {self.frame_count / elapsed:.1f}")

        stats = self.remote.get_stats()
        print(f"\n🤖 Motor Protection Stats:")
        print(f"   Commands sent: {stats['sent']}")
        print(f"   Commands skipped: {stats['skipped']}")
        print(f"   Skip rate: {stats['skip_rate']:.1f}% (higher = better motor protection)")

        val_stats = stats['validator']
        print(f"\n🧮 IK Validation Stats:")
        print(f"   Valid positions: {val_stats['valid']}")
        print(f"   Invalid positions: {val_stats['invalid']}")
        print(f"   Success rate: {val_stats['success_rate']:.1f}%")

        print(f"\n📝 Log file: {self.logger.filename}")
        print(f"{'='*70}\n")

        self.vision.release()
        cv2.destroyAllWindows()

# ============================================================================
# MAIN
# ============================================================================

async def main():
    system = ImprovedTestSystem()

    try:
        await system.test_loop()
    except KeyboardInterrupt:
        print(f"\n⚠️ Interrupted by user")
    finally:
        system.cleanup()

if __name__ == "__main__":
    asyncio.run(main())
