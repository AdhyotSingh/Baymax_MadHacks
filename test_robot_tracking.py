#!/usr/bin/env python3
"""
Robot Tracking Test & Diagnostics Tool
Point your webcam at the robot and analyze its behavior!

Features:
- Real-time coordinate logging
- Movement pattern analysis
- Visual feedback with enhanced overlay
- CSV data export for analysis
- Performance metrics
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

# ============================================================================
# CONFIGURATION
# ============================================================================

PI_IP_ADDRESS = "10.141.54.76"  # Your Pi's IP
PI_PORT = 5005

# Camera Settings
CAMERA_INDEX = 0
FRAME_WIDTH = 640
FRAME_HEIGHT = 480

# Coordinate Mapping
ROBOT_X_MIN, ROBOT_X_MAX = 120, 280
ROBOT_Y_MIN, ROBOT_Y_MAX = -150, 150
ROBOT_Z_HOVER = 100

# Blue Detection
BLUE_HSV_LOWER = np.array([90, 80, 80])
BLUE_HSV_UPPER = np.array([140, 255, 255])

# ============================================================================
# DATA LOGGER
# ============================================================================

class MovementLogger:
    """Logs all robot movements to CSV for analysis"""

    def __init__(self):
        self.filename = f"robot_test_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        self.data_points = []

        # Create CSV file with headers
        with open(self.filename, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([
                'timestamp',
                'pixel_x', 'pixel_y',
                'robot_x', 'robot_y', 'robot_z',
                'distance_from_center',
                'tracking_active'
            ])

        print(f"📝 Logging to: {self.filename}")

    def log_movement(self, pixel_x: int, pixel_y: int,
                     robot_x: int, robot_y: int, robot_z: int):
        """Log a single movement data point"""

        # Calculate distance from screen center
        center_x, center_y = FRAME_WIDTH // 2, FRAME_HEIGHT // 2
        distance = np.sqrt((pixel_x - center_x)**2 + (pixel_y - center_y)**2)

        data = [
            datetime.now().isoformat(),
            pixel_x, pixel_y,
            robot_x, robot_y, robot_z,
            round(distance, 2),
            True
        ]

        self.data_points.append(data)

        # Write to CSV every 30 points (1 second at 30 Hz)
        if len(self.data_points) >= 30:
            with open(self.filename, 'a', newline='') as f:
                writer = csv.writer(f)
                writer.writerows(self.data_points)
            self.data_points = []

    def get_stats(self):
        """Return summary statistics"""
        return {
            'log_file': self.filename,
            'total_points': len(self.data_points)
        }

# ============================================================================
# ROBOT REMOTE
# ============================================================================

class RobotRemote:
    """Sends UDP commands to Pi"""

    def __init__(self, pi_ip: str, pi_port: int):
        self.pi_ip = pi_ip
        self.pi_port = pi_port
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

        self.commands_sent = 0
        self.last_position = None

        print(f"🌐 Connected to Pi: {pi_ip}:{pi_port}")

    def send_command(self, command: dict):
        """Send JSON command via UDP"""
        try:
            message = json.dumps(command).encode('utf-8')
            self.sock.sendto(message, (self.pi_ip, self.pi_port))
            self.commands_sent += 1
        except Exception as e:
            print(f"❌ Network error: {e}")

    def update_position(self, pixel_x: int, pixel_y: int):
        """Convert pixels to robot coords and send"""

        # Map screen coordinates to robot
        robot_y = np.interp(pixel_x, [0, FRAME_WIDTH], [ROBOT_Y_MAX, ROBOT_Y_MIN])
        robot_x = np.interp(pixel_y, [0, FRAME_HEIGHT], [ROBOT_X_MAX, ROBOT_X_MIN])
        robot_z = ROBOT_Z_HOVER

        # Round for cleaner values
        robot_x = round(robot_x)
        robot_y = round(robot_y)
        robot_z = round(robot_z)

        # Send command
        self.move(robot_x, robot_y, robot_z)

        self.last_position = (robot_x, robot_y, robot_z)
        return (robot_x, robot_y, robot_z)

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

# ============================================================================
# VISION TRACKER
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

                    # Draw enhanced visualization
                    # 1. Draw contour
                    cv2.drawContours(frame, [largest_contour], -1, (0, 255, 0), 3)

                    # 2. Draw centroid circle
                    cv2.circle(frame, (cx, cy), 15, (0, 255, 0), -1)
                    cv2.circle(frame, (cx, cy), 20, (255, 255, 255), 2)

                    # 3. Draw crosshair
                    cv2.line(frame, (cx-30, cy), (cx+30, cy), (0, 255, 0), 3)
                    cv2.line(frame, (cx, cy-30), (cx, cy+30), (0, 255, 0), 3)

                    # 4. Draw line from center to object
                    center_x, center_y = FRAME_WIDTH // 2, FRAME_HEIGHT // 2
                    cv2.line(frame, (center_x, center_y), (cx, cy), (255, 0, 0), 2)

                    # 5. Show area
                    cv2.putText(frame, f"Area: {int(area)}",
                               (cx + 30, cy - 30),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

                    self.blue_position = (cx, cy)
                    return (cx, cy)

        self.blue_position = None
        return None

    def release(self):
        """Release camera"""
        self.cap.release()

# ============================================================================
# TEST SYSTEM
# ============================================================================

class RobotTestSystem:
    """Main testing system with diagnostics"""

    def __init__(self):
        self.remote = RobotRemote(PI_IP_ADDRESS, PI_PORT)
        self.vision = VisionTracker(CAMERA_INDEX)
        self.logger = MovementLogger()

        # Stats
        self.running = True
        self.tracking_active = False
        self.frame_count = 0
        self.start_time = time.time()

        print(f"\n{'='*60}")
        print(f"🧪 ROBOT TRACKING TEST SYSTEM")
        print(f"{'='*60}")
        print(f"📍 Point webcam at robot with blue can")
        print(f"⌨️  Controls:")
        print(f"   Q - Quit")
        print(f"   W - Wake/Home")
        print(f"   G - Grab")
        print(f"   R - Release")
        print(f"   SPACE - Toggle tracking on/off")
        print(f"{'='*60}\n")

    async def test_loop(self):
        """Main test loop"""

        while self.running:
            current_time = time.time()

            # Get frame
            frame = self.vision.get_frame()
            if frame is None:
                continue

            self.frame_count += 1

            # Draw grid overlay for reference
            self.draw_grid(frame)

            # Track blue object
            blue_pos = self.vision.track_blue_object(frame)

            if blue_pos and self.tracking_active:
                # Convert to robot coords
                robot_coords = self.remote.update_position(blue_pos[0], blue_pos[1])

                # Log movement
                self.logger.log_movement(
                    blue_pos[0], blue_pos[1],
                    robot_coords[0], robot_coords[1], robot_coords[2]
                )

                # Display info on frame
                self.draw_tracking_info(frame, blue_pos, robot_coords)

            # Draw status overlay
            self.draw_status_overlay(frame)

            # Show frame
            cv2.imshow("Robot Tracking Test - Press Q to quit", frame)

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

        # Draw center lines
        center_x, center_y = FRAME_WIDTH // 2, FRAME_HEIGHT // 2
        cv2.line(frame, (center_x, 0), (center_x, FRAME_HEIGHT), (128, 128, 128), 1)
        cv2.line(frame, (0, center_y), (FRAME_WIDTH, center_y), (128, 128, 128), 1)

        # Draw quadrant lines
        quarter_x = FRAME_WIDTH // 4
        quarter_y = FRAME_HEIGHT // 4
        for i in range(1, 4):
            cv2.line(frame, (quarter_x * i, 0), (quarter_x * i, FRAME_HEIGHT),
                    (64, 64, 64), 1, cv2.LINE_AA)
            cv2.line(frame, (0, quarter_y * i), (FRAME_WIDTH, quarter_y * i),
                    (64, 64, 64), 1, cv2.LINE_AA)

        # Draw corner markers
        marker_size = 20
        corners = [(0, 0), (FRAME_WIDTH-1, 0), (0, FRAME_HEIGHT-1), (FRAME_WIDTH-1, FRAME_HEIGHT-1)]
        for x, y in corners:
            cv2.circle(frame, (x, y), marker_size, (255, 0, 0), 2)

    def draw_tracking_info(self, frame, pixel_pos, robot_pos):
        """Draw tracking information overlay"""

        px, py = pixel_pos
        rx, ry, rz = robot_pos

        # Background box for text
        cv2.rectangle(frame, (5, 5), (400, 120), (0, 0, 0), -1)
        cv2.rectangle(frame, (5, 5), (400, 120), (0, 255, 0), 2)

        # Text overlays
        y_offset = 30
        cv2.putText(frame, f"Screen: ({px}, {py})", (10, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

        y_offset += 30
        cv2.putText(frame, f"Robot: X={rx} Y={ry} Z={rz}", (10, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

        y_offset += 30
        center_x, center_y = FRAME_WIDTH // 2, FRAME_HEIGHT // 2
        offset_x = px - center_x
        offset_y = py - center_y
        cv2.putText(frame, f"Offset: ({offset_x}, {offset_y})", (10, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)

    def draw_status_overlay(self, frame):
        """Draw system status overlay"""

        # Calculate FPS
        elapsed = time.time() - self.start_time
        fps = self.frame_count / elapsed if elapsed > 0 else 0

        # Status box (top right)
        box_x = FRAME_WIDTH - 250
        cv2.rectangle(frame, (box_x, 5), (FRAME_WIDTH - 5, 150), (0, 0, 0), -1)
        cv2.rectangle(frame, (box_x, 5), (FRAME_WIDTH - 5, 150), (255, 255, 255), 2)

        # Status text
        y_offset = 30
        status_color = (0, 255, 0) if self.tracking_active else (128, 128, 128)
        status_text = "TRACKING" if self.tracking_active else "PAUSED"
        cv2.putText(frame, f"Status: {status_text}", (box_x + 10, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, status_color, 2)

        y_offset += 30
        cv2.putText(frame, f"FPS: {fps:.1f}", (box_x + 10, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

        y_offset += 30
        cv2.putText(frame, f"Commands: {self.remote.commands_sent}", (box_x + 10, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

        y_offset += 30
        cv2.putText(frame, f"Press SPACE", (box_x + 10, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 1)
        y_offset += 20
        cv2.putText(frame, f"to start/stop", (box_x + 10, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 1)

    def cleanup(self):
        """Cleanup and show summary"""
        print(f"\n{'='*60}")
        print(f"📊 TEST SUMMARY")
        print(f"{'='*60}")

        elapsed = time.time() - self.start_time
        print(f"⏱️  Duration: {elapsed:.1f} seconds")
        print(f"📸 Frames captured: {self.frame_count}")
        print(f"📈 Average FPS: {self.frame_count / elapsed:.1f}")
        print(f"📡 Commands sent: {self.remote.commands_sent}")
        print(f"📝 Log file: {self.logger.filename}")
        print(f"{'='*60}\n")

        self.vision.release()
        cv2.destroyAllWindows()

# ============================================================================
# MAIN
# ============================================================================

async def main():
    system = RobotTestSystem()

    try:
        await system.test_loop()
    except KeyboardInterrupt:
        print(f"\n⚠️ Interrupted by user")
    finally:
        system.cleanup()

if __name__ == "__main__":
    asyncio.run(main())
