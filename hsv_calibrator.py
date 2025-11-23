#!/usr/bin/env python3
"""
HSV Color Calibration Tool

Interactive tool to find perfect HSV ranges for green and blue objects.
Saves calibration to file for reuse.

Usage:
    python3 hsv_calibrator.py

Controls:
    - Use trackbars to adjust HSV ranges
    - Press 'g' to save GREEN calibration
    - Press 'b' to save BLUE calibration
    - Press 's' to save both and exit
    - Press 'q' to quit
"""

import cv2
import numpy as np
import json
import os

CALIBRATION_FILE = "hsv_calibration.json"

class HSVCalibrator:
    def __init__(self):
        self.cap = cv2.VideoCapture(0)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

        # Default ranges (will be tuned)
        self.green_lower = [35, 50, 50]
        self.green_upper = [85, 255, 255]
        self.blue_lower = [90, 80, 80]
        self.blue_upper = [140, 255, 255]

        # Current mode
        self.mode = "green"  # or "blue"

        # Load existing calibration if exists
        self.load_calibration()

    def load_calibration(self):
        """Load saved calibration if exists"""
        if os.path.exists(CALIBRATION_FILE):
            try:
                with open(CALIBRATION_FILE, 'r') as f:
                    data = json.load(f)
                    self.green_lower = data['green']['lower']
                    self.green_upper = data['green']['upper']
                    self.blue_lower = data['blue']['lower']
                    self.blue_upper = data['blue']['upper']
                    print(f"✅ Loaded calibration from {CALIBRATION_FILE}")
            except:
                print(f"⚠️  Could not load calibration file")
        else:
            print(f"ℹ️  No calibration file found, using defaults")

    def save_calibration(self):
        """Save current calibration to file"""
        data = {
            'green': {
                'lower': self.green_lower,
                'upper': self.green_upper
            },
            'blue': {
                'lower': self.blue_lower,
                'upper': self.blue_upper
            }
        }
        with open(CALIBRATION_FILE, 'w') as f:
            json.dump(data, f, indent=2)
        print(f"✅ Saved calibration to {CALIBRATION_FILE}")

    def nothing(self, x):
        """Callback for trackbars"""
        pass

    def setup_trackbars(self):
        """Create OpenCV trackbars for HSV tuning"""
        cv2.namedWindow('HSV Calibrator')
        cv2.namedWindow('Mask')
        cv2.namedWindow('Result')

        # Create trackbars for GREEN
        cv2.createTrackbar('G H Low', 'HSV Calibrator', self.green_lower[0], 180, self.nothing)
        cv2.createTrackbar('G S Low', 'HSV Calibrator', self.green_lower[1], 255, self.nothing)
        cv2.createTrackbar('G V Low', 'HSV Calibrator', self.green_lower[2], 255, self.nothing)
        cv2.createTrackbar('G H High', 'HSV Calibrator', self.green_upper[0], 180, self.nothing)
        cv2.createTrackbar('G S High', 'HSV Calibrator', self.green_upper[1], 255, self.nothing)
        cv2.createTrackbar('G V High', 'HSV Calibrator', self.green_upper[2], 255, self.nothing)

        # Create trackbars for BLUE
        cv2.createTrackbar('B H Low', 'HSV Calibrator', self.blue_lower[0], 180, self.nothing)
        cv2.createTrackbar('B S Low', 'HSV Calibrator', self.blue_lower[1], 255, self.nothing)
        cv2.createTrackbar('B V Low', 'HSV Calibrator', self.blue_lower[2], 255, self.nothing)
        cv2.createTrackbar('B H High', 'HSV Calibrator', self.blue_upper[0], 180, self.nothing)
        cv2.createTrackbar('B S High', 'HSV Calibrator', self.blue_upper[1], 255, self.nothing)
        cv2.createTrackbar('B V High', 'HSV Calibrator', self.blue_upper[2], 255, self.nothing)

        # Mode selector (0=green, 1=blue)
        cv2.createTrackbar('Mode (0=G,1=B)', 'HSV Calibrator', 0, 1, self.nothing)

    def run(self):
        """Main calibration loop"""
        print("\n" + "="*70)
        print("🎨 HSV COLOR CALIBRATION TOOL")
        print("="*70)
        print("\n📋 Instructions:")
        print("  1. Place GREEN object in view")
        print("  2. Adjust 'G' trackbars until only green is white in mask")
        print("  3. Press 'g' to save GREEN calibration")
        print("  4. Place BLUE object in view")
        print("  5. Set 'Mode' trackbar to 1 (or press 'b')")
        print("  6. Adjust 'B' trackbars until only blue is white in mask")
        print("  7. Press 'b' to save BLUE calibration")
        print("  8. Press 's' to save ALL and exit")
        print("  9. Press 'q' to quit without saving")
        print("\n💡 Tips:")
        print("  - Good lighting is crucial!")
        print("  - Mask should show ONLY your target object in white")
        print("  - Adjust H (Hue) first, then S (Saturation), then V (Value)")
        print("  - H range defines the color (0-180 in OpenCV)")
        print("  - S and V filter out dim/dark areas")
        print("="*70 + "\n")

        self.setup_trackbars()

        while True:
            ret, frame = self.cap.read()
            if not ret:
                continue

            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

            # Get current trackbar positions
            mode = cv2.getTrackbarPos('Mode (0=G,1=B)', 'HSV Calibrator')

            if mode == 0:  # GREEN mode
                h_low = cv2.getTrackbarPos('G H Low', 'HSV Calibrator')
                s_low = cv2.getTrackbarPos('G S Low', 'HSV Calibrator')
                v_low = cv2.getTrackbarPos('G V Low', 'HSV Calibrator')
                h_high = cv2.getTrackbarPos('G H High', 'HSV Calibrator')
                s_high = cv2.getTrackbarPos('G S High', 'HSV Calibrator')
                v_high = cv2.getTrackbarPos('G V High', 'HSV Calibrator')

                self.green_lower = [h_low, s_low, v_low]
                self.green_upper = [h_high, s_high, v_high]

                lower = np.array(self.green_lower)
                upper = np.array(self.green_upper)
                color_name = "GREEN"
                color_bgr = (0, 255, 0)

            else:  # BLUE mode
                h_low = cv2.getTrackbarPos('B H Low', 'HSV Calibrator')
                s_low = cv2.getTrackbarPos('B S Low', 'HSV Calibrator')
                v_low = cv2.getTrackbarPos('B V Low', 'HSV Calibrator')
                h_high = cv2.getTrackbarPos('B H High', 'HSV Calibrator')
                s_high = cv2.getTrackbarPos('B S High', 'HSV Calibrator')
                v_high = cv2.getTrackbarPos('B V High', 'HSV Calibrator')

                self.blue_lower = [h_low, s_low, v_low]
                self.blue_upper = [h_high, s_high, v_high]

                lower = np.array(self.blue_lower)
                upper = np.array(self.blue_upper)
                color_name = "BLUE"
                color_bgr = (255, 0, 0)

            # Create mask
            mask = cv2.inRange(hsv, lower, upper)

            # Morphological operations
            kernel = np.ones((5,5), np.uint8)
            mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)

            # Find contours and draw
            result = frame.copy()
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            if contours:
                # Get largest contour
                largest = max(contours, key=cv2.contourArea)
                area = cv2.contourArea(largest)

                if area > 500:
                    # Draw contour
                    cv2.drawContours(result, [largest], -1, color_bgr, 3)

                    # Calculate and draw centroid
                    M = cv2.moments(largest)
                    if M["m00"] != 0:
                        cx = int(M["m10"] / M["m00"])
                        cy = int(M["m01"] / M["m00"])
                        cv2.circle(result, (cx, cy), 10, color_bgr, -1)
                        cv2.putText(result, f"{color_name}: {area:.0f}px",
                                   (cx+15, cy-15), cv2.FONT_HERSHEY_SIMPLEX,
                                   0.6, color_bgr, 2)

            # Add info overlay
            cv2.rectangle(frame, (5, 5), (400, 120), (0, 0, 0), -1)
            cv2.rectangle(frame, (5, 5), (400, 120), color_bgr, 2)

            cv2.putText(frame, f"Mode: {color_name}", (15, 25),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255,255,255), 2)
            cv2.putText(frame, f"H: {lower[0]}-{upper[0]}", (15, 50),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255,255,255), 1)
            cv2.putText(frame, f"S: {lower[1]}-{upper[1]}", (15, 70),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255,255,255), 1)
            cv2.putText(frame, f"V: {lower[2]}-{upper[2]}", (15, 90),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255,255,255), 1)
            cv2.putText(frame, "G=save green  B=save blue  S=save all  Q=quit",
                       (15, 110), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255,255,0), 1)

            # Show windows
            cv2.imshow('HSV Calibrator', frame)
            cv2.imshow('Mask', mask)
            cv2.imshow('Result', result)

            # Keyboard control
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                print("❌ Quit without saving")
                break
            elif key == ord('g'):
                print(f"✅ Saved GREEN: {self.green_lower} to {self.green_upper}")
                self.save_calibration()
            elif key == ord('b'):
                # Switch to blue mode
                cv2.setTrackbarPos('Mode (0=G,1=B)', 'HSV Calibrator', 1)
                print(f"✅ Saved BLUE: {self.blue_lower} to {self.blue_upper}")
                self.save_calibration()
            elif key == ord('s'):
                print(f"✅ Saved GREEN: {self.green_lower} to {self.green_upper}")
                print(f"✅ Saved BLUE: {self.blue_lower} to {self.blue_upper}")
                self.save_calibration()
                print("\n🎉 Calibration complete! Exiting...")
                break

        self.cap.release()
        cv2.destroyAllWindows()

        # Print final values for copy-paste
        print("\n" + "="*70)
        print("📝 FINAL CALIBRATION VALUES")
        print("="*70)
        print(f"\nGREEN_HSV_LOWER = np.array({self.green_lower})")
        print(f"GREEN_HSV_UPPER = np.array({self.green_upper})")
        print(f"\nBLUE_HSV_LOWER = np.array({self.blue_lower})")
        print(f"BLUE_HSV_UPPER = np.array({self.blue_upper})")
        print("\n💾 Saved to: hsv_calibration.json")
        print("="*70 + "\n")

if __name__ == "__main__":
    calibrator = HSVCalibrator()
    calibrator.run()
