#!/usr/bin/env python3
"""
Test 1: Webcam Feed
Tests if OpenCV can capture and display webcam feed
"""

import cv2
import sys

def test_webcam():
    print("📹 Test 1: Webcam Feed")
    print("=" * 60)
    print("\nTesting webcam access...")

    # Try to open webcam
    camera = cv2.VideoCapture(0)

    if not camera.isOpened():
        print("❌ FAILED: Cannot open webcam")
        print("\nTroubleshooting:")
        print("1. Make sure no other app is using the camera")
        print("2. Try changing camera index (0, 1, 2)")
        print("3. Check camera permissions in System Preferences > Security")
        return False

    print("✅ Webcam opened successfully!")
    print("\nCamera properties:")
    width = camera.get(cv2.CAP_PROP_FRAME_WIDTH)
    height = camera.get(cv2.CAP_PROP_FRAME_HEIGHT)
    fps = camera.get(cv2.CAP_PROP_FPS)
    print(f"   Resolution: {int(width)}x{int(height)}")
    print(f"   FPS: {fps}")

    print("\n🎥 Opening live feed window...")
    print("   Press 'q' to quit")
    print("   Press 's' to take a snapshot")

    snapshot_count = 0

    try:
        while True:
            ret, frame = camera.read()

            if not ret:
                print("\n❌ Failed to capture frame!")
                break

            # Add text overlay
            cv2.putText(frame, "Webcam Test - Press 'q' to quit, 's' for snapshot",
                       (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

            # Display frame
            cv2.imshow('Webcam Test', frame)

            # Handle keyboard input
            key = cv2.waitKey(1) & 0xFF

            if key == ord('q'):
                print("\n✅ Test completed successfully!")
                break
            elif key == ord('s'):
                snapshot_count += 1
                filename = f'snapshot_{snapshot_count}.jpg'
                cv2.imwrite(filename, frame)
                print(f"📸 Saved: {filename}")

    except KeyboardInterrupt:
        print("\n⚠️  Interrupted by user")

    finally:
        camera.release()
        cv2.destroyAllWindows()
        print("\n" + "=" * 60)
        print("✅ Webcam test passed!")
        print("=" * 60)
        return True

if __name__ == '__main__':
    success = test_webcam()
    sys.exit(0 if success else 1)
