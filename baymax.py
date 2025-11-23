#!/usr/bin/env python3
"""
🤖 BAYMAX - Personal Healthcare Companion Robot
Complete multimodal AI agent with vision, voice, and robotics

Features:
- 👁️ Vision: Real-time face detection + color tracking + AR overlay
- 🎤 Voice Input: Continuous speech recognition (speak anytime!)
- 🔊 Voice Output: Natural TTS responses
- 🧠 AI Brain: Gemini 2.0 multimodal understanding
- 🦾 Robot Control: Smooth Viam robot arm movements

Usage:
    python3 baymax.py

    Then:
    - Speak voice commands OR type text commands
    - Show your face to be detected as "FRIEND"
    - Show blue objects to be detected as "TARGET"
    - Watch AR overlay and physical robot move together
    - Press 'q' in video window to quit
"""

import asyncio
import cv2
import sys
from PIL import Image
from typing import Optional

# Import our modules
from modules.vision import VisionSystem
from modules.audio import AudioSystem
from modules.robot_control import RobotController
from modules.brain import AIBrain

# ==================== CONFIGURATION ====================
# Viam Robot
VIAM_API_KEY = 'ggzafepwtsp0e2yg8dqnqjgw581jvyl1'
VIAM_KEY_ID = '0dfb01fc-a518-45c4-bd4e-555f970ec97e'
VIAM_ADDRESS = 'arm-off-main.zv5jm38wcu.viam.cloud'

# Gemini AI
GEMINI_API_KEY = "AIzaSyA0n2m803EBkU9noFB58MITbo8zYIHPfz8"

# Fish Audio TTS
FISH_AUDIO_KEY = '8e0b7ada0d4e457e9a00a3e7d6e595ca'
FISH_AUDIO_REF = 'b545c585f631496c914815291da4e893'

# Video
FRAME_WIDTH = 640
FRAME_HEIGHT = 480
TARGET_FPS = 30
# =======================================================


class Baymax:
    """Main orchestrator for the complete robot system"""

    def __init__(self):
        # Initialize all subsystems
        self.vision = VisionSystem(FRAME_WIDTH, FRAME_HEIGHT)
        self.audio = AudioSystem(FISH_AUDIO_KEY, FISH_AUDIO_REF)
        self.robot = RobotController(VIAM_API_KEY, VIAM_KEY_ID, VIAM_ADDRESS)
        self.brain = AIBrain(GEMINI_API_KEY)

        # State
        self.running = True
        self.last_friend = None
        self.last_target = None

        # Processing flag to avoid concurrent AI calls
        self.processing = False

        # CRITICAL FIX: Wake word state for basic Baymax
        self.wake_word_active = False
        self.wake_word_timestamp = 0

    async def initialize(self):
        """Initialize all systems"""
        print("\n" + "="*70)
        print("🤖 BAYMAX - Personal Healthcare Companion")
        print("="*70)

        # Connect robot (optional - will work in simulation if fails)
        await self.robot.connect()

        # Initialize camera
        print("📹 Initializing camera...")
        self.vision.init_camera()
        print("✅ Camera ready!")

        # Start microphone listening
        self.audio.start_listening()

        print("\n" + "="*70)
        print("✅ ALL SYSTEMS ONLINE")
        print("="*70)
        print("\n📋 INSTRUCTIONS:")
        print("  • SPEAK voice commands anytime (mic is always listening)")
        print("  • OR type text commands in this terminal")
        print("  • Show your face → GREEN box (FRIEND)")
        print("  • Show blue object → RED box (TARGET)")
        print("  • RED arm overlay = virtual robot visualization")
        print("  • Press 'q' in video window to quit")
        print("\n💡 Try saying: 'Hello Baymax', 'Look left', 'What do you see?'")
        print("="*70 + "\n")

    async def process_command(self, user_text: str, frame: Optional[Image.Image] = None):
        """Process a user command (voice or text)"""
        if self.processing:
            print("⏳ Still processing previous command...")
            return

        self.processing = True

        try:
            # Get current frame if not provided
            if frame is None:
                raw_frame = self.vision.capture_frame()
                if raw_frame is not None:
                    rgb_frame = cv2.cvtColor(raw_frame, cv2.COLOR_BGR2RGB)
                    frame = Image.fromarray(rgb_frame)

            if frame is None:
                print("⚠️ No camera frame available")
                self.processing = False
                return

            # Get AI decision
            print(f"\n🧠 Processing: \"{user_text}\"")
            decision = await self.brain.process(
                frame,
                user_text,
                friend_detected=self.last_friend is not None,
                target_detected=self.last_target is not None
            )

            print(f"💭 Thought: {decision['thought']}")

            # Execute action and speak in parallel
            await asyncio.gather(
                self._execute_action(decision['action']),
                self.audio.speak(decision['reply'])
            )

        except Exception as e:
            print(f"❌ Error processing command: {e}")
        finally:
            self.processing = False

    async def _execute_action(self, action: str):
        """Execute robot action"""
        action = action.upper()

        # Preset movements
        if action in ["WAKE_UP", "LOOK_LEFT", "LOOK_RIGHT", "REACH_FORWARD", "HOME"]:
            print(f"🦾 Action: {action}")
            self.robot.move_to_preset(action)

        # Dynamic tracking
        elif action == "TRACK_FACE" and self.last_friend:
            center_x = self.last_friend.x + self.last_friend.width // 2
            center_y = self.last_friend.y + self.last_friend.height // 2
            angles = self.robot.pixel_to_angles(center_x, center_y, FRAME_WIDTH, FRAME_HEIGHT)
            self.robot.set_target(angles)
            print("🦾 Action: Tracking face")

        elif action == "TRACK_TARGET" and self.last_target:
            center_x = self.last_target.x + self.last_target.width // 2
            center_y = self.last_target.y + self.last_target.height // 2
            angles = self.robot.pixel_to_angles(center_x, center_y, FRAME_WIDTH, FRAME_HEIGHT)
            self.robot.set_target(angles)
            print("🦾 Action: Tracking target")

        elif action != "NONE":
            print(f"⚠️ Unknown action: {action}")

    async def detection_loop(self):
        frame_skip = 0
        while self.running:
            frame = self.vision.capture_frame()
            if frame is not None and frame_skip % 3 == 0:
                friend = await asyncio.to_thread(self.vision.detect_friend, frame)
                target = await asyncio.to_thread(self.vision.detect_target, frame)

                self.last_friend = friend
                self.last_target = target

                if target and not self.processing:
                    center_x = target.x + target.width // 2
                    center_y = target.y + target.height // 2
                    angles = self.robot.pixel_to_angles(center_x, center_y, FRAME_WIDTH, FRAME_HEIGHT)
                    self.robot.set_target(angles)

            frame_skip += 1
            await asyncio.sleep(0.15)

    async def robot_update_loop(self):
        """Background robot update loop - smooth 30Hz control"""
        while self.running:
            await self.robot.update()
            await asyncio.sleep(0.033)  # 30 Hz

    async def vision_loop(self):
        cv2.namedWindow('Baymax Vision', cv2.WINDOW_NORMAL)

        import time
        fps_start = time.time()
        fps_counter = 0
        current_fps = 0

        while self.running:
            frame = self.vision.capture_frame()
            if frame is None:
                await asyncio.sleep(0.01)
                continue

            self.vision.draw_ar_overlay(
                frame,
                self.robot.get_current_angles(),
                self.last_friend,
                self.last_target
            )

            status = "LISTENING" if not self.processing else "PROCESSING"
            cv2.putText(frame, status, (10, 30),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)

            cv2.putText(frame, f"FPS: {current_fps:.0f}", (10, 60),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

            cv2.putText(frame, "Press 'q' to quit", (10, FRAME_HEIGHT - 20),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

            cv2.imshow('Baymax Vision', frame)

            if cv2.waitKey(1) & 0xFF == ord('q'):
                print("\nQuitting...")
                self.running = False
                break

            fps_counter += 1
            if time.time() - fps_start > 1.0:
                current_fps = fps_counter / (time.time() - fps_start)
                fps_counter = 0
                fps_start = time.time()

            await asyncio.sleep(0.001)

    async def wake_word_monitor_loop(self):
        """CRITICAL FIX: Monitor and auto-reset wake word after timeout"""
        import time
        while self.running:
            if self.wake_word_active:
                elapsed = time.time() - self.wake_word_timestamp
                if elapsed > 30:  # 30 second timeout
                    self.wake_word_active = False
                    print("⏰ Wake word timeout - say 'Baymax' to activate")
            await asyncio.sleep(1)

    async def input_loop(self):
        while self.running:
            voice_cmd = await asyncio.to_thread(self.audio.get_speech_command, 0.1)
            if voice_cmd:
                await self.process_command(voice_cmd)
                continue

            try:
                import select
                result = await asyncio.to_thread(select.select, [sys.stdin], [], [], 0.1)
                if result[0]:
                    text_cmd = sys.stdin.readline().strip()
                    if text_cmd:
                        if text_cmd.lower() in ['quit', 'exit', 'q']:
                            self.running = False
                            break
                        await self.process_command(text_cmd)
            except:
                await asyncio.sleep(0.1)

    async def run(self):
        """Main run loop"""
        try:
            await self.initialize()

            # Start all loops concurrently
            # Separate loops for smooth performance:
            # - vision_loop: Pure 30 FPS display (no heavy processing)
            # - detection_loop: MediaPipe detections at 10 Hz (background)
            # - robot_update_loop: Smooth robot control at 30 Hz (background)
            # - input_loop: Handle voice/text input (background)
            # - wake_word_monitor_loop: Auto-reset wake word timeout (CRITICAL FIX)
            await asyncio.gather(
                self.vision_loop(),      # Fast display loop
                self.detection_loop(),   # Detection processing
                self.robot_update_loop(), # Robot control
                self.input_loop(),       # Input handling
                self.wake_word_monitor_loop()  # Wake word timeout
            )

        except KeyboardInterrupt:
            print("\n\n⚠️ Interrupted by user")
        except Exception as e:
            print(f"\n❌ Fatal error: {e}")
            import traceback
            traceback.print_exc()
        finally:
            # Cleanup
            print("\n🧹 Shutting down systems...")
            self.vision.release()
            await self.audio.close()
            await self.robot.close()
            print("✅ Shutdown complete")


async def main():
    """Entry point"""
    baymax = Baymax()
    await baymax.run()


if __name__ == '__main__':
    print("\n🤖 Starting Baymax...")
    asyncio.run(main())
