#!/usr/bin/env python3

import sys
sys.path.append('/Users/revanshphull/spoovis')

from modules.gestures import RobotGestures

print("🎭 Testing Gesture Library\n")

gestures = RobotGestures()

print("Available gestures:")
for name in gestures.list_gestures():
    print(f"  - {name}")

print("\n📋 Sample gesture sequence (wave):")
wave = gestures.get_gesture('wave')
for i, (x, y, z, duration) in enumerate(wave):
    print(f"  Step {i+1}: Move to ({x}, {y}, {z}) for {duration}s")

print("\n📋 Sample gesture sequence (fist_bump):")
fist_bump = gestures.get_gesture('fist_bump')
for i, (x, y, z, duration) in enumerate(fist_bump):
    print(f"  Step {i+1}: Move to ({x}, {y}, {z}) for {duration}s")

print("\n✅ Gesture system working!")
