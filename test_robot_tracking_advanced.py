#!/usr/bin/env python3
"""
ADVANCED Robot Tracking Test - With Position Feedback and Dual Tracking

New Features:
- Gripper commands (not vacuum pump!)
- Robot position feedback (queries actual position from robot)
- Dual color tracking (blue object + red robot end-effector)
- Position error visualization (where robot SHOULD be vs WHERE IT IS)
- Improved coordinate transformation with calibration
- Movement prediction and smoothing
- Comprehensive diagnostics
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
# These may need calibration!
ROBOT_X_MIN, ROBOT_X_MAX = 120, 280
ROBOT_Y_MIN, ROBOT_Y_MAX = -150, 150
ROBOT_Z_HOVER = 100

# Color Detection - DUAL TRACKING
# Blue for target object
BLUE_HSV_LOWER = np.array([90, 80, 80])
BLUE_HSV_UPPER = np.array([140, 255, 255])

# Red for robot end-effector (optional - put red tape on gripper!)
RED_HSV_LOWER = np.array([0, 100, 100])
RED_HSV_UPPER = np.array([10, 255, 255])

# Motor Protection
DEADBAND_PIXELS = 5
UPDATE_RATE_HZ = 10
SMOOTHING_WINDOW = 5

# ============================================================================
# ENHANCED LOGGER
# ============================================================================

class AdvancedLogger:
    """Logs target position, robot position, and position error"""

    def __init__(self):
        self.filename = f"robot_test_advanced_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        self.data_points = []

        with open(self.filename, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([
                'timestamp',
                'target_pixel_x', 'target_pixel_y',
                'target_robot_x', 'target_robot_y', 'target_robot_z',
                'actual_robot_x', 'actual_robot_y', 'actual_robot_z',
                'error_x', 'error_y', 'error_z',
                'command_sent',
                'skip_reason'
            ])

        print(f"📝 Advanced logging to: {self.filename}")

    def log_movement(self, target_pixel, target_robot, actual_robot,
                     command_sent, skip_reason=""):
        """Log comprehensive tracking data"""

        px, py = target_pixel if target_pixel else (0, 0)
        tx, ty, tz = target_robot
        ax, ay, az = actual_robot if actual_robot else (0, 0, 0)

        # Calculate position error
        error_x = tx - ax if actual_robot else 0
        error_y = ty - ay if actual_robot else 0
        error_z = tz - az if actual_robot else 0

        data = [
            datetime.now().isoformat(),
            px, py,
            tx, ty, tz,
            ax, ay, az,
            round(error_x, 2), round(error_y, 2), round(error_z, 2),
            command_sent,
            skip_reason
        ]

        self.data_points.append(data)

        if len(self.data_points) >= 10:
            with open(self.filename, 'a', newline='') as f:
                writer = csv.writer(f)
                writer.writerows(self.data_points)
            self.data_points = []

# ============================================================================
# ROBOT REMOTE WITH POSITION FEEDBACK
# ============================================================================

class RobotRemoteAdvanced:
    """Enhanced robot remote with position feedback"""

    def __init__(self, pi_ip: str, pi_port: int):
        self.pi_ip = pi_ip
        self.pi_port = pi_port
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.settimeout(0.1)  # Non-blocking with timeout for position queries

        # State tracking
        self.commands_sent = 0
        self.commands_skipped = 0
        self.last_pixel_pos = None
        self.last_robot_pos = None
        self.last_send_time = 0
        self.actual_robot_pos = None

        # Movement smoothing
        self.position_buffer = deque(maxlen=SMOOTHING_WINDOW)

        print(f"🌐 Connected to Pi: {pi_ip}:{pi_port}")
        print(f"🛡️  Motor protection enabled")

    def send_command(self, command: dict):
        """Send JSON command via UDP"""
        try:
            message = json.dumps(command).encode('utf-8')
            self.sock.sendto(message, (self.pi_ip, self.pi_port))
            self.commands_sent += 1
        except Exception as e:
            print(f"❌ Network error: {e}")

    def query_position(self):
        """Query actual robot position from Pi"""
        try:
            # Send GET_POSITION command
            self.send_command({"cmd": "GET_POSITION"})

            # Try to receive response (non-blocking)
            try:
                data, _ = self.sock.recvfrom(1024)
                response = json.loads(data.decode('utf-8'))
                if response.get("type") == "POSITION":
                    self.actual_robot_pos = (
                        response.get("x", 0),
                        response.get("y", 0),
                        response.get("z", 0)
                    )
                    return self.actual_robot_pos
            except socket.timeout:
                pass  # No response yet
            except Exception as e:
                pass  # Ignore parse errors

        except Exception as e:
            print(f"⚠️ Position query error: {e}")

        return self.actual_robot_pos

    def should_send_update(self, pixel_x: int, pixel_y: int) -> Tuple[bool, str]:
        """Check deadband and rate limiting"""
        current_time = time.time()

        # Rate limit
        time_since_last = current_time - self.last_send_time
        if time_since_last < (1.0 / UPDATE_RATE_HZ):
            return False, "rate_limit"

        # Deadband
        if self.last_pixel_pos is not None:
            dx = abs(pixel_x - self.last_pixel_pos[0])
            dy = abs(pixel_y - self.last_pixel_pos[1])

            if dx < DEADBAND_PIXELS and dy < DEADBAND_PIXELS:
                self.commands_skipped += 1
                return False, "deadband"

        return True, ""

    def update_position(self, pixel_x: int, pixel_y: int):
        """
        Convert pixels to robot coords with smoothing.

        Returns:
            (robot_coords, command_sent, skip_reason)
        """
        # Map screen coordinates to robot (millimeters)
        robot_y = np.interp(pixel_x, [0, FRAME_WIDTH], [ROBOT_Y_MAX, ROBOT_Y_MIN])
        robot_x = np.interp(pixel_y, [0, FRAME_HEIGHT], [ROBOT_X_MAX, ROBOT_X_MIN])
        robot_z = ROBOT_Z_HOVER

        # Add to smoothing buffer
        self.position_buffer.append((robot_x, robot_y, robot_z))

        # Smooth position
        if len(self.position_buffer) >= 2:
            avg_x = sum(p[0] for p in self.position_buffer) / len(self.position_buffer)
            avg_y = sum(p[1] for p in self.position_buffer) / len(self.position_buffer)
            avg_z = sum(p[2] for p in self.position_buffer) / len(self.position_buffer)
            robot_x, robot_y, robot_z = avg_x, avg_y, avg_z

        # Round
        robot_x = round(robot_x)
        robot_y = round(robot_y)
        robot_z = round(robot_z)

        # Check if we should send
        should_send, skip_reason = self.should_send_update(pixel_x, pixel_y)

        if should_send:
            self.move(robot_x, robot_y, robot_z)
            self.last_send_time = time.time()
            self.last_pixel_pos = (pixel_x, pixel_y)
            self.last_robot_pos = (robot_x, robot_y, robot_z)
            return (robot_x, robot_y, robot_z), True, ""
        else:
            return (robot_x, robot_y, robot_z), False, skip_reason

    def move(self, x: float, y: float, z: float):
        """Send MOVE command"""
        self.send_command({"cmd": "MOVE", "x": x, "y": y, "z": z})

    def grab(self):
        """Send GRAB command (gripper close)"""
        self.send_command({"cmd": "GRAB"})
        print(f"🤏 GRAB (gripper close)")

    def release(self):
        """Send RELEASE command (gripper open)"""
        self.send_command({"cmd": "RELEASE"})
        print(f"👋 RELEASE (gripper open)")

    def wake(self):
        """Send WAKE command"""
        self.send_command({"cmd": "WAKE"})
        print(f"🏠 WAKE")

    def get_stats(self):
        """Get statistics"""
        total = self.commands_sent + self.commands_skipped
        skip_rate = (self.commands_skipped / total * 100) if total > 0 else 0
        return {
            "sent": self.commands_sent,
            "skipped": self.commands_skipped,
            "skip_rate": skip_rate
        }

# ============================================================================
# DUAL-COLOR VISION TRACKER
# ============================================================================

class DualVisionTracker:
    """Tracks both blue target object AND red robot end-effector"""

    def __init__(self, camera_index: int = 0):
        self.cap = cv2.VideoCapture(camera_index)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_WIDTH)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_HEIGHT)

        self.blue_position: Optional[Tuple[int, int]] = None
        self.red_position: Optional[Tuple[int, int]] = None

        print(f"📹 Dual-camera tracking ready")
        print(f"   🔵 Blue = Target object")
        print(f"   🔴 Red = Robot end-effector (optional)")

    def get_frame(self):
        """Capture frame"""
        ret, frame = self.cap.read()
        return frame if ret else None

    def track_colored_object(self, frame: np.ndarray, hsv_lower, hsv_upper, color_name, draw_color):
        """Generic color tracking"""

        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, hsv_lower, hsv_upper)

        # Morphological operations
        kernel = np.ones((5, 5), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)

        # Find contours
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        if contours:
            largest_contour = max(contours, key=cv2.contourArea)
            area = cv2.contourArea(largest_contour)

            if area > 500:
                M = cv2.moments(largest_contour)
                if M["m00"] != 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])

                    # Draw visualization
                    cv2.drawContours(frame, [largest_contour], -1, draw_color, 2)
                    cv2.circle(frame, (cx, cy), 10, draw_color, -1)
                    cv2.circle(frame, (cx, cy), 15, (255, 255, 255), 2)

                    # Label
                    cv2.putText(frame, color_name, (cx + 20, cy - 20),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, draw_color, 2)

                    return (cx, cy)

        return None

    def track_all(self, frame: np.ndarray):
        """Track both blue target and red robot"""

        # Track blue target
        self.blue_position = self.track_colored_object(
            frame, BLUE_HSV_LOWER, BLUE_HSV_UPPER,
            "TARGET", (255, 0, 0)  # Blue in BGR
        )

        # Track red robot (optional)
        self.red_position = self.track_colored_object(
            frame, RED_HSV_LOWER, RED_HSV_UPPER,
            "ROBOT", (0, 0, 255)  # Red in BGR
        )

        return self.blue_position, self.red_position

    def release(self):
        """Release camera"""
        self.cap.release()

# ============================================================================
# ADVANCED TEST SYSTEM
# ============================================================================

class AdvancedTestSystem:
    """Production-grade test system with position feedback"""

    def __init__(self):
        self.remote = RobotRemoteAdvanced(PI_IP_ADDRESS, PI_PORT)
        self.vision = DualVisionTracker(CAMERA_INDEX)
        self.logger = AdvancedLogger()

        self.running = True
        self.tracking_active = False
        self.frame_count = 0
        self.start_time = time.time()
        self.position_query_count = 0

        print(f"\n{'='*70}")
        print(f"🔬 ADVANCED ROBOT TRACKING TEST")
        print(f"{'='*70}")
        print(f"📍 Point webcam at workspace")
        print(f"🔵 Blue object = Target")
        print(f"🔴 Red marker on gripper = Robot feedback (optional)")
        print(f"⌨️  Controls:")
        print(f"   SPACE - Toggle tracking")
        print(f"   G - Grab (close gripper)")
        print(f"   R - Release (open gripper)")
        print(f"   W - Wake/Home")
        print(f"   P - Query robot position")
        print(f"   Q - Quit")
        print(f"{'='*70}\n")

    async def test_loop(self):
        """Main test loop"""

        while self.running:
            frame = self.vision.get_frame()
            if frame is None:
                continue

            self.frame_count += 1

            # Draw grid
            self.draw_grid(frame)

            # Track both colors
            blue_pos, red_pos = self.vision.track_all(frame)

            # Update robot position tracking
            if blue_pos and self.tracking_active:
                result = self.remote.update_position(blue_pos[0], blue_pos[1])
                target_coords, command_sent, skip_reason = result

                # Query robot position occasionally (every 30 frames = ~3 seconds)
                if self.frame_count % 30 == 0:
                    actual_pos = self.remote.query_position()
                    self.position_query_count += 1
                else:
                    actual_pos = self.remote.actual_robot_pos

                # Log everything
                self.logger.log_movement(
                    blue_pos, target_coords, actual_pos,
                    command_sent, skip_reason
                )

                # Draw comprehensive info
                self.draw_tracking_info(frame, blue_pos, target_coords,
                                       actual_pos, red_pos, command_sent, skip_reason)

            # Draw status
            self.draw_status_overlay(frame)

            # Show frame
            cv2.imshow("Advanced Robot Tracking - Press Q to quit", frame)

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
            elif key == ord('p'):
                pos = self.remote.query_position()
                if pos:
                    print(f"📍 Robot at: X={pos[0]:.1f} Y={pos[1]:.1f} Z={pos[2]:.1f}")
            elif key == ord(' '):
                self.tracking_active = not self.tracking_active
                status = "ON" if self.tracking_active else "OFF"
                print(f"🎯 Tracking: {status}")

            await asyncio.sleep(0.001)

    def draw_grid(self, frame):
        """Draw reference grid"""
        center_x, center_y = FRAME_WIDTH // 2, FRAME_HEIGHT // 2
        cv2.line(frame, (center_x, 0), (center_x, FRAME_HEIGHT), (128, 128, 128), 1)
        cv2.line(frame, (0, center_y), (FRAME_WIDTH, center_y), (128, 128, 128), 1)

    def draw_tracking_info(self, frame, blue_pos, target_coords, actual_pos,
                          red_pos, command_sent, skip_reason):
        """Draw comprehensive tracking information"""

        # Background
        cv2.rectangle(frame, (5, 5), (500, 250), (0, 0, 0), -1)
        border_color = (0, 255, 0) if command_sent else (128, 128, 128)
        cv2.rectangle(frame, (5, 5), (500, 250), border_color, 2)

        y = 25

        # Target info
        if blue_pos:
            cv2.putText(frame, f"🔵 Target Pixel: ({blue_pos[0]}, {blue_pos[1]})",
                       (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
            y += 25

        # Target robot coords
        tx, ty, tz = target_coords
        cv2.putText(frame, f"🎯 Target Robot: X={tx} Y={ty} Z={tz}",
                   (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
        y += 25

        # Actual robot position
        if actual_pos:
            ax, ay, az = actual_pos
            cv2.putText(frame, f"🤖 Actual Robot: X={ax:.1f} Y={ay:.1f} Z={az:.1f}",
                       (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
            y += 25

            # Position error
            err_x = tx - ax
            err_y = ty - ay
            err_z = tz - az
            err_total = np.sqrt(err_x**2 + err_y**2 + err_z**2)

            error_color = (0, 255, 0) if err_total < 10 else (0, 165, 255)
            cv2.putText(frame, f"📏 Error: ΔX={err_x:.1f} ΔY={err_y:.1f} ΔZ={err_z:.1f}",
                       (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, error_color, 1)
            y += 25
            cv2.putText(frame, f"   Total: {err_total:.1f}mm",
                       (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, error_color, 1)
            y += 25

        # Red robot tracking
        if red_pos:
            cv2.putText(frame, f"🔴 Robot Pixel: ({red_pos[0]}, {red_pos[1]})",
                       (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 100, 255), 1)
            y += 25

        y += 10
        # Command status
        if command_sent:
            cv2.putText(frame, "✅ COMMAND SENT", (10, y),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
        else:
            cv2.putText(frame, f"⏸️  SKIPPED: {skip_reason}", (10, y),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (128, 128, 128), 2)

    def draw_status_overlay(self, frame):
        """Draw system status"""

        elapsed = time.time() - self.start_time
        fps = self.frame_count / elapsed if elapsed > 0 else 0
        stats = self.remote.get_stats()

        # Status box
        box_x = FRAME_WIDTH - 280
        cv2.rectangle(frame, (box_x, 5), (FRAME_WIDTH - 5, 180), (0, 0, 0), -1)
        cv2.rectangle(frame, (box_x, 5), (FRAME_WIDTH - 5, 180), (255, 255, 255), 2)

        y = 25
        status_color = (0, 255, 0) if self.tracking_active else (128, 128, 128)
        status_text = "TRACKING" if self.tracking_active else "PAUSED"
        cv2.putText(frame, f"Status: {status_text}", (box_x + 10, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, status_color, 1)

        y += 25
        cv2.putText(frame, f"FPS: {fps:.1f}", (box_x + 10, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

        y += 25
        cv2.putText(frame, f"Commands: {stats['sent']}", (box_x + 10, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

        y += 25
        cv2.putText(frame, f"Skipped: {stats['skipped']}", (box_x + 10, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 128, 0), 1)

        y += 25
        cv2.putText(frame, f"Skip rate: {stats['skip_rate']:.1f}%", (box_x + 10, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 1)

        y += 25
        cv2.putText(frame, f"Pos queries: {self.position_query_count}", (box_x + 10, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)

        y += 30
        cv2.putText(frame, "Press SPACE", (box_x + 10, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 0), 1)
        y += 18
        cv2.putText(frame, "to track", (box_x + 10, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 0), 1)

    def cleanup(self):
        """Cleanup and summary"""
        print(f"\n{'='*70}")
        print(f"📊 ADVANCED TEST SUMMARY")
        print(f"{'='*70}")

        elapsed = time.time() - self.start_time
        print(f"⏱️  Duration: {elapsed:.1f} seconds")
        print(f"📸 Frames: {self.frame_count}")
        print(f"📈 FPS: {self.frame_count / elapsed:.1f}")

        stats = self.remote.get_stats()
        print(f"\n🤖 Commands:")
        print(f"   Sent: {stats['sent']}")
        print(f"   Skipped: {stats['skipped']}")
        print(f"   Skip rate: {stats['skip_rate']:.1f}%")

        print(f"\n📍 Position tracking:")
        print(f"   Queries: {self.position_query_count}")

        print(f"\n📝 Log: {self.logger.filename}")
        print(f"{'='*70}\n")

        self.vision.release()
        cv2.destroyAllWindows()

# ============================================================================
# MAIN
# ============================================================================

async def main():
    system = AdvancedTestSystem()

    try:
        await system.test_loop()
    except KeyboardInterrupt:
        print(f"\n⚠️ Interrupted")
    finally:
        system.cleanup()

if __name__ == "__main__":
    asyncio.run(main())
