#!/usr/bin/env python3
"""
Test 7: Performance Benchmark
Tests FPS and latency of the vision loop
"""

import sys
import time
import cv2
import numpy as np
import mediapipe as mp

# Configuration
WEBCAM_INDEX = 0
TEST_DURATION = 10  # seconds
TARGET_FPS = 30


def test_performance():
    print("⚡ Test 7: Performance Benchmark")
    print("=" * 60)

    # Initialize MediaPipe
    print("\n1. Initializing MediaPipe...")
    mp_face = mp.solutions.face_detection
    face_detection = mp_face.FaceDetection(min_detection_confidence=0.5)
    print("   ✅ MediaPipe ready")

    # Initialize webcam
    print("\n2. Opening webcam...")
    camera = cv2.VideoCapture(WEBCAM_INDEX)
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    if not camera.isOpened():
        print("   ❌ Cannot open webcam")
        return False

    print("   ✅ Webcam ready")

    print(f"\n3. Running performance test ({TEST_DURATION} seconds)...")
    print("   Testing vision loop speed...")
    print()

    cv2.namedWindow('Performance Test', cv2.WINDOW_NORMAL)

    # Metrics
    frame_times = []
    face_detect_times = []
    color_track_times = []
    total_frames = 0

    start_time = time.time()
    fps_start = time.time()
    frame_count = 0
    current_fps = 0

    # Color tracking setup
    target_lower = np.array([100, 150, 50])
    target_upper = np.array([130, 255, 255])

    try:
        while time.time() - start_time < TEST_DURATION:
            loop_start = time.time()

            # Capture frame
            ret, frame = camera.read()
            if not ret:
                break

            # Test face detection speed
            face_start = time.time()
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = face_detection.process(rgb_frame)
            face_time = (time.time() - face_start) * 1000
            face_detect_times.append(face_time)

            # Test color tracking speed
            color_start = time.time()
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
            mask = cv2.inRange(hsv, target_lower, target_upper)
            kernel = np.ones((5, 5), np.uint8)
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL,
                                          cv2.CHAIN_APPROX_SIMPLE)
            color_time = (time.time() - color_start) * 1000
            color_track_times.append(color_time)

            # Draw performance overlay
            cv2.putText(frame, f"FPS: {current_fps}",
                       (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
            cv2.putText(frame, f"Loop: {frame_times[-1]:.1f}ms" if frame_times else "Loop: --",
                       (10, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)
            cv2.putText(frame, f"Face: {face_time:.1f}ms",
                       (10, 100), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)
            cv2.putText(frame, f"Color: {color_time:.1f}ms",
                       (10, 130), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)

            elapsed = time.time() - start_time
            remaining = TEST_DURATION - elapsed
            cv2.putText(frame, f"Test: {remaining:.0f}s remaining",
                       (10, 170), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 200, 255), 2)

            cv2.imshow('Performance Test', frame)

            # Calculate loop time
            loop_time = (time.time() - loop_start) * 1000
            frame_times.append(loop_time)
            total_frames += 1

            # FPS calculation
            frame_count += 1
            if time.time() - fps_start > 1.0:
                current_fps = frame_count
                frame_count = 0
                fps_start = time.time()

            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

    except KeyboardInterrupt:
        print("\n⚠️  Test interrupted")

    finally:
        camera.release()
        cv2.destroyAllWindows()

    # Calculate statistics
    if not frame_times:
        print("\n❌ No frames captured")
        return False

    avg_fps = total_frames / TEST_DURATION
    avg_loop_time = np.mean(frame_times)
    max_loop_time = np.max(frame_times)
    min_loop_time = np.min(frame_times)
    avg_face_time = np.mean(face_detect_times)
    avg_color_time = np.mean(color_track_times)

    # Print results
    print("\n" + "=" * 60)
    print("📊 PERFORMANCE RESULTS")
    print("=" * 60)

    print(f"\n📹 Video Performance:")
    print(f"   Total frames captured: {total_frames}")
    print(f"   Test duration: {TEST_DURATION} seconds")
    print(f"   Average FPS: {avg_fps:.1f}")
    print(f"   Target FPS: {TARGET_FPS}")

    print(f"\n⏱️  Loop Timing:")
    print(f"   Average loop time: {avg_loop_time:.2f}ms")
    print(f"   Min loop time: {min_loop_time:.2f}ms")
    print(f"   Max loop time: {max_loop_time:.2f}ms")
    print(f"   Target loop time: {1000/TARGET_FPS:.2f}ms (for {TARGET_FPS} FPS)")

    print(f"\n🔍 Component Timing:")
    print(f"   Face detection: {avg_face_time:.2f}ms")
    print(f"   Color tracking: {avg_color_time:.2f}ms")
    print(f"   Other overhead: {avg_loop_time - avg_face_time - avg_color_time:.2f}ms")

    # Performance analysis
    print(f"\n📈 Performance Analysis:")

    if avg_fps >= TARGET_FPS * 0.9:  # Within 10% of target
        print(f"   ✅ EXCELLENT - Hitting target FPS ({avg_fps:.1f} >= {TARGET_FPS * 0.9:.1f})")
    elif avg_fps >= TARGET_FPS * 0.7:
        print(f"   ⚠️  GOOD - Close to target ({avg_fps:.1f} >= {TARGET_FPS * 0.7:.1f})")
    else:
        print(f"   ❌ POOR - Below target ({avg_fps:.1f} < {TARGET_FPS * 0.7:.1f})")

    if avg_loop_time < 1000/TARGET_FPS:
        print(f"   ✅ Loop time within budget ({avg_loop_time:.1f}ms < {1000/TARGET_FPS:.1f}ms)")
    else:
        print(f"   ⚠️  Loop time exceeds budget ({avg_loop_time:.1f}ms > {1000/TARGET_FPS:.1f}ms)")

    if max_loop_time > 100:
        print(f"   ⚠️  Some frames took >100ms (may cause stuttering)")

    print(f"\n💡 Recommendations:")
    if avg_fps < TARGET_FPS * 0.9:
        print(f"   - Consider lowering resolution (currently 640x480)")
        print(f"   - Reduce MediaPipe confidence threshold")
        print(f"   - Disable AR overlay if not needed")
    else:
        print(f"   - Performance is optimal for real-time tracking!")
        print(f"   - Ready for production use")

    print("\n" + "=" * 60)

    # Pass if FPS is reasonable
    if avg_fps >= TARGET_FPS * 0.7:
        print("✅ Performance test PASSED!")
        return True
    else:
        print("❌ Performance test FAILED - FPS too low")
        return False


if __name__ == '__main__':
    success = test_performance()
    sys.exit(0 if success else 1)
