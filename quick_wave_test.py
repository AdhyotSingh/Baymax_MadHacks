#!/usr/bin/env python3
"""
⚡ SUPER QUICK WAVE TEST - Just waves immediately at (100,0,100)
Edit the coordinates below and run!
"""

import socket
import json
import time

# 🎯 EDIT THESE COORDINATES:
X = 220   # Forward/back - FULLY EXTENDED (sleeping arm position)
Y = 0     # Left/right (0 = center)
Z = 25    # Height - EXTRA FLAT (almost on table)

WAVE_LEFT = -120   # Increased range of motion
WAVE_RIGHT = 120   # Increased range of motion

PI_IP = "10.141.54.76"
PI_PORT = 5005

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

def move(x, y, z, delay=0.4):
    cmd = json.dumps({"cmd": "MOVE", "x": x, "y": y, "z": z}).encode()
    sock.sendto(cmd, (PI_IP, PI_PORT))
    print(f"→ ({x:3d}, {y:4d}, {z:3d})")
    time.sleep(delay)

print(f"\n🤚 QUICK WAVE TEST at ({X}, {Y}, {Z})")
print(f"   💤 EXTRA FLAT SLEEPING POSITION")
print(f"   X={X} (fully extended), Y={Y} (center), Z={Z} (extra flat)")
print(f"   Wave range: {WAVE_LEFT} to {WAVE_RIGHT} (increased motion)\n")

# Wave sequence
move(X, Y, Z, 0.8)          # Home
move(X, WAVE_LEFT, Z)       # Left
move(X, WAVE_RIGHT, Z)      # Right
move(X, WAVE_LEFT, Z)       # Left
move(X, WAVE_RIGHT, Z)      # Right
move(X, Y, Z, 0.5)          # Home

print("\n✅ Done!\n")
