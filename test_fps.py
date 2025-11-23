#!/usr/bin/env python3
"""
Quick FPS test - verify smooth 30 FPS video
"""

import cv2
import time
import numpy as np

def test_fps():
    print("🎥 Testing camera FPS...")

    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    cap.set(cv2.CAP_PROP_FPS, 30)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    if not cap.isOpened():
        print("❌ Camera failed")
        return

    print("✅ Camera opened")
    print("📊 Measuring FPS for 5 seconds...")

    cv2.namedWindow('FPS Test', cv2.WINDOW_NORMAL)

    frame_count = 0
    start_time = time.time()
    fps_values = []

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        frame_count += 1
        current_time = time.time()
        elapsed = current_time - start_time

        if elapsed > 0:
            fps = frame_count / elapsed
            fps_values.append(fps)

            # Draw FPS on frame
            cv2.putText(frame, f"FPS: {fps:.1f}", (10, 30),
                       cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)

            # Draw target line
            cv2.line(frame, (0, 60), (int(fps * 20), 60), (0, 255, 0), 3)
            cv2.line(frame, (0, 60), (600, 60), (100, 100, 100), 1)
            cv2.putText(frame, "Target: 30 FPS", (10, 55),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

        cv2.imshow('FPS Test', frame)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

        if elapsed > 5:
            break

    cap.release()
    cv2.destroyAllWindows()

    if fps_values:
        avg_fps = sum(fps_values[-30:]) / len(fps_values[-30:])  # Last 30 samples
        print(f"\n📊 RESULTS:")
        print(f"   Average FPS: {avg_fps:.1f}")
        print(f"   Min FPS: {min(fps_values):.1f}")
        print(f"   Max FPS: {max(fps_values):.1f}")

        if avg_fps >= 25:
            print("   ✅ SMOOTH - Video is buttery smooth!")
        elif avg_fps >= 20:
            print("   ⚠️  OK - Slight lag but acceptable")
        else:
            print("   ❌ LAGGY - Video is choppy")

    print(f"\n   Total frames: {frame_count}")
    print(f"   Total time: {elapsed:.1f}s")

if __name__ == '__main__':
    test_fps()
