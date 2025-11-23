#!/usr/bin/env python3
"""
Test 6: Baymax Vision Pipeline
Tests MediaPipe face detection, color tracking, and AR overlay
"""

import sys
import cv2
import numpy as np
import mediapipe as mp

# Configuration
WEBCAM_INDEX = 0
TARGET_COLOR_LOWER = np.array([100, 150, 50])   # Blue lower
TARGET_COLOR_UPPER = np.array([130, 255, 255])  # Blue upper


def test_baymax_vision():
    print("🎨 Test 6: Baymax Vision Pipeline")
    print("=" * 60)

    # Initialize MediaPipe
    print("\n1. Initializing MediaPipe Face Detection...")
    mp_face = mp.solutions.face_detection
    face_detection = mp_face.FaceDetection(min_detection_confidence=0.6)
    print("   ✅ MediaPipe ready")

    # Initialize webcam
    print("\n2. Opening webcam...")
    camera = cv2.VideoCapture(WEBCAM_INDEX)

    if not camera.isOpened():
        print("   ❌ Cannot open webcam")
        return False

    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    print("   ✅ Webcam ready")

    print("\n3. Starting vision pipeline...")
    print("\n📋 INSTRUCTIONS:")
    print("   - Show your FACE to be detected as FRIEND (green box)")
    print("   - Show a BLUE object to be detected as TARGET (red box)")
    print("   - Press 'q' to quit")
    print()

    cv2.namedWindow('Baymax Vision Test', cv2.WINDOW_NORMAL)

    friend_detected_count = 0
    target_detected_count = 0

    try:
        while True:
            ret, frame = camera.read()
            if not ret:
                print("   ❌ Failed to capture frame")
                break

            display_frame = frame.copy()

            # Test 1: Face Detection (FRIEND)
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = face_detection.process(rgb_frame)

            if results.detections:
                friend_detected_count += 1
                detection = results.detections[0]
                bbox = detection.location_data.relative_bounding_box
                h, w, _ = frame.shape

                x = int(bbox.xmin * w)
                y = int(bbox.ymin * h)
                width = int(bbox.width * w)
                height = int(bbox.height * h)

                # Draw green box for FRIEND
                cv2.rectangle(display_frame, (x, y), (x + width, y + height),
                             (0, 255, 0), 3)
                conf = detection.score[0]
                cv2.putText(display_frame, f"FRIEND ({conf:.2f})",
                           (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX,
                           0.7, (0, 255, 0), 2)

            # Test 2: Color Tracking (TARGET)
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            mask = cv2.inRange(hsv, TARGET_COLOR_LOWER, TARGET_COLOR_UPPER)

            # Clean up mask
            kernel = np.ones((5, 5), np.uint8)
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
            mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)

            # Find contours
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL,
                                          cv2.CHAIN_APPROX_SIMPLE)

            if contours:
                largest = max(contours, key=cv2.contourArea)
                area = cv2.contourArea(largest)

                if area > 500:
                    target_detected_count += 1
                    x, y, w, h = cv2.boundingRect(largest)

                    # Draw red box for TARGET
                    cv2.rectangle(display_frame, (x, y), (x + w, y + h),
                                 (0, 0, 255), 3)
                    conf = min(area / 10000, 1.0)
                    cv2.putText(display_frame, f"TARGET ({conf:.2f})",
                               (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX,
                               0.7, (0, 0, 255), 2)

            # Add stats overlay
            cv2.putText(display_frame, "Baymax Vision Test - Press 'q' to quit",
                       (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            cv2.putText(display_frame, f"FRIEND detections: {friend_detected_count}",
                       (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
            cv2.putText(display_frame, f"TARGET detections: {target_detected_count}",
                       (10, 85), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1)

            # Show mask in corner (for debugging)
            mask_small = cv2.resize(mask, (160, 120))
            mask_rgb = cv2.cvtColor(mask_small, cv2.COLOR_GRAY2BGR)
            display_frame[10:130, 480:640] = mask_rgb

            cv2.imshow('Baymax Vision Test', display_frame)

            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

    except KeyboardInterrupt:
        print("\n⚠️  Interrupted by user")

    finally:
        camera.release()
        cv2.destroyAllWindows()

    print("\n" + "=" * 60)
    print("📊 TEST RESULTS:")
    print(f"   FRIEND (face) detected: {friend_detected_count} frames")
    print(f"   TARGET (blue) detected: {target_detected_count} frames")

    if friend_detected_count > 0 and target_detected_count > 0:
        print("\n✅ Baymax Vision test PASSED!")
        print("   Both FRIEND and TARGET detection working!")
        return True
    elif friend_detected_count > 0:
        print("\n⚠️  Partial success - only FRIEND detected")
        print("   Try showing a BLUE object for TARGET detection")
        return True  # Still pass
    elif target_detected_count > 0:
        print("\n⚠️  Partial success - only TARGET detected")
        print("   Show your face for FRIEND detection")
        return True  # Still pass
    else:
        print("\n❌ No detections")
        print("   Check webcam and try again")
        return False


if __name__ == '__main__':
    success = test_baymax_vision()
    sys.exit(0 if success else 1)
