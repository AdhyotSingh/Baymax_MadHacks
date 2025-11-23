#!/usr/bin/env python3

import cv2
import numpy as np
import asyncio
from modules.intelligent_vision import IntelligentVision
from modules.robot_control import RobotController

VIAM_API_KEY = 'ggzafepwtsp0e2yg8dqnqjgw581jvyl1'
VIAM_KEY_ID = '0dfb01fc-a518-45c4-bd4e-555f970ec97e'
VIAM_ADDRESS = 'arm-off-main.zv5jm38wcu.viam.cloud'

FRAME_WIDTH = 640
FRAME_HEIGHT = 480

class CalibrationSystem:
    def __init__(self):
        self.vision = IntelligentVision(FRAME_WIDTH, FRAME_HEIGHT)
        self.robot = RobotController(VIAM_API_KEY, VIAM_KEY_ID, VIAM_ADDRESS)
        self.running = True

        self.calibration_points = []
        self.target_positions = [
            (160, 120, "Top-Left"),
            (480, 120, "Top-Right"),
            (320, 240, "Center"),
            (160, 360, "Bottom-Left"),
            (480, 360, "Bottom-Right")
        ]
        self.current_target = 0

    async def initialize(self):
        print("\n" + "="*70)
        print("CALIBRATION MODE - Accuracy Verification System")
        print("="*70)

        await self.robot.connect()
        self.vision.init_camera()

        print("\nINSTRUCTIONS:")
        print("1. Place a distinct object (cup, bottle, etc.) at each target position")
        print("2. Press SPACE when object is at the target")
        print("3. System will measure pixel-to-angle accuracy")
        print("4. Press 'q' to quit")
        print("="*70 + "\n")

    async def run(self):
        await self.initialize()

        cv2.namedWindow('Calibration', cv2.WINDOW_NORMAL)

        while self.running and self.current_target < len(self.target_positions):
            frame = self.vision.get_latest_frame()
            if frame is None:
                await asyncio.sleep(0.01)
                continue

            target_x, target_y, target_name = self.target_positions[self.current_target]

            detected = await asyncio.to_thread(
                self.vision.detect_objects, frame, confidence_threshold=0.5
            )

            cv2.circle(frame, (target_x, target_y), 30, (0, 0, 255), 3)
            cv2.drawMarker(frame, (target_x, target_y), (0, 0, 255), cv2.MARKER_CROSS, 40, 3)

            cv2.putText(frame, f"Target {self.current_target + 1}/{len(self.target_positions)}: {target_name}",
                       (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)

            cv2.putText(frame, f"Position object at RED target, press SPACE",
                       (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

            for obj in detected:
                x, y, w, h = obj.bbox
                cx, cy = obj.center

                color = (0, 255, 0)
                cv2.rectangle(frame, (x, y), (x+w, y+h), color, 2)
                cv2.circle(frame, (cx, cy), 5, color, -1)
                cv2.putText(frame, obj.class_name, (x, y-5),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

                distance = np.sqrt((cx - target_x)**2 + (cy - target_y)**2)
                cv2.putText(frame, f"Distance: {distance:.0f}px", (x, y+h+20),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)

            cv2.imshow('Calibration', frame)

            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                self.running = False
                break
            elif key == ord(' '):
                if detected:
                    closest = min(detected, key=lambda obj: np.sqrt(
                        (obj.center[0] - target_x)**2 + (obj.center[1] - target_y)**2
                    ))

                    pixel_error = np.sqrt(
                        (closest.center[0] - target_x)**2 +
                        (closest.center[1] - target_y)**2
                    )

                    angles = self.robot.pixel_to_angles(target_x, target_y, FRAME_WIDTH, FRAME_HEIGHT)
                    actual_angles = self.robot.pixel_to_angles(closest.center[0], closest.center[1], FRAME_WIDTH, FRAME_HEIGHT)

                    angle_error = np.sqrt(sum((a - b)**2 for a, b in zip(angles[:3], actual_angles[:3])))

                    self.calibration_points.append({
                        'target': (target_x, target_y),
                        'actual': closest.center,
                        'pixel_error': pixel_error,
                        'angle_error': angle_error,
                        'object': closest.class_name
                    })

                    print(f"✅ Target {self.current_target + 1}: {target_name}")
                    print(f"   Object: {closest.class_name}")
                    print(f"   Pixel Error: {pixel_error:.1f}px")
                    print(f"   Angle Error: {angle_error:.2f}°")

                    self.current_target += 1
                else:
                    print("⚠️ No object detected! Place object at target and try again.")

            await asyncio.sleep(0.01)

        self.print_results()

        self.vision.release()
        await self.robot.close()

    def print_results(self):
        if not self.calibration_points:
            print("\n❌ No calibration data collected")
            return

        print("\n" + "="*70)
        print("CALIBRATION RESULTS")
        print("="*70)

        avg_pixel_error = np.mean([p['pixel_error'] for p in self.calibration_points])
        avg_angle_error = np.mean([p['angle_error'] for p in self.calibration_points])
        max_pixel_error = max([p['pixel_error'] for p in self.calibration_points])
        max_angle_error = max([p['angle_error'] for p in self.calibration_points])

        print(f"\nAverage Pixel Error: {avg_pixel_error:.1f}px")
        print(f"Average Angle Error: {avg_angle_error:.2f}°")
        print(f"Max Pixel Error: {max_pixel_error:.1f}px")
        print(f"Max Angle Error: {max_angle_error:.2f}°")

        if avg_pixel_error < 20:
            print("\n✅ EXCELLENT - System is highly accurate!")
        elif avg_pixel_error < 40:
            print("\n✅ GOOD - System accuracy is acceptable")
        elif avg_pixel_error < 60:
            print("\n⚠️ FAIR - Consider recalibration")
        else:
            print("\n❌ POOR - Requires calibration adjustment")

        print("\nDetailed Results:")
        for i, point in enumerate(self.calibration_points):
            print(f"\nPoint {i+1}:")
            print(f"  Target: {point['target']}")
            print(f"  Actual: {point['actual']}")
            print(f"  Object: {point['object']}")
            print(f"  Pixel Error: {point['pixel_error']:.1f}px")
            print(f"  Angle Error: {point['angle_error']:.2f}°")

        print("="*70)

async def main():
    calibration = CalibrationSystem()
    await calibration.run()

if __name__ == '__main__':
    asyncio.run(main())
