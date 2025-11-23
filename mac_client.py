#!/usr/bin/env python3
"""
Mac Client - Telekinetic Robot Vision & Brain System (Production Grade)
Runs Vision (OpenCV), AI Brain (Gemini 2.5 Flash), Voice (Fish Audio), and UI.

Architecture: High-power Mac runs all AI processing and sends lightweight
              UDP commands to Raspberry Pi for physical execution.

Author: Production-Grade Telekinetic Robot System
"""

import asyncio
import cv2
import numpy as np
import socket
import json
import time
import aiohttp
import subprocess
from typing import Optional, Tuple
import google.generativeai as genai

# ============================================================================
# CONFIGURATION
# ============================================================================

# Raspberry Pi Network Address
PI_IP_ADDRESS = "10.141.54.76"  # ⚠️ CHANGE THIS TO YOUR PI'S IP!
PI_PORT = 5005

# API Keys (Pre-configured from existing setup)
GEMINI_API_KEY = "AIzaSyA0n2m803EBkU9noFB58MITbo8zYIHPfz8"
FISH_AUDIO_API_KEY = "8e0b7ada0d4e457e9a00a3e7d6e595ca"
FISH_AUDIO_REF_ID = "b545c585f631496c914815291da4e893"  # Jarvis voice

# Camera Settings
CAMERA_INDEX = 0
FRAME_WIDTH = 640
FRAME_HEIGHT = 480

# Vision Update Rate
VISION_FPS = 30  # Send coordinates 30 times/second

# CRITICAL: Coordinate Mapping (Screen Pixels → Robot Millimeters)
# =================================================================
# Screen coordinate system:
#   X: 0 (left edge) → 640 (right edge)
#   Y: 0 (top edge) → 480 (bottom edge)
#
# Robot coordinate system (uArm Swift Pro):
#   X: 120mm (near) → 280mm (far)  - Reach distance
#   Y: +150mm (left) → -150mm (right) - Side to side
#   Z: 100mm (hover height, fixed for tracking)
#
# Mapping logic:
#   Screen X (0→640) maps to Robot Y (+150→-150)  [LEFT to RIGHT]
#   Screen Y (0→480) maps to Robot X (280→120)    [FAR to NEAR, inverted]
#   Screen center (320, 240) = Robot center (200, 0, 100)
# =================================================================

ROBOT_X_MIN, ROBOT_X_MAX = 120, 280  # Forward reach range
ROBOT_Y_MIN, ROBOT_Y_MAX = -150, 150  # Side-to-side range
ROBOT_Z_HOVER = 100  # Default hover height (mm)
ROBOT_Z_GRAB = 60    # Lower height for grabbing (mm)

# Blue Object Detection (HSV color space)
BLUE_HSV_LOWER = np.array([100, 100, 100])
BLUE_HSV_UPPER = np.array([130, 255, 255])

# ============================================================================
# ROBOT REMOTE CONTROLLER
# ============================================================================

class RobotRemote:
    """
    Sends UDP commands to Raspberry Pi server.
    Fire-and-forget protocol for ultra-low latency.
    """

    def __init__(self, pi_ip: str, pi_port: int):
        self.pi_ip = pi_ip
        self.pi_port = pi_port
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)  # UDP

        # Stats
        self.commands_sent = 0
        self.last_position = None

        print(f"🌐 Robot remote initialized -> {pi_ip}:{pi_port}")

    def send_command(self, command: dict):
        """Send JSON command via UDP (fire-and-forget)"""
        try:
            message = json.dumps(command).encode('utf-8')
            self.sock.sendto(message, (self.pi_ip, self.pi_port))
            self.commands_sent += 1
        except Exception as e:
            print(f"❌ Network error: {e}")

    def update_position(self, pixel_x: int, pixel_y: int):
        """
        CRITICAL METHOD: Convert screen pixels to robot coordinates.

        Coordinate transformation:
        1. Screen X (0-640) → Robot Y (+150 to -150)
           - Left edge (0) = +150mm (robot's left)
           - Right edge (640) = -150mm (robot's right)
           - Center (320) = 0mm (robot center)

        2. Screen Y (0-480) → Robot X (280 to 120)
           - Top edge (0) = 280mm (far reach)
           - Bottom edge (480) = 120mm (near reach)
           - Center (240) = 200mm (mid reach)

        3. Z is fixed at ROBOT_Z_HOVER (100mm)

        Args:
            pixel_x: Horizontal pixel (0-640)
            pixel_y: Vertical pixel (0-480)
        """
        # Map X (0-640) to Robot Y (+150 to -150)
        # Using np.interp for smooth linear interpolation
        robot_y = np.interp(
            pixel_x,
            [0, FRAME_WIDTH],      # Input range
            [ROBOT_Y_MAX, ROBOT_Y_MIN]  # Output range (+150 to -150)
        )

        # Map Y (0-480) to Robot X (280 to 120)
        # INVERTED: Top of screen = far reach, bottom = near reach
        robot_x = np.interp(
            pixel_y,
            [0, FRAME_HEIGHT],     # Input range
            [ROBOT_X_MAX, ROBOT_X_MIN]  # Output range (280 to 120)
        )

        # Fixed hover height
        robot_z = ROBOT_Z_HOVER

        # Round to integers for cleaner values
        robot_x = round(robot_x)
        robot_y = round(robot_y)
        robot_z = round(robot_z)

        # Send MOVE command
        self.move(robot_x, robot_y, robot_z)

        # Store for reference
        self.last_position = (robot_x, robot_y, robot_z)

        return (robot_x, robot_y, robot_z)

    def move(self, x: float, y: float, z: float):
        """Send MOVE command"""
        self.send_command({
            "cmd": "MOVE",
            "x": x,
            "y": y,
            "z": z
        })

    def grab(self):
        """Send GRAB command"""
        self.send_command({"cmd": "GRAB"})
        print(f"🤏 Sent GRAB command")

    def release(self):
        """Send RELEASE command"""
        self.send_command({"cmd": "RELEASE"})
        print(f"👋 Sent RELEASE command")

    def wake(self):
        """Send WAKE command"""
        self.send_command({"cmd": "WAKE"})
        print(f"🏠 Sent WAKE command")

# ============================================================================
# VISION TRACKER
# ============================================================================

class VisionTracker:
    """
    Tracks blue objects using OpenCV HSV color detection.
    Outputs pixel coordinates for remote controller.
    """

    def __init__(self, camera_index: int = 0):
        self.cap = cv2.VideoCapture(camera_index)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_WIDTH)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_HEIGHT)

        self.blue_position: Optional[Tuple[int, int]] = None
        self.last_frame: Optional[np.ndarray] = None

        print(f"📹 Camera initialized: {FRAME_WIDTH}x{FRAME_HEIGHT}")

    def get_frame(self) -> Optional[np.ndarray]:
        """Capture single frame"""
        ret, frame = self.cap.read()
        if ret:
            self.last_frame = frame
            return frame
        return None

    def track_blue_object(self, frame: np.ndarray) -> Optional[Tuple[int, int]]:
        """
        Track blue object in frame using HSV color detection.

        Returns:
            (cx, cy): Pixel coordinates of object centroid, or None if not found
        """
        # Convert BGR → HSV
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

        # Create mask for blue color
        mask = cv2.inRange(hsv, BLUE_HSV_LOWER, BLUE_HSV_UPPER)

        # Morphological operations to clean up mask
        kernel = np.ones((5, 5), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)

        # Find contours
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        if contours:
            # Get largest contour
            largest_contour = max(contours, key=cv2.contourArea)
            area = cv2.contourArea(largest_contour)

            # Filter small noise
            if area > 500:
                # Calculate centroid
                M = cv2.moments(largest_contour)
                if M["m00"] != 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])

                    # Draw on frame
                    cv2.circle(frame, (cx, cy), 10, (0, 255, 0), -1)
                    cv2.drawContours(frame, [largest_contour], -1, (0, 255, 0), 2)

                    # Draw crosshair
                    cv2.line(frame, (cx-20, cy), (cx+20, cy), (0, 255, 0), 2)
                    cv2.line(frame, (cx, cy-20), (cx, cy+20), (0, 255, 0), 2)

                    self.blue_position = (cx, cy)
                    return (cx, cy)

        self.blue_position = None
        return None

    def release(self):
        """Release camera"""
        self.cap.release()

# ============================================================================
# AI BRAIN - Gemini 2.5 Flash
# ============================================================================

class Brain:
    """
    AI Brain using Gemini 2.5 Flash for vision analysis and decision making.
    """

    def __init__(self, api_key: str):
        genai.configure(api_key=api_key)
        # CRITICAL: Using Gemini 2.5 Flash (NOT 1.5!)
        self.model = genai.GenerativeModel('gemini-2.5-flash')

        print(f"🧠 Gemini 2.5 Flash initialized")

    async def decide(self, frame: np.ndarray, user_text: str) -> str:
        """
        Send frame to Gemini with user prompt.

        Args:
            frame: OpenCV image (BGR format)
            user_text: User's question or command

        Returns:
            Gemini's text response
        """
        try:
            # Convert OpenCV BGR → RGB
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

            # Encode frame as JPEG
            _, buffer = cv2.imencode('.jpg', rgb_frame)
            image_bytes = buffer.tobytes()

            # Create vision prompt
            full_prompt = f"""
You are controlling a robot arm. Analyze this camera view.

User: {user_text}

Instructions:
- If you see a blue object and I should grab it, respond with exactly: "GRAB"
- If I'm holding something and should release it, respond with exactly: "RELEASE"
- Otherwise, describe what you see briefly in 1-2 sentences.

Be decisive and concise.
"""

            # Send to Gemini (blocking call in async context)
            response = await asyncio.to_thread(
                self.model.generate_content,
                [full_prompt, {"mime_type": "image/jpeg", "data": image_bytes}]
            )

            return response.text.strip()

        except Exception as e:
            print(f"❌ Gemini error: {e}")
            return ""

# ============================================================================
# VOICE - Fish Audio TTS
# ============================================================================

class Voice:
    """Text-to-Speech using Fish Audio REST API"""

    def __init__(self, api_key: str, reference_id: str):
        self.api_key = api_key
        self.reference_id = reference_id
        self.endpoint = "https://api.fish.audio/v1/tts"

        print(f"🔊 Fish Audio TTS initialized (Jarvis voice)")

    async def speak(self, text: str):
        """Generate and play TTS audio"""
        try:
            print(f"🗣️ Speaking: {text}")

            # Prepare request
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            payload = {
                "text": text,
                "reference_id": self.reference_id,
                "format": "mp3",
                "mp3_bitrate": 128,
                "normalize": True
            }

            # Make async HTTP request
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    self.endpoint,
                    headers=headers,
                    json=payload,
                    timeout=aiohttp.ClientTimeout(total=10)
                ) as response:
                    if response.status == 200:
                        audio_data = await response.read()

                        # Save to temp file
                        temp_file = "/tmp/tts_output.mp3"
                        with open(temp_file, "wb") as f:
                            f.write(audio_data)

                        # Play using afplay (macOS) - non-blocking
                        subprocess.Popen(
                            ["afplay", temp_file],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL
                        )
                    else:
                        error_text = await response.text()
                        print(f"❌ TTS API error {response.status}: {error_text}")

        except Exception as e:
            print(f"❌ TTS error: {e}")

# ============================================================================
# MAIN TELEKINETIC SYSTEM
# ============================================================================

class TelekineticSystem:
    """
    Main system integrating Vision, Brain, Voice, and Robot control.

    Architecture:
    - Vision Loop: 30 Hz continuous tracking
    - Cognitive Loop: Periodic AI analysis (every 5 seconds)
    - Both loops run concurrently via asyncio
    """

    def __init__(self):
        # Initialize all subsystems
        self.remote = RobotRemote(PI_IP_ADDRESS, PI_PORT)
        self.vision = VisionTracker(CAMERA_INDEX)
        self.brain = Brain(GEMINI_API_KEY)
        self.voice = Voice(FISH_AUDIO_API_KEY, FISH_AUDIO_REF_ID)

        # State
        self.running = True
        self.last_vision_update = 0
        self.vision_interval = 1.0 / VISION_FPS  # 33ms for 30Hz

        print(f"🚀 Telekinetic System initialized!")

    async def vision_loop(self):
        """
        Reflex Loop: Runs at 30 Hz.
        Continuously tracks blue object and sends position updates to Pi.
        """
        print(f"👁️ Vision loop started (30 Hz)")

        while self.running:
            current_time = time.time()

            # Rate limiting to 30 Hz
            if current_time - self.last_vision_update < self.vision_interval:
                await asyncio.sleep(0.001)  # 1ms sleep
                continue

            self.last_vision_update = current_time

            # Get frame
            frame = self.vision.get_frame()
            if frame is None:
                continue

            # Track blue object
            blue_pos = self.vision.track_blue_object(frame)

            if blue_pos:
                # Convert pixel coordinates to robot coordinates
                robot_coords = self.remote.update_position(blue_pos[0], blue_pos[1])

                # Display mapping on frame
                cv2.putText(
                    frame,
                    f"Screen: ({blue_pos[0]}, {blue_pos[1]})",
                    (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (255, 255, 255),
                    2
                )
                cv2.putText(
                    frame,
                    f"Robot: X={robot_coords[0]} Y={robot_coords[1]} Z={robot_coords[2]}",
                    (10, 60),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 255, 0),
                    2
                )

            # Draw center crosshair for reference
            cv2.line(frame, (FRAME_WIDTH//2 - 20, FRAME_HEIGHT//2),
                    (FRAME_WIDTH//2 + 20, FRAME_HEIGHT//2), (128, 128, 128), 1)
            cv2.line(frame, (FRAME_WIDTH//2, FRAME_HEIGHT//2 - 20),
                    (FRAME_WIDTH//2, FRAME_HEIGHT//2 + 20), (128, 128, 128), 1)

            # Show frame
            cv2.imshow("Telekinetic Vision [Press Q to quit, G to grab, R to release, W to wake]", frame)

            # Handle keyboard
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                self.running = False
            elif key == ord('g'):
                self.remote.grab()
            elif key == ord('r'):
                self.remote.release()
            elif key == ord('w'):
                self.remote.wake()

    async def cognitive_loop(self):
        """
        Cognitive Loop: Runs every 5 seconds.
        Sends frames to Gemini for high-level reasoning and decision making.
        """
        print(f"🧠 Cognitive loop started")

        while self.running:
            # Wait 5 seconds between analyses
            await asyncio.sleep(5.0)

            if self.vision.last_frame is not None:
                # Ask Gemini to analyze the scene
                response = await self.brain.decide(
                    self.vision.last_frame,
                    "Should I grab the blue object I see?"
                )

                print(f"🧠 Gemini says: {response}")

                # Parse response and take action
                if "GRAB" in response.upper():
                    self.remote.grab()
                    await self.voice.speak("Grabbing the object now")
                elif "RELEASE" in response.upper():
                    self.remote.release()
                    await self.voice.speak("Releasing the object")
                else:
                    # Just speak the observation
                    await self.voice.speak(response)

    async def run(self):
        """Run both loops concurrently"""
        print(f"\n{'='*60}")
        print(f"🤖 TELEKINETIC SYSTEM ONLINE")
        print(f"{'='*60}")
        print(f"📍 Pi Server: {PI_IP_ADDRESS}:{PI_PORT}")
        print(f"🧠 AI Model: Gemini 2.5 Flash")
        print(f"🔊 Voice: Fish Audio (Jarvis)")
        print(f"\n⌨️  Controls:")
        print(f"   Q - Quit")
        print(f"   G - Manual Grab")
        print(f"   R - Manual Release")
        print(f"   W - Wake (reset to home)")
        print(f"{'='*60}\n")

        # Run both loops concurrently
        await asyncio.gather(
            self.vision_loop(),
            self.cognitive_loop()
        )

    def cleanup(self):
        """Cleanup resources"""
        print(f"\n🛑 Shutting down...")
        self.vision.release()
        cv2.destroyAllWindows()
        print(f"   Commands sent: {self.remote.commands_sent}")

# ============================================================================
# ENTRY POINT
# ============================================================================

async def main():
    system = TelekineticSystem()

    try:
        await system.run()
    except KeyboardInterrupt:
        print(f"\n⚠️ Interrupted by user")
    finally:
        system.cleanup()

if __name__ == "__main__":
    asyncio.run(main())
