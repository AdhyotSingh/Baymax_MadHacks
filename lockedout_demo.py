#!/usr/bin/env python3
"""
🚪 LOCKED-OUT DEMO 🚪

SCENARIO:
You are locked out of your room, but Baymax is inside!
You call Baymax via FaceTime/video call and say "Baymax I am locked out!"
Baymax:
1. Understands your distress using Gemini AI
2. Responds with empathy using Fish Audio TTS
3. Thinks about the solution (thinking gesture)
4. Waves at the gesture-based door lock to unlock it
5. The door unlocks and you're saved!

HARDWARE:
- Mac with webcam (simulates FaceTime)
- Raspberry Pi robot (waves to unlock door)
- Hand gesture detector (detects wave for door unlock)

DEMO FLOW:
1. Baymax is idle inside the room
2. Incoming video call from you (locked out)
3. Baymax answers and greets you
4. You say "Baymax I am locked out!"
5. Baymax thinks and executes unlock sequence
6. Door unlocks when Baymax waves
7. Success! You're back in!
"""

import asyncio
import cv2
import numpy as np
import time
import os
import sys
from typing import Optional
from PIL import Image

sys.path.append('/Users/revanshphull/spoovis')
from modules.intelligent_vision import IntelligentVision
from modules.audio import AudioSystem
from modules.lockedout_brain import LockedOutBrain
from modules.gestures import GestureController
from modules.hand_detector import HandGestureDetector
from modules.door_controller import DoorController, VideoCallSimulator

# Robot configuration
PI_IP = "10.141.54.76"
PI_PORT = 5005

# API Keys
GEMINI_API_KEY = "AIzaSyA0n2m803EBkU9noFB58MITbo8zYIHPfz8"
FISH_KEY = os.getenv('FISH_AUDIO_API_KEY', '8e0b7ada0d4e457e9a00a3e7d6e595ca')
FISH_REF = os.getenv('FISH_AUDIO_REF_ID', 'b545c585f631496c914815291da4e893')

# Camera config
FRAME_WIDTH = 1920
FRAME_HEIGHT = 1080


class RobotRemote:
    """Simple robot remote for sending commands to Pi"""
    def __init__(self, pi_ip: str, pi_port: int):
        import socket
        import json
        self.pi_ip = pi_ip
        self.pi_port = pi_port
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.settimeout(0.1)
        self.last_robot_pos = None

    def send_command(self, command: dict):
        try:
            import json
            message = json.dumps(command).encode('utf-8')
            self.sock.sendto(message, (self.pi_ip, self.pi_port))
        except Exception as e:
            print(f"❌ Command error: {e}")

    def move_to_position(self, x: int, y: int, z: int, force: bool = False):
        self.send_command({"cmd": "MOVE", "x": x, "y": y, "z": z})
        self.last_robot_pos = (x, y, z)
        return (x, y, z), True, "", True

    def wake(self):
        self.send_command({"cmd": "WAKE"})


class LockedOutDemo:
    """
    The ultimate locked-out demo!
    Combines video call, AI understanding, TTS, gestures, and door unlock
    """

    def __init__(self):
        print("\n" + "="*80)
        print("🚪 LOCKED-OUT DEMO - BAYMAX TO THE RESCUE! 🚪")
        print("="*80)

        # Initialize robot
        print("\n🤖 Connecting to robot...")
        self.remote = RobotRemote(PI_IP, PI_PORT)

        # Initialize vision
        print("\n🎥 Initializing camera (1920x1080)...")
        self.vision = IntelligentVision(
            frame_width=FRAME_WIDTH,
            frame_height=FRAME_HEIGHT,
            use_mediapipe=False,
            flip_camera=True
        )
        self.vision.init_camera(0)

        # Initialize AI brain
        print("\n🧠 Initializing Locked-Out Brain (Gemini AI)...")
        self.brain = LockedOutBrain(GEMINI_API_KEY)

        # Initialize gesture controller
        print("\n🎭 Initializing Gesture Controller...")
        self.gesture_controller = GestureController(self.remote)

        # Initialize audio
        print("\n🔊 Initializing Audio System (Fish TTS)...")
        self.audio = AudioSystem(FISH_KEY, FISH_REF)

        # Initialize hand detector (for door unlock)
        print("\n🤚 Initializing Hand Gesture Detector...")
        self.hand_detector = HandGestureDetector()

        # Initialize door and call systems
        print("\n🚪 Initializing Door Controller...")
        self.door = DoorController()

        print("\n📞 Initializing Video Call Simulator...")
        self.video_call = VideoCallSimulator()

        # Demo state
        self.running = True
        self.demo_phase = "WAITING_FOR_CALL"  # WAITING_FOR_CALL, CALL_ACTIVE, UNLOCKING, COMPLETE
        self.frame_count = 0
        self.processing = False

        print("\n✅ ALL SYSTEMS READY!")
        print("\n📋 DEMO CONTROLS:")
        print("   SPACE - Start incoming call (begin demo)")
        print("   c - Auto-complete demo (skip to success)")
        print("   r - Reset demo")
        print("   q - Quit")
        print("="*80 + "\n")

    async def execute_unlock_sequence(self):
        """
        Execute the full unlock sequence:
        1. Think about solution
        2. Explain what to do
        3. Wave at door lock
        4. Door unlocks!
        """
        if self.processing:
            return

        self.processing = True
        self.demo_phase = "UNLOCKING"

        try:
            # Get unlock sequence from brain
            sequence = self.brain.create_unlock_sequence()

            print("\n🎬 EXECUTING UNLOCK SEQUENCE!")
            print("="*60)

            for i, step in enumerate(sequence['steps'], 1):
                action = step['action']
                print(f"\n📍 Step {i}/{len(sequence['steps'])}: {action}")

                if action == 'speak':
                    await self.audio.speak(step['text'])
                    await asyncio.sleep(step['duration'])

                elif action == 'gesture':
                    # Execute gesture with audio
                    gesture_name = step['gesture_name']
                    text = step.get('text', '')

                    if text:
                        await self.gesture_controller.execute_gesture_with_audio(
                            gesture_name, text, self.audio
                        )
                    else:
                        await self.gesture_controller.execute_gesture(gesture_name)

                    # If it's a wave gesture, unlock the door!
                    if gesture_name == 'wave':
                        print("🤚 Wave gesture detected - unlocking door!")
                        await self.door.unlock_with_gesture(gesture_detected=True)

                    await asyncio.sleep(step['duration'])

                elif action == 'wait_for_door':
                    print("⏳ Waiting for door to unlock...")
                    await asyncio.sleep(step['duration'])

            print("\n" + "="*60)
            print("✅ UNLOCK SEQUENCE COMPLETE!")
            print("="*60)

            self.demo_phase = "COMPLETE"

        finally:
            self.processing = False

    async def handle_voice_command(self, text: str, frame: np.ndarray):
        """Handle voice command from user"""
        if self.processing:
            return

        print(f"\n🎤 User said: \"{text}\"")

        # Convert frame to PIL Image for Gemini
        pil_image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        pil_image = pil_image.resize((640, 480))

        # Process with AI brain
        decision = await self.brain.process_distress_call(text, pil_image)

        print(f"🧠 AI Decision: {decision}")

        # Respond to user
        response = decision.get('response', '')
        if response:
            await self.audio.speak(response)

        # Execute action
        action = decision.get('action', 'none')

        if action == 'unlock_door':
            # Start unlock sequence!
            print("\n🚨 USER IS LOCKED OUT - INITIATING RESCUE!")
            await self.execute_unlock_sequence()

    async def main_loop(self):
        """Main demo loop"""
        print("\n🎬 Demo ready! Press SPACE to start incoming call...\n")

        # Start voice recognition
        self.audio.start_listening()

        while self.running:
            frame = self.vision.get_latest_frame()
            if frame is None:
                await asyncio.sleep(0.01)
                continue

            self.frame_count += 1
            display_frame = frame.copy()

            # Detect hand gesture for door unlock visualization
            wave_detected, hand_pos = self.hand_detector.detect_wave_gesture(display_frame)

            # Draw UI
            self._draw_ui(display_frame, wave_detected, hand_pos)

            # Handle voice input during call
            if self.video_call.call_active and not self.processing:
                voice_text = self.audio.get_speech_command(timeout=0.01)
                if voice_text:
                    await self.handle_voice_command(voice_text, display_frame)

            # Show frame
            cv2.imshow("🚪 LOCKED-OUT DEMO - Press Q to quit", display_frame)

            # Handle keyboard
            key = cv2.waitKey(1) & 0xFF

            if key == ord('q'):
                self.running = False
            elif key == ord(' '):
                if self.demo_phase == "WAITING_FOR_CALL":
                    await self.start_demo()
                elif self.demo_phase == "COMPLETE":
                    await self.reset_demo()
            elif key == ord('c'):
                # Auto-complete for quick demo
                if self.video_call.call_active:
                    await self.execute_unlock_sequence()
            elif key == ord('r'):
                await self.reset_demo()

            await asyncio.sleep(0.001)

        self.cleanup()

    async def start_demo(self):
        """Start the incoming call and demo"""
        print("\n📱 STARTING DEMO - Incoming call!")

        # Start incoming call
        await self.video_call.start_incoming_call("You (Locked Out)")

        self.demo_phase = "CALL_ACTIVE"

        # Baymax greets
        greeting = self.brain.get_initial_greeting()
        await self.audio.speak(greeting)

        print("\n✅ Call connected! Say 'Baymax I am locked out!' to continue...")

    async def reset_demo(self):
        """Reset demo to beginning"""
        print("\n🔄 Resetting demo...")

        if self.video_call.call_active:
            await self.video_call.end_call()

        await self.door.lock_door()

        self.demo_phase = "WAITING_FOR_CALL"
        self.processing = False

        print("✅ Demo reset! Press SPACE to start again.")

    def _draw_ui(self, frame: np.ndarray, wave_detected: bool, hand_pos: Optional[tuple]):
        """Draw UI overlays on frame"""
        h, w = frame.shape[:2]

        # Main status panel
        panel_height = 450
        cv2.rectangle(frame, (10, 10), (550, panel_height), (0, 0, 0), -1)

        # Border color based on phase
        if self.demo_phase == "COMPLETE":
            border_color = (0, 255, 0)
        elif self.demo_phase == "UNLOCKING":
            border_color = (0, 165, 255)
        elif self.demo_phase == "CALL_ACTIVE":
            border_color = (255, 255, 0)
        else:
            border_color = (128, 128, 128)

        cv2.rectangle(frame, (10, 10), (550, panel_height), border_color, 3)

        # Title
        y = 50
        cv2.putText(frame, "LOCKED-OUT DEMO", (20, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 1.0, border_color, 2)
        y += 50

        # Demo phase
        phase_text = {
            "WAITING_FOR_CALL": "Press SPACE to start call",
            "CALL_ACTIVE": "Say: 'Baymax I am locked out!'",
            "UNLOCKING": "Baymax is helping...",
            "COMPLETE": "Success! Press SPACE to reset"
        }
        cv2.putText(frame, f"Phase: {phase_text[self.demo_phase]}", (20, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
        y += 40

        # Call status
        call_status = self.video_call.get_status()
        call_text = f"Call: {call_status['state']}"
        if call_status['active']:
            call_text += f" ({call_status['duration']:.1f}s)"
        call_color = (0, 255, 0) if call_status['active'] else (128, 128, 128)
        cv2.putText(frame, call_text, (20, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, call_color, 1)
        y += 35

        # Door status
        door_status = self.door.get_status()
        door_text = f"Door: {door_status['state']}"
        if door_status['progress'] > 0:
            door_text += f" ({door_status['progress']}%)"
        door_color = (0, 255, 0) if not door_status['locked'] else (0, 0, 255)
        cv2.putText(frame, door_text, (20, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, door_color, 2)
        y += 40

        # Wave detection
        wave_text = "Wave: DETECTED!" if wave_detected else "Wave: Monitoring..."
        wave_color = (0, 255, 0) if wave_detected else (128, 128, 128)
        cv2.putText(frame, wave_text, (20, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, wave_color, 1)
        y += 40

        # Scenario info
        cv2.putText(frame, "SCENARIO:", (20, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
        y += 25
        cv2.putText(frame, "You're locked out, call Baymax", (20, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.45, (150, 150, 150), 1)
        y += 20
        cv2.putText(frame, "Baymax uses AI + gestures to help", (20, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.45, (150, 150, 150), 1)
        y += 20
        cv2.putText(frame, "Wave unlocks the door!", (20, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.45, (150, 150, 150), 1)
        y += 40

        # Controls
        cv2.putText(frame, "CONTROLS:", (20, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
        y += 25
        cv2.putText(frame, "SPACE - Start call / Reset", (20, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.45, (150, 150, 150), 1)
        y += 20
        cv2.putText(frame, "C - Auto-complete demo", (20, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.45, (150, 150, 150), 1)
        y += 20
        cv2.putText(frame, "R - Reset", (20, y),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.45, (150, 150, 150), 1)

        # Draw door status indicator (right side)
        door_x = w - 200
        door_y = 50
        door_w = 150
        door_h = 250

        # Door rectangle
        door_rect_color = (0, 255, 0) if not door_status['locked'] else (0, 0, 255)
        cv2.rectangle(frame, (door_x, door_y), (door_x + door_w, door_y + door_h),
                     door_rect_color, 3)

        # Door lock icon
        lock_text = "UNLOCKED" if not door_status['locked'] else "LOCKED"
        cv2.putText(frame, lock_text, (door_x + 10, door_y + 140),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, door_rect_color, 2)

        # Success animation
        if self.demo_phase == "COMPLETE":
            # Draw celebration
            cv2.putText(frame, "SUCCESS!", (w//2 - 150, h//2),
                       cv2.FONT_HERSHEY_SIMPLEX, 2.0, (0, 255, 0), 4)

    def cleanup(self):
        """Cleanup resources"""
        print("\n🛑 Cleaning up...")

        self.audio.stop_listening()
        self.vision.release()
        self.hand_detector.release()
        cv2.destroyAllWindows()

        print("\n✅ Demo complete!")


async def main():
    demo = LockedOutDemo()
    try:
        await demo.main_loop()
    except KeyboardInterrupt:
        print("\n⚠️ Interrupted")
    finally:
        demo.cleanup()


if __name__ == "__main__":
    print("🚀 Starting Locked-Out Demo...")
    print("Make sure Pi server is running!")
    time.sleep(2)
    asyncio.run(main())
