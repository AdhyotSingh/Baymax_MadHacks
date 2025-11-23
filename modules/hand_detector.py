#!/usr/bin/env python3
"""
Hand Gesture Detector using MediaPipe Hands
Detects wave gesture to unlock door in the locked-out demo
"""

import cv2
import numpy as np
from typing import Optional, Tuple, List
import time

try:
    import mediapipe as mp
    MEDIAPIPE_AVAILABLE = True
except ImportError:
    MEDIAPIPE_AVAILABLE = False


class HandGestureDetector:
    """
    Detects hand gestures using MediaPipe Hands
    Specifically optimized to detect a WAVE gesture for door unlocking
    """

    def __init__(self):
        if not MEDIAPIPE_AVAILABLE:
            raise ImportError("MediaPipe not available! Install with: pip install mediapipe")

        self.mp_hands = mp.solutions.hands
        self.mp_drawing = mp.solutions.drawing_utils
        self.mp_drawing_styles = mp.solutions.drawing_styles

        # Initialize MediaPipe Hands
        self.hands = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=2,
            min_detection_confidence=0.7,
            min_tracking_confidence=0.5
        )

        # Wave detection state
        self.wave_positions = []  # Track hand x positions
        self.last_detection_time = 0
        self.wave_threshold = 50  # Minimum pixel movement for wave
        self.wave_cooldown = 2.0  # Seconds before detecting another wave

        print("✅ Hand Gesture Detector initialized (MediaPipe Hands)")

    def detect_wave_gesture(self, frame: np.ndarray) -> Tuple[bool, Optional[Tuple[int, int]]]:
        """
        Detect wave gesture in frame

        Returns:
            (wave_detected, hand_position):
                - wave_detected: True if wave detected
                - hand_position: (x, y) center of hand if detected, None otherwise
        """
        # Convert BGR to RGB
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self.hands.process(rgb_frame)

        if not results.multi_hand_landmarks:
            # No hands detected - reset wave tracking
            if len(self.wave_positions) > 0:
                self.wave_positions.clear()
            return False, None

        # Get first hand
        hand_landmarks = results.multi_hand_landmarks[0]

        # Calculate hand center (average of all landmarks)
        h, w, _ = frame.shape
        x_coords = [lm.x * w for lm in hand_landmarks.landmark]
        y_coords = [lm.y * h for lm in hand_landmarks.landmark]

        hand_x = int(np.mean(x_coords))
        hand_y = int(np.mean(y_coords))

        # Draw hand landmarks on frame
        self.mp_drawing.draw_landmarks(
            frame,
            hand_landmarks,
            self.mp_hands.HAND_CONNECTIONS,
            self.mp_drawing_styles.get_default_hand_landmarks_style(),
            self.mp_drawing_styles.get_default_hand_connections_style()
        )

        # Wave detection logic: track horizontal movement
        current_time = time.time()

        # Add current position to wave tracking
        self.wave_positions.append((current_time, hand_x))

        # Keep only last 15 positions (about 0.5 seconds at 30fps)
        if len(self.wave_positions) > 15:
            self.wave_positions.pop(0)

        # Detect wave: need at least 8 positions
        if len(self.wave_positions) >= 8:
            # Check for left-right-left or right-left-right pattern
            x_positions = [pos[1] for pos in self.wave_positions]

            # Calculate direction changes
            direction_changes = 0
            for i in range(1, len(x_positions) - 1):
                prev_diff = x_positions[i] - x_positions[i-1]
                curr_diff = x_positions[i+1] - x_positions[i]

                # Direction changed if signs differ and movement is significant
                if abs(prev_diff) > 10 and abs(curr_diff) > 10:
                    if (prev_diff > 0 and curr_diff < 0) or (prev_diff < 0 and curr_diff > 0):
                        direction_changes += 1

            # Calculate total horizontal range
            x_range = max(x_positions) - min(x_positions)

            # Wave detected if:
            # 1. At least 2 direction changes (back and forth)
            # 2. Horizontal movement > threshold
            # 3. Cooldown period passed
            if (direction_changes >= 2 and
                x_range > self.wave_threshold and
                current_time - self.last_detection_time > self.wave_cooldown):

                self.last_detection_time = current_time
                self.wave_positions.clear()
                return True, (hand_x, hand_y)

        return False, (hand_x, hand_y)

    def draw_detection_status(self, frame: np.ndarray, wave_detected: bool, hand_pos: Optional[Tuple[int, int]]):
        """Draw detection status on frame"""
        h, w = frame.shape[:2]

        # Status box
        status_text = "WAVE DETECTED!" if wave_detected else "Waiting for wave..."
        status_color = (0, 255, 0) if wave_detected else (128, 128, 128)

        cv2.rectangle(frame, (10, h - 80), (400, h - 10), (0, 0, 0), -1)
        cv2.rectangle(frame, (10, h - 80), (400, h - 10), status_color, 2)

        cv2.putText(frame, status_text, (20, h - 50),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, status_color, 2)

        if hand_pos:
            hand_status = "Hand detected"
            cv2.putText(frame, hand_status, (20, h - 25),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)

        # Draw wave indicator
        if wave_detected:
            cv2.circle(frame, (w - 50, 50), 30, (0, 255, 0), -1)
            cv2.putText(frame, "!", (w - 60, 60),
                       cv2.FONT_HERSHEY_SIMPLEX, 1.5, (255, 255, 255), 3)

    def release(self):
        """Release MediaPipe resources"""
        if self.hands:
            self.hands.close()


if __name__ == "__main__":
    """Test the hand gesture detector"""
    print("🤚 Testing Hand Gesture Detector")
    print("Wave your hand left-right-left to trigger detection!")
    print("Press 'q' to quit\n")

    detector = HandGestureDetector()
    cap = cv2.VideoCapture(0)

    wave_count = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        # Flip for mirror view
        frame = cv2.flip(frame, 1)

        # Detect wave
        wave_detected, hand_pos = detector.detect_wave_gesture(frame)

        if wave_detected:
            wave_count += 1
            print(f"🎉 WAVE #{wave_count} DETECTED!")

        # Draw status
        detector.draw_detection_status(frame, wave_detected, hand_pos)

        # Show frame
        cv2.imshow("Hand Gesture Detector - Press Q to quit", frame)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()
    detector.release()

    print(f"\n✅ Test complete! Detected {wave_count} waves")
