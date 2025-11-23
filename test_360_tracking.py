#!/usr/bin/env python3

import asyncio
import cv2
import numpy as np
import socket
import json
import time
from typing import Optional, Tuple
import sys

sys.path.append('/Users/revanshphull/spoovis')
from modules.intelligent_vision import IntelligentVision

PI_IP_ADDRESS = "10.141.54.76"
PI_PORT = 5005

FRAME_WIDTH = 1920
FRAME_HEIGHT = 1080

ROBOT_X_MIN, ROBOT_X_MAX = 120, 280
ROBOT_Y_MIN, ROBOT_Y_MAX = -150, 150
ROBOT_Z_TRACK = 150

BASE_ROTATION_MIN = -180
BASE_ROTATION_MAX = 180

class Robot360Tracker:

    def __init__(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.settimeout(0.1)

        self.vision = IntelligentVision(
            frame_width=FRAME_WIDTH,
            frame_height=FRAME_HEIGHT,
            use_mediapipe=True,
            flip_camera=True
        )
        self.vision.init_camera(0)

        self.current_base_angle = 0.0
        self.target_base_angle = 0.0

        self.blue_object_grabbed = False
        self.tracking_active = False

        self.person_lost_frames = 0
        self.max_lost_frames = 30

        print(f"360° Tracking System Initialized")
        print(f"Resolution: {FRAME_WIDTH}x{FRAME_HEIGHT}")
        print(f"MediaPipe + YOLO enabled")

    def send_command(self, command: dict):
        try:
            message = json.dumps(command).encode('utf-8')
            self.sock.sendto(message, (PI_IP_ADDRESS, PI_PORT))
        except Exception as e:
            print(f"Command error: {e}")

    def grab_blue_object(self, pixel_x: int, pixel_y: int):
        robot_y = int(np.interp(pixel_x, [0, FRAME_WIDTH], [ROBOT_Y_MAX, ROBOT_Y_MIN]))
        robot_x = int(np.interp(pixel_y, [0, FRAME_HEIGHT], [ROBOT_X_MAX, ROBOT_X_MIN]))

        print(f"Moving to blue object at ({robot_x}, {robot_y})...")
        self.send_command({"cmd": "MOVE", "x": robot_x, "y": robot_y, "z": 100})
        time.sleep(2.0)

        self.send_command({"cmd": "MOVE", "x": robot_x, "y": robot_y, "z": 20})
        time.sleep(1.5)

        print(f"Grabbing blue object...")
        self.send_command({"cmd": "GRAB"})
        time.sleep(1.5)

        self.send_command({"cmd": "MOVE", "x": robot_x, "y": robot_y, "z": ROBOT_Z_TRACK})
        time.sleep(1.0)

        self.blue_object_grabbed = True
        print(f"Blue object grabbed and ready for tracking!")

    def track_person_360(self, person_center: Tuple[int, int]):
        px, py = person_center

        frame_center_x = FRAME_WIDTH // 2
        offset_from_center = px - frame_center_x

        angle_per_pixel = 360.0 / FRAME_WIDTH
        target_angle_offset = offset_from_center * angle_per_pixel

        self.target_base_angle = self.current_base_angle + target_angle_offset

        if self.target_base_angle > 180:
            self.target_base_angle -= 360
        elif self.target_base_angle < -180:
            self.target_base_angle += 360

        robot_y = int(np.interp(px, [0, FRAME_WIDTH], [ROBOT_Y_MAX, ROBOT_Y_MIN]))
        robot_x = int(np.interp(py, [0, FRAME_HEIGHT], [ROBOT_X_MAX, ROBOT_X_MIN]))

        self.send_command({
            "cmd": "MOVE",
            "x": robot_x,
            "y": robot_y,
            "z": ROBOT_Z_TRACK,
            "base_angle": self.target_base_angle
        })

        self.current_base_angle = self.target_base_angle

        print(f"Tracking person at pixel ({px}, {py}) -> base angle: {self.target_base_angle:.1f}°")

    def find_blue_object(self, frame: np.ndarray) -> Optional[Tuple[int, int]]:
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

        blue_lower = np.array([90, 80, 80])
        blue_upper = np.array([140, 255, 255])

        mask = cv2.inRange(hsv, blue_lower, blue_upper)

        kernel = np.ones((5, 5), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        if contours:
            largest = max(contours, key=cv2.contourArea)
            area = cv2.contourArea(largest)

            if area > 500:
                M = cv2.moments(largest)
                if M["m00"] != 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])

                    cv2.drawContours(frame, [largest], -1, (255, 0, 0), 3)
                    cv2.circle(frame, (cx, cy), 12, (255, 0, 0), -1)
                    cv2.putText(frame, "BLUE OBJECT", (cx + 20, cy - 20),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 0, 0), 2)

                    return (cx, cy)

        return None

    async def main_loop(self):
        running = True
        frame_count = 0

        print("\n" + "="*80)
        print("360° TRACKING WITH OBJECT GRAB")
        print("="*80)
        print("1. Show blue object to camera")
        print("2. Press 'g' to grab blue object")
        print("3. Stand in front of camera")
        print("4. Press 's' to start 360° tracking")
        print("5. Move around - robot will track you with 360° rotation!")
        print("\nControls:")
        print("  g - Grab blue object")
        print("  s - Start tracking")
        print("  r - Reset")
        print("  q - Quit")
        print("="*80 + "\n")

        while running:
            frame = self.vision.get_latest_frame()
            if frame is None:
                await asyncio.sleep(0.01)
                continue

            frame_count += 1

            display_frame = frame.copy()

            blue_pos = self.find_blue_object(display_frame)

            person_center = self.vision.detect_person_with_mediapipe(display_frame)

            if self.tracking_active and self.blue_object_grabbed:
                if person_center:
                    self.person_lost_frames = 0
                    self.track_person_360(person_center)

                    cv2.circle(display_frame, person_center, 20, (0, 255, 0), -1)
                    cv2.putText(display_frame, "TRACKING", (person_center[0] - 50, person_center[1] - 30),
                               cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 0), 3)
                else:
                    self.person_lost_frames += 1
                    if self.person_lost_frames > self.max_lost_frames:
                        print(f"Person lost for {self.max_lost_frames} frames, searching...")

            h, w = display_frame.shape[:2]
            cv2.line(display_frame, (w//2, 0), (w//2, h), (0, 255, 255), 2)

            status_y = 40
            cv2.putText(display_frame, f"Resolution: {FRAME_WIDTH}x{FRAME_HEIGHT}", (20, status_y),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            status_y += 40

            blue_status = "GRABBED" if self.blue_object_grabbed else ("DETECTED" if blue_pos else "NOT FOUND")
            blue_color = (0, 255, 0) if self.blue_object_grabbed else ((255, 128, 0) if blue_pos else (0, 0, 255))
            cv2.putText(display_frame, f"Blue Object: {blue_status}", (20, status_y),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, blue_color, 2)
            status_y += 40

            person_status = "DETECTED" if person_center else "NOT FOUND"
            person_color = (0, 255, 0) if person_center else (0, 0, 255)
            cv2.putText(display_frame, f"Person: {person_status}", (20, status_y),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, person_color, 2)
            status_y += 40

            track_status = "ACTIVE" if self.tracking_active else "INACTIVE"
            track_color = (0, 255, 0) if self.tracking_active else (128, 128, 128)
            cv2.putText(display_frame, f"Tracking: {track_status}", (20, status_y),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, track_color, 2)
            status_y += 40

            cv2.putText(display_frame, f"Base Angle: {self.current_base_angle:.1f}°", (20, status_y),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)

            cv2.imshow("360° Person Tracking - Press Q to quit", display_frame)

            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                running = False
            elif key == ord('g'):
                if blue_pos and not self.blue_object_grabbed:
                    print("Grabbing blue object...")
                    self.grab_blue_object(blue_pos[0], blue_pos[1])
                elif self.blue_object_grabbed:
                    print("Blue object already grabbed!")
                else:
                    print("No blue object detected!")
            elif key == ord('s'):
                if self.blue_object_grabbed:
                    self.tracking_active = not self.tracking_active
                    status = "ENABLED" if self.tracking_active else "DISABLED"
                    print(f"360° Tracking: {status}")
                else:
                    print("Grab blue object first (press 'g')!")
            elif key == ord('r'):
                print("Resetting...")
                self.tracking_active = False
                self.blue_object_grabbed = False
                self.current_base_angle = 0.0
                self.send_command({"cmd": "WAKE"})

            await asyncio.sleep(0.001)

        self.vision.release()
        cv2.destroyAllWindows()

async def main():
    tracker = Robot360Tracker()
    try:
        await tracker.main_loop()
    except KeyboardInterrupt:
        print("\nInterrupted by user")
    finally:
        tracker.vision.release()
        cv2.destroyAllWindows()

if __name__ == "__main__":
    print("Starting 360° Tracking System...")
    time.sleep(2)
    asyncio.run(main())
