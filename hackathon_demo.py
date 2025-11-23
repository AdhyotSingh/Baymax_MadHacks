#!/usr/bin/env python3

import asyncio
import cv2
import numpy as np
import socket
import json
import time
import os
import sys
from typing import Optional, Tuple
from PIL import Image
from collections import deque
import io

sys.path.append('/Users/revanshphull/spoovis')
from modules.intelligent_vision import IntelligentVision
from modules.audio import AudioSystem
from modules.demo_brain import DemoBrain
from modules.gestures import GestureController

PI_IP = "10.141.54.76"
PI_PORT = 5005

GEMINI_API_KEY = "AIzaSyA0n2m803EBkU9noFB58MITbo8zYIHPfz8"
FISH_KEY = os.getenv('FISH_AUDIO_API_KEY', '8e0b7ada0d4e457e9a00a3e7d6e595ca')
FISH_REF = os.getenv('FISH_AUDIO_REF_ID', 'b545c585f631496c914815291da4e893')

FRAME_WIDTH = 1920
FRAME_HEIGHT = 1080

ROBOT_X_MIN, ROBOT_X_MAX = 120, 280
ROBOT_Y_MIN, ROBOT_Y_MAX = -150, 150
ROBOT_Z_TRACK = 150
ROBOT_Z_GRAB = 20

GREEN_HSV_LOWER = np.array([35, 50, 50])
GREEN_HSV_UPPER = np.array([85, 255, 255])

BLUE_HSV_LOWER = np.array([90, 80, 80])
BLUE_HSV_UPPER = np.array([140, 255, 255])

MIN_OBJECT_AREA = 500

class RobotRemote:
    def __init__(self, pi_ip: str, pi_port: int):
        self.pi_ip = pi_ip
        self.pi_port = pi_port
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.settimeout(0.1)
        self.last_robot_pos = None
        self.commands_sent = 0

    def send_command(self, command: dict):
        try:
            message = json.dumps(command).encode('utf-8')
            self.sock.sendto(message, (self.pi_ip, self.pi_port))
            self.commands_sent += 1
        except Exception as e:
            print(f"❌ Command error: {e}")

    def move_to_position(self, x: int, y: int, z: int, force: bool = False):
        self.move(x, y, z)
        self.last_robot_pos = (x, y, z)
        return (x, y, z), True, "", True

    def move(self, x: float, y: float, z: float):
        self.send_command({"cmd": "MOVE", "x": x, "y": y, "z": z})

    async def grab(self):
        self.send_command({"cmd": "GRAB"})
        await asyncio.sleep(1.5)

    async def release(self):
        self.send_command({"cmd": "RELEASE"})
        await asyncio.sleep(1.0)

    def wake(self):
        self.send_command({"cmd": "WAKE"})

class HackathonDemo:
    """
    ULTIMATE HACKATHON DEMO
    - Voice commands with Gemini
    - Hardcoded gestures (wave, fist bump, dance, etc.)
    - Green/blue object tracking
    - Person tracking with MediaPipe
    - Audio-synced animations
    """

    def __init__(self):
        print("\n" + "="*80)
        print("🎉 HACKATHON DEMO - BAYMAX INTERACTIVE ROBOT 🎉")
        print("="*80)

        self.remote = RobotRemote(PI_IP, PI_PORT)

        print("\n🎥 Initializing HIGH-RES vision (1920x1080 + MediaPipe)...")
        self.vision = IntelligentVision(
            frame_width=FRAME_WIDTH,
            frame_height=FRAME_HEIGHT,
            use_mediapipe=True,
            flip_camera=True
        )
        self.vision.init_camera(0)

        print("🧠 Initializing Gemini AI Brain...")
        self.brain = DemoBrain(GEMINI_API_KEY)

        print("🎭 Initializing Gesture Controller...")
        self.gesture_controller = GestureController(self.remote)

        print("🔊 Initializing Audio System...")
        self.audio = AudioSystem(FISH_KEY, FISH_REF)

        self.running = True
        self.mode = 'IDLE'
        self.frame_count = 0
        self.start_time = time.time()

        self.green_obj = None
        self.blue_obj = None
        self.person_pos = None

        self.voice_input_mode = False
        self.current_voice_text = ""

        self.conversation_mode = False
        self.holding_object = None
        self.last_response_time = 0
        self.processing_command = False

        print("\n✅ DEMO READY!")
        print("\n📋 DEMO CONTROLS:")
        print("   SPACE - Toggle conversation mode (voice control)")
        print("   1 - Wave gesture")
        print("   2 - Fist bump gesture")
        print("   3 - Dance gesture")
        print("   4 - Nod gesture")
        print("   5 - Celebrate gesture")
        print("   g - Grab green object")
        print("   b - Grab blue object")
        print("   r - Release object")
        print("   t - Track person")
        print("   w - Wake/Home robot")
        print("   q - Quit")
        print("="*80 + "\n")

    def find_colored_object(self, frame: np.ndarray, hsv_lower, hsv_upper, color_name: str, draw_color) -> Optional[Tuple[int, int]]:
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, hsv_lower, hsv_upper)

        kernel = np.ones((5, 5), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        if contours:
            largest = max(contours, key=cv2.contourArea)
            area = cv2.contourArea(largest)

            if area > MIN_OBJECT_AREA:
                M = cv2.moments(largest)
                if M["m00"] != 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])

                    cv2.drawContours(frame, [largest], -1, draw_color, 3)
                    cv2.circle(frame, (cx, cy), 12, draw_color, -1)
                    cv2.circle(frame, (cx, cy), 18, (255, 255, 255), 2)

                    cv2.putText(frame, f"{color_name.upper()}", (cx + 25, cy - 25),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.8, draw_color, 2)

                    return (cx, cy)

        return None

    def pixel_to_robot(self, px: int, py: int, z: int = ROBOT_Z_TRACK) -> Tuple[int, int, int]:
        robot_y = int(np.interp(px, [0, FRAME_WIDTH], [ROBOT_Y_MAX, ROBOT_Y_MIN]))
        robot_x = int(np.interp(py, [0, FRAME_HEIGHT], [ROBOT_X_MAX, ROBOT_X_MIN]))
        return (robot_x, robot_y, z)

    async def grab_object(self, pixel_pos: Tuple[int, int], color: str, speak: bool = True):
        print(f"\n🎯 Grabbing {color} object...")

        if speak:
            await self.audio.speak(f"Grabbing {color} object")

        px, py = pixel_pos
        x, y, _ = self.pixel_to_robot(px, py, ROBOT_Z_TRACK)

        self.remote.move_to_position(x, y, 100, force=True)
        await asyncio.sleep(0.8)

        self.remote.move_to_position(x, y, ROBOT_Z_GRAB, force=True)
        await asyncio.sleep(0.8)

        await self.remote.grab()

        self.remote.move_to_position(x, y, ROBOT_Z_TRACK, force=True)
        await asyncio.sleep(0.5)

        self.holding_object = color

        if speak:
            await self.audio.speak(f"Got it!")

        print(f"✅ {color} object grabbed!")

    async def release_object(self, speak: bool = True):
        if not self.holding_object:
            print("⚠️ Not holding anything")
            return

        print(f"\n👋 Releasing {self.holding_object} object...")

        if speak:
            await self.audio.speak("Releasing")

        await self.remote.release()

        if self.remote.last_robot_pos:
            x, y, _ = self.remote.last_robot_pos
            self.remote.move_to_position(x, y, ROBOT_Z_TRACK, force=True)
            await asyncio.sleep(0.3)

        self.holding_object = None
        print(f"✅ Object released!")

    async def track_person_continuous(self):
        if not self.person_pos:
            return

        px, py = self.person_pos
        x, y, z = self.pixel_to_robot(px, py, ROBOT_Z_TRACK)

        self.remote.move_to_position(x, y, z, force=True)

    async def process_voice_command(self, text: str, frame: np.ndarray):
        if self.processing_command:
            return

        self.processing_command = True

        try:
            print(f"\n🎤 '{text}'")

            quick = self.brain.parse_quick_command(text)

            if quick:
                print(f"⚡ Quick response")
                decision = quick
            else:
                print(f"🧠 Gemini processing...")
                try:
                    pil_image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                    pil_image = pil_image.resize((640, 480))

                    decision = await self.brain.process_voice_command(
                        text,
                        pil_image,
                        green_detected=self.green_obj is not None,
                        blue_detected=self.blue_obj is not None,
                        person_detected=self.person_pos is not None
                    )
                except Exception as e:
                    print(f"⚠️ Vision processing failed, using text-only: {e}")
                    decision = await self.brain.process_voice_command(
                        text,
                        image=None,
                        green_detected=self.green_obj is not None,
                        blue_detected=self.blue_obj is not None,
                        person_detected=self.person_pos is not None
                    )

            print(f"📋 {decision}")

            gesture = decision.get('gesture')
            speech = decision.get('speech', 'Understood')
            action = decision.get('action', 'none')

            if gesture and action in ['grab_green', 'grab_blue']:
                await self.audio.speak(speech)
            elif gesture:
                await self.gesture_controller.execute_gesture_with_audio(
                    gesture, speech, self.audio
                )
            else:
                await self.audio.speak(speech)

            if action == 'grab_green' and self.green_obj:
                await self.grab_object(self.green_obj, 'green', speak=False)
            elif action == 'grab_blue' and self.blue_obj:
                await self.grab_object(self.blue_obj, 'blue', speak=False)
            elif action == 'release':
                await self.release_object(speak=False)
            elif action == 'track_person' and self.person_pos:
                self.mode = 'TRACK_PERSON'
                print("👤 Tracking person")

            self.last_response_time = time.time()

        finally:
            self.processing_command = False

    async def main_loop(self):
        print("\n🎤 Starting voice recognition...")
        self.audio.start_listening()

        while self.running:
            frame = self.vision.get_latest_frame()
            if frame is None:
                await asyncio.sleep(0.01)
                continue

            self.frame_count += 1
            display_frame = frame.copy()

            if self.conversation_mode and not self.processing_command:
                voice_text = self.audio.get_speech_command(timeout=0.01)
                if voice_text:
                    await self.process_voice_command(voice_text, display_frame)

            self.green_obj = self.find_colored_object(
                display_frame, GREEN_HSV_LOWER, GREEN_HSV_UPPER,
                "green", (0, 255, 0)
            )

            self.blue_obj = self.find_colored_object(
                display_frame, BLUE_HSV_LOWER, BLUE_HSV_UPPER,
                "blue", (255, 0, 0)
            )

            self.person_pos = self.vision.detect_person_with_mediapipe(display_frame)

            if self.mode == 'TRACK_PERSON' and self.person_pos:
                await self.track_person_continuous()

            h, w = display_frame.shape[:2]
            cv2.line(display_frame, (w//2, 0), (w//2, h), (128, 128, 128), 1)
            cv2.line(display_frame, (0, h//2), (w, h//2), (128, 128, 128), 1)

            y_offset = 40
            box_height = 350 if self.conversation_mode else 300
            cv2.rectangle(display_frame, (10, 10), (500, box_height), (0, 0, 0), -1)

            border_color = (0, 255, 0) if self.conversation_mode else (0, 255, 255)
            cv2.rectangle(display_frame, (10, 10), (500, box_height), border_color, 3)

            cv2.putText(display_frame, "HACKATHON DEMO", (20, y_offset),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, border_color, 2)
            y_offset += 40

            conv_status = "LISTENING" if self.conversation_mode else "MANUAL"
            conv_color = (0, 255, 0) if self.conversation_mode else (128, 128, 128)
            cv2.putText(display_frame, f"Voice: {conv_status}", (20, y_offset),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, conv_color, 2)
            y_offset += 35

            cv2.putText(display_frame, f"Mode: {self.mode}", (20, y_offset),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
            y_offset += 30

            if self.holding_object:
                cv2.putText(display_frame, f"Holding: {self.holding_object.upper()}", (20, y_offset),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
                y_offset += 30

            green_status = "DETECTED" if self.green_obj else "NOT FOUND"
            green_color = (0, 255, 0) if self.green_obj else (128, 128, 128)
            cv2.putText(display_frame, f"Green: {green_status}", (20, y_offset),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, green_color, 1)
            y_offset += 30

            blue_status = "DETECTED" if self.blue_obj else "NOT FOUND"
            blue_color = (255, 128, 0) if self.blue_obj else (128, 128, 128)
            cv2.putText(display_frame, f"Blue: {blue_status}", (20, y_offset),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, blue_color, 1)
            y_offset += 30

            person_status = "DETECTED" if self.person_pos else "NOT FOUND"
            person_color = (0, 255, 255) if self.person_pos else (128, 128, 128)
            cv2.putText(display_frame, f"Person: {person_status}", (20, y_offset),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, person_color, 1)
            y_offset += 40

            gesture_list = ", ".join(self.gesture_controller.list_available_gestures()[:5])
            cv2.putText(display_frame, f"Gestures: {gesture_list}...", (20, y_offset),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)

            if self.voice_input_mode:
                cv2.rectangle(display_frame, (10, h-100), (w-10, h-10), (0, 255, 0), 3)
                cv2.putText(display_frame, "VOICE INPUT MODE - Type and press ENTER",
                           (20, h-70), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
                cv2.putText(display_frame, f"> {self.current_voice_text}",
                           (20, h-30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)

            cv2.imshow("🎉 HACKATHON DEMO - Press Q to quit", display_frame)

            key = cv2.waitKey(1) & 0xFF

            if key == ord('q'):
                self.running = False
            elif key == ord(' '):
                self.conversation_mode = not self.conversation_mode
                status = "ENABLED" if self.conversation_mode else "DISABLED"
                print(f"\n🎤 Conversation mode: {status}")
                if self.conversation_mode:
                    print("   Just speak naturally - I'm listening!")
                await self.audio.speak("Ready" if self.conversation_mode else "Paused")
            elif key == ord('v'):
                self.voice_input_mode = not self.voice_input_mode
                self.current_voice_text = ""
                print("\n⌨️ Manual text input:", "ON" if self.voice_input_mode else "OFF")
            elif self.voice_input_mode:
                if key == 13:
                    if self.current_voice_text:
                        await self.process_voice_command(self.current_voice_text, display_frame)
                        self.current_voice_text = ""
                        self.voice_input_mode = False
                elif key == 8:
                    self.current_voice_text = self.current_voice_text[:-1]
                elif 32 <= key <= 126:
                    self.current_voice_text += chr(key)
            elif key == ord('1'):
                await self.gesture_controller.execute_gesture_with_audio('wave', 'Hello!', self.audio)
            elif key == ord('2'):
                await self.gesture_controller.execute_gesture_with_audio('fist_bump', 'Boom!', self.audio)
            elif key == ord('3'):
                await self.gesture_controller.execute_gesture_with_audio('dance', 'Check this out!', self.audio)
            elif key == ord('4'):
                await self.gesture_controller.execute_gesture_with_audio('nod', 'Yes!', self.audio)
            elif key == ord('5'):
                await self.gesture_controller.execute_gesture_with_audio('celebrate', 'Woohoo!', self.audio)
            elif key == ord('g'):
                if self.green_obj:
                    await self.grab_object(self.green_obj, 'green')
            elif key == ord('b'):
                if self.blue_obj:
                    await self.grab_object(self.blue_obj, 'blue')
            elif key == ord('r'):
                await self.release_object()
            elif key == ord('t'):
                self.mode = 'TRACK_PERSON'
                await self.audio.speak('Tracking you!')
            elif key == ord('w'):
                self.remote.wake()
                self.mode = 'IDLE'
                await self.audio.speak('Homing')

            await asyncio.sleep(0.001)

        self.cleanup()

    def cleanup(self):
        print("\n🛑 Stopping voice recognition...")
        self.audio.stop_listening()

        print("\n" + "="*80)
        print("📊 DEMO SUMMARY")
        print("="*80)

        elapsed = time.time() - self.start_time
        fps = self.frame_count / elapsed if elapsed > 0 else 0

        print(f"Duration: {elapsed:.1f}s")
        print(f"Frames: {self.frame_count}")
        print(f"FPS: {fps:.1f}")
        print(f"Commands sent: {self.remote.commands_sent}")

        print("\n✅ Demo complete!")
        print("="*80 + "\n")

        self.vision.release()
        cv2.destroyAllWindows()

async def main():
    demo = HackathonDemo()
    try:
        await demo.main_loop()
    except KeyboardInterrupt:
        print("\n⚠️ Interrupted")
    finally:
        demo.cleanup()

if __name__ == "__main__":
    print("🚀 Starting Hackathon Demo...")
    print("Make sure Pi server is running!")
    time.sleep(2)
    asyncio.run(main())
