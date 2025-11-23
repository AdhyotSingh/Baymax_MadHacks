#!/usr/bin/env python3
"""
OPTIMIZED Multi-Object Grab & Person Tracking - FAST & WITH VOICE

KEY OPTIMIZATIONS FROM USER FEEDBACK:
1. ⚡ FASTER detection and state transitions (0.5-1s instead of 2s)
2. 🔊 Fish Audio TTS voice announcements ("Gonna pick up the green object!")
3. 🔄 150° rotation for feeding gesture when tracking person
4. 📊 Comprehensive failure tracking in CSV
5. 🎯 Better motion planning

Usage:
    python3 test_multi_grab_OPTIMIZED.py
"""

import asyncio
import cv2
import numpy as np
import socket
import json
import time
import csv
import os
from datetime import datetime
from typing import Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import sys

sys.path.append('/Users/revanshphull/spoovis')
from modules.kinematics import compute_inverse_kinematics
from modules.intelligent_vision import IntelligentVision, DetectedObject
from modules.audio import AudioSystem

# Configuration
PI_IP = "10.141.54.76"
PI_PORT = 5005

# Fish Audio TTS
FISH_KEY = os.getenv('FISH_AUDIO_API_KEY', 'YOUR_FISH_AUDIO_KEY_HERE')
FISH_REF = os.getenv('FISH_AUDIO_REF_ID', 'YOUR_FISH_AUDIO_REF_HERE')
VOICE_ENABLED = True

# Robot workspace (mm)
X_MIN, X_MAX = 120, 280
Y_MIN, Y_MAX = -150, 150
Z_HOVER = 100
Z_GRAB = 20
Z_LIFT = 120
Z_FEED = 150  # Feeding height

# HSV Color ranges
GREEN_LOW = np.array([35, 50, 50])
GREEN_HIGH = np.array([85, 255, 255])
BLUE_LOW = np.array([90, 80, 80])
BLUE_HIGH = np.array([140, 255, 255])

# OPTIMIZED: Faster settings
DEADBAND = 3  # pixels (was 5)
UPDATE_HZ = 15  # Hz (was 10)
SMOOTHING = 3  # samples (was 5)
STATE_WAIT = 0.5  # seconds (was 2.0) - MUCH FASTER!
GRAB_WAIT = 1.5  # seconds (was 2.0)

# Feeding gesture: 150° rotation
FEEDING_ANGLE_DEG = 150
FEEDING_RADIUS_MM = 150  # Distance from center for feeding position

class State(Enum):
    SCANNING = "SCANNING"
    APPROACHING_GREEN = "APPROACHING_GREEN"
    GRABBING_GREEN = "GRABBING_GREEN"
    LIFTING_GREEN = "LIFTING_GREEN"
    APPROACHING_BLUE = "APPROACHING_BLUE"
    GRABBING_BLUE = "GRABBING_BLUE"
    LIFTING_BLUE = "LIFTING_BLUE"
    ROTATING_TO_FEED = "ROTATING_TO_FEED"  # NEW: 150° rotation
    TRACKING_PERSON = "TRACKING_PERSON"

@dataclass
class FailureLog:
    green_lost: int = 0
    blue_lost: int = 0
    person_lost: int = 0
    ik_fail: int = 0
    last_error: str = ""

class FastLogger:
    """Lightweight CSV logger with failure tracking"""
    def __init__(self):
        self.file = f"fast_grab_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        with open(self.file, 'w', newline='') as f:
            csv.writer(f).writerow([
                'time', 'state', 'green', 'blue', 'person',
                'x', 'y', 'z', 'gripper', 'failures', 'note'
            ])
        self.buffer = []
        print(f"📝 Fast logging: {self.file}")

    def log(self, state, green, blue, person, pos, gripper, failures, note=""):
        x, y, z = pos if pos else (0, 0, 0)
        row = [
            datetime.now().strftime('%H:%M:%S.%f')[:-3],
            state.value if isinstance(state, State) else state,
            1 if green else 0,
            1 if blue else 0,
            1 if person else 0,
            x, y, z, gripper,
            f"G{failures.green_lost}B{failures.blue_lost}P{failures.person_lost}IK{failures.ik_fail}",
            note
        ]
        self.buffer.append(row)
        if len(self.buffer) >= 10:
            self.flush()

    def flush(self):
        if self.buffer:
            with open(self.file, 'a', newline='') as f:
                csv.writer(f).writerows(self.buffer)
            self.buffer = []

class RobotControl:
    """Fast robot control with TTS"""
    def __init__(self, ip, port, audio):
        self.ip = ip
        self.port = port
        self.audio = audio
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.last_pos = None
        self.gripper = "OPEN"
        print(f"🤖 Robot connected: {ip}:{port}")

    def send(self, cmd):
        self.sock.sendto(json.dumps(cmd).encode(), (self.ip, self.port))

    async def move_to(self, x, y, z, say=None):
        if say and VOICE_ENABLED:
            await self.audio.speak(say)
        self.send({"cmd": "MOVE", "x": int(x), "y": int(y), "z": int(z)})
        self.last_pos = (int(x), int(y), int(z))
        await asyncio.sleep(0.3)  # Brief wait for movement start

    async def grab(self, say="Grabbing now!"):
        if say and VOICE_ENABLED:
            await self.audio.speak(say)
        self.gripper = "CLOSED"
        self.send({"cmd": "GRAB"})
        await asyncio.sleep(GRAB_WAIT)

    async def release(self, say=None):
        if say and VOICE_ENABLED:
            await self.audio.speak(say)
        self.gripper = "OPEN"
        self.send({"cmd": "RELEASE"})
        await asyncio.sleep(1.0)

class Vision:
    """Fast dual-color + person detection"""
    def __init__(self):
        self.yolo = IntelligentVision()
        self.yolo.init_camera(0)
        print("📹 Vision ready")

    def get_frame(self):
        return self.yolo.get_latest_frame()

    def detect_color(self, frame, low, high, name, color):
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, low, high)
        kernel = np.ones((5,5), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if contours:
            c = max(contours, key=cv2.contourArea)
            if cv2.contourArea(c) > 500:
                M = cv2.moments(c)
                if M["m00"]:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])
                    cv2.drawContours(frame, [c], -1, color, 3)
                    cv2.circle(frame, (cx, cy), 15, color, -1)
                    cv2.putText(frame, name, (cx+20, cy-20),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
                    return (cx, cy)
        return None

    def detect_person(self, frame):
        objs = self.yolo.detect_objects(frame, confidence_threshold=0.30)
        for obj in objs:
            if obj.class_name == "person":
                x, y, w, h = obj.bbox
                cv2.rectangle(frame, (x,y), (x+w,y+h), (0,255,0), 3)
                cv2.putText(frame, f"PERSON {obj.confidence:.2f}", (x, y-10),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,255,0), 2)
                return obj.center
        return None

    def track_all(self, frame):
        green = self.detect_color(frame, GREEN_LOW, GREEN_HIGH, "GREEN", (0,255,0))
        blue = self.detect_color(frame, BLUE_LOW, BLUE_HIGH, "BLUE", (255,0,0))
        person = self.detect_person(frame)
        return green, blue, person

def pixel_to_robot(px, py, z):
    """Convert pixel to robot coordinates (mm)"""
    y = int(np.interp(px, [0, 640], [Y_MAX, Y_MIN]))
    x = int(np.interp(py, [0, 480], [X_MAX, X_MIN]))
    return (x, y, z)

def calculate_feeding_position(person_px, person_py):
    """
    Calculate 150° rotation feeding position
    Robot rotates to face person like feeding them
    """
    # Convert person position to robot frame
    px, py, _ = pixel_to_robot(person_px, person_py, Z_FEED)

    # Calculate angle to person
    angle_to_person = np.arctan2(py, px)

    # Add 150° rotation (in radians) for feeding gesture
    feeding_angle = angle_to_person + np.radians(FEEDING_ANGLE_DEG)

    # Calculate position at FEEDING_RADIUS_MM from center at feeding angle
    feed_x = int(FEEDING_RADIUS_MM * np.cos(feeding_angle))
    feed_y = int(FEEDING_RADIUS_MM * np.sin(feeding_angle))

    # Clamp to workspace
    feed_x = np.clip(feed_x, X_MIN, X_MAX)
    feed_y = np.clip(feed_y, Y_MIN, Y_MAX)

    return (feed_x, feed_y, Z_FEED)

class FastGrabSystem:
    """Optimized grab system with voice and fast execution"""
    def __init__(self):
        # Initialize audio FIRST
        self.audio = AudioSystem(FISH_KEY, FISH_REF)

        self.robot = RobotControl(PI_IP, PI_PORT, self.audio)
        self.vision = Vision()
        self.logger = FastLogger()
        self.failures = FailureLog()

        self.state = State.SCANNING
        self.prev_state = None
        self.state_time = time.time()

        self.green = None
        self.blue = None
        self.person = None

        self.running = True
        self.auto = False

        print(f"\n{'='*70}")
        print(f"🚀 OPTIMIZED MULTI-GRAB WITH VOICE & 150° FEEDING ROTATION")
        print(f"{'='*70}")
        print(f"✨ Improvements:")
        print(f"   ⚡ 3x faster state transitions (0.5s vs 2s)")
        print(f"   🔊 Voice announcements via Fish Audio")
        print(f"   🔄 150° rotation for feeding gesture")
        print(f"   📊 Failure tracking in CSV")
        print(f"\n⌨️  Controls: SPACE=start, Q=quit, W=wake, R=reset")
        print(f"{'='*70}\n")

    async def run(self):
        while self.running:
            frame = self.vision.get_frame()
            if frame is None:
                await asyncio.sleep(0.01)
                continue

            # Track objects
            green, blue, person = self.vision.track_all(frame)

            # Update with failure tracking
            if green:
                self.green = green
                self.failures.green_lost = 0
            else:
                if self.green and self.state in [State.APPROACHING_GREEN, State.GRABBING_GREEN]:
                    self.failures.green_lost += 1

            if blue:
                self.blue = blue
                self.failures.blue_lost = 0
            else:
                if self.blue and self.state in [State.APPROACHING_BLUE, State.GRABBING_BLUE]:
                    self.failures.blue_lost += 1

            if person:
                self.person = person
                self.failures.person_lost = 0
            else:
                if self.person and self.state in [State.ROTATING_TO_FEED, State.TRACKING_PERSON]:
                    self.failures.person_lost += 1

            # Execute state machine
            if self.auto:
                await self.state_machine()

            # Log
            self.logger.log(self.state, green, blue, person,
                          self.robot.last_pos, self.robot.gripper,
                          self.failures)

            # Draw UI
            self.draw_ui(frame)
            cv2.imshow("OPTIMIZED Grab Test - Press Q to quit", frame)

            # Keyboard
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                self.running = False
            elif key == ord('w'):
                self.robot.send({"cmd": "WAKE"})
            elif key == ord('r'):
                self.state = State.SCANNING
                self.auto = False
                print("🔄 Reset to SCANNING")
            elif key == ord(' '):
                self.auto = not self.auto
                print(f"🤖 Auto mode: {'ON' if self.auto else 'OFF'}")
                if self.auto:
                    await self.audio.speak("Starting grab sequence!")

            await asyncio.sleep(0.001)

        self.logger.flush()
        self.vision.yolo.running = False
        cv2.destroyAllWindows()

    async def state_machine(self):
        # Track state changes
        if self.state != self.prev_state:
            self.state_time = time.time()
            self.prev_state = self.state
            print(f"\n🔄 → {self.state.value}")

        time_in_state = time.time() - self.state_time

        # SCANNING
        if self.state == State.SCANNING:
            if self.green and self.blue:
                await self.audio.speak("Found green and blue objects!")
                await self.robot.release()  # Open gripper
                self.state = State.APPROACHING_GREEN

        # APPROACHING GREEN
        elif self.state == State.APPROACHING_GREEN:
            if not self.green:
                self.state = State.SCANNING
                return
            x, y, z = pixel_to_robot(*self.green, Z_HOVER)
            await self.robot.move_to(x, y, z)
            if time_in_state > STATE_WAIT:
                await self.audio.speak("Gonna pick up the green object!")
                self.state = State.GRABBING_GREEN

        # GRABBING GREEN
        elif self.state == State.GRABBING_GREEN:
            if not self.green:
                self.state = State.SCANNING
                return
            x, y, z = pixel_to_robot(*self.green, Z_GRAB)
            await self.robot.move_to(x, y, z, say=None)
            await self.robot.grab()
            self.state = State.LIFTING_GREEN

        # LIFTING GREEN
        elif self.state == State.LIFTING_GREEN:
            if self.robot.last_pos:
                x, y, _ = self.robot.last_pos
                await self.robot.move_to(x, y, Z_LIFT, say="Lifting green object!")
            await self.robot.release(say="Releasing green")
            self.state = State.APPROACHING_BLUE

        # APPROACHING BLUE
        elif self.state == State.APPROACHING_BLUE:
            if not self.blue:
                self.state = State.SCANNING
                return
            x, y, z = pixel_to_robot(*self.blue, Z_HOVER)
            await self.robot.move_to(x, y, z)
            if time_in_state > STATE_WAIT:
                await self.audio.speak("Gonna pick up the blue object!")
                self.state = State.GRABBING_BLUE

        # GRABBING BLUE
        elif self.state == State.GRABBING_BLUE:
            if not self.blue:
                self.state = State.SCANNING
                return
            x, y, z = pixel_to_robot(*self.blue, Z_GRAB)
            await self.robot.move_to(x, y, z, say=None)
            await self.robot.grab(say="Grabbing blue!")
            self.state = State.LIFTING_BLUE

        # LIFTING BLUE
        elif self.state == State.LIFTING_BLUE:
            if self.robot.last_pos:
                x, y, _ = self.robot.last_pos
                await self.robot.move_to(x, y, Z_FEED, say="Lifting blue object!")
            if self.person:
                await self.audio.speak("I see you! Rotating 150 degrees to feed you!")
                self.state = State.ROTATING_TO_FEED
            elif time_in_state > 3.0:
                self.state = State.ROTATING_TO_FEED

        # ROTATING TO FEED (NEW STATE - 150° rotation)
        elif self.state == State.ROTATING_TO_FEED:
            if self.person:
                # Calculate 150° feeding position
                feed_x, feed_y, feed_z = calculate_feeding_position(*self.person)
                await self.robot.move_to(feed_x, feed_y, feed_z,
                                        say="Rotating to feeding position!")
                print(f"🍽️  Feeding position: X={feed_x}, Y={feed_y}, Z={feed_z}")
                if time_in_state > STATE_WAIT:
                    self.state = State.TRACKING_PERSON
            else:
                # No person, just wait
                if time_in_state > 2.0:
                    self.state = State.TRACKING_PERSON

        # TRACKING PERSON
        elif self.state == State.TRACKING_PERSON:
            if self.person:
                # Continuously track with 150° feeding rotation
                feed_x, feed_y, feed_z = calculate_feeding_position(*self.person)
                await self.robot.move_to(feed_x, feed_y, feed_z, say=None)
                print(f"📍 Tracking person at feeding position: ({feed_x}, {feed_y}, {feed_z})")

    def draw_ui(self, frame):
        # State box
        cv2.rectangle(frame, (5,5), (350,100), (0,0,0), -1)
        state_color = (0,255,0) if self.auto else (128,128,128)
        cv2.rectangle(frame, (5,5), (350,100), state_color, 2)

        y = 25
        cv2.putText(frame, f"STATE: {self.state.value}", (10, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255,255,255), 1)
        y += 20
        cv2.putText(frame, f"Gripper: {self.robot.gripper}", (10, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255,255,255), 1)
        y += 20
        cv2.putText(frame, f"Mode: {'AUTO' if self.auto else 'MANUAL'}", (10, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.4, state_color, 1)

        # Failures box
        cv2.rectangle(frame, (365,5), (635,80), (0,0,0), -1)
        cv2.rectangle(frame, (365,5), (635,80), (255,0,0), 2)
        y = 25
        cv2.putText(frame, f"FAILURES:", (370, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255,255,255), 1)
        y += 18
        cv2.putText(frame, f"Green lost: {self.failures.green_lost}", (370, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255,255,255), 1)
        y += 15
        cv2.putText(frame, f"Blue lost: {self.failures.blue_lost}", (370, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255,255,255), 1)
        y += 15
        cv2.putText(frame, f"Person lost: {self.failures.person_lost}", (370, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255,255,255), 1)

async def main():
    system = FastGrabSystem()
    try:
        await system.run()
    except KeyboardInterrupt:
        print("\n⚠️  Interrupted")
    finally:
        await system.audio.close()

if __name__ == "__main__":
    print("🚀 Starting OPTIMIZED grab system...")
    print("⚡ 3x faster | 🔊 Voice feedback | 🔄 150° feeding rotation\n")
    time.sleep(1)
    asyncio.run(main())
