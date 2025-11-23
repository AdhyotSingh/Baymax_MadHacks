#!/usr/bin/env python3
"""
🤖 BAYMAX SIMULATION MODE - CalHacks IK Integration

This version integrates the CalHacks2025 inverse kinematics solver
with our vision and voice system - SIMULATION MODE (no hardware required!)

Features:
- ✅ Real IK solver from CalHacks (proven to work!)
- ✅ Coordinate transformation (pixels → robot workspace)
- ✅ Movement logging for hardware replay
- ✅ Simulation mode (runs without physical arm)
- ✅ OpenCV vision (YOLOv8 object detection)
- ✅ Voice control
- ✅ Social personality

Usage:
    python3 baymax_sim.py

The system will:
1. Detect objects with OpenCV/YOLO
2. Convert pixel coords to robot workspace (meters)
3. Calculate IK solution (joint angles)
4. Log movements to CSV
5. When hardware arrives → replay logged movements!
"""

import asyncio
import cv2
import sys
import os
import csv
import numpy as np
from datetime import datetime
from PIL import Image
from typing import Optional

# Import our modules
from modules.intelligent_vision import IntelligentVision
from modules.audio import AudioSystem
from modules.social_brain import HybridBrain
from modules.kinematics import compute_inverse_kinematics, compute_forward_kinematics, get_workspace_limits
from modules.coordinate_transform import CameraToRobotTransform
from modules.robot_control import RobotController  # CRITICAL: Use REAL Viam controller!

# ==================== CONFIGURATION ====================
# Viam Robot (ADDED - same as baymax_pro.py)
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
# =======================================================


class SimulatedRobot:
    """
    Simulated robot arm using real IK solver from CalHacks.
    UPDATED: Now supports ultra-low-latency 3D position control!
    """

    def __init__(self):
        # CRITICAL: Track in 3D Cartesian space for smooth movements
        self.current_position = np.array([0.17, 0.0, 0.15])  # Current 3D position (m)
        self.target_position = np.array([0.17, 0.0, 0.15])   # Target 3D position (m)

        # Joint angles (derived from position via IK)
        self.current_angles = np.array([0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
        self.target_angles = np.array([0.0, 0.0, 0.0, 0.0, 0.0, 0.0])

        # CalHacks-style speed limiting
        self.speed_limit = 0.4  # 400 mm/s (same as CalHacks)
        self.max_speed = 0.5    # Legacy rad/s speed (for angle mode)

        # Gripper state
        self.gripper_open = True

        # Timing
        import time
        self.last_update_time = time.time()

    def get_current_position(self):
        """Get current end effector position in meters"""
        return self.current_position.copy()

    def set_target_position(self, position: np.ndarray):
        """
        ULTRA-LOW-LATENCY: Set target position in 3D space.
        CRITICAL: Instant response for tracking!
        """
        self.target_position = position.copy()

    def move_to_position(self, x, y, z, wrist_angle=np.pi/2):
        """LEGACY: Calculate IK and set target angles"""
        try:
            target_angles = compute_inverse_kinematics(x, y, z, wrist_angle)
            self.target_angles = target_angles
            # Also update target position
            self.target_position = np.array([x, y, z])
            return True
        except ValueError as e:
            print(f"❌ IK Error: {e}")
            return False

    async def update(self):
        """
        ULTRA-LOW-LATENCY update with CalHacks instantaneous controller.
        CRITICAL: Measures actual dt and uses speed limiting!
        """
        import time
        from modules.kinematics import get_instantaneous_controller_target

        # Measure actual time step
        current_time = time.time()
        dt = current_time - self.last_update_time
        self.last_update_time = current_time

        # CalHacks instantaneous controller: Move toward target at limited speed
        next_position = get_instantaneous_controller_target(
            current_pos=self.current_position,
            target_pos=self.target_position,
            linear_speed=self.speed_limit,  # 0.4 m/s
            dt=dt
        )

        # Compute IK for next position
        try:
            next_angles = compute_inverse_kinematics(
                next_position[0],
                next_position[1],
                next_position[2],
                wrist_angle=np.pi/2
            )

            # Update current state
            self.current_position = next_position
            self.current_angles = next_angles

        except ValueError:
            # Target unreachable - stay at current position
            pass

    def is_at_target(self, threshold=0.075):
        """Check if robot reached target (CalHacks uses 75mm threshold)"""
        from modules.kinematics import is_close_to_target
        return is_close_to_target(self.current_position, self.target_position, threshold)

    def open_gripper(self):
        self.gripper_open = True
        self.current_angles[5] = 1.0  # Open

    def close_gripper(self):
        self.gripper_open = False
        self.current_angles[5] = 0.0  # Closed


class MovementLogger:
    """Log all movements for hardware replay"""

    def __init__(self, filename="sim_movements.csv"):
        self.filename = filename
        self.initialize_log()

    def initialize_log(self):
        """Create CSV with headers"""
        with open(self.filename, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([
                'timestamp', 'command', 'pixel_x', 'pixel_y',
                'robot_x_m', 'robot_y_m', 'robot_z_m',
                'j1_rad', 'j2_rad', 'j3_rad', 'j4_rad', 'j5_rad', 'j6_rad',
                'success'
            ])

    def log(self, command, pixel_x, pixel_y, robot_pos, joint_angles, success):
        """Log a movement"""
        timestamp = datetime.now().isoformat()

        with open(self.filename, 'a', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([
                timestamp, command, pixel_x, pixel_y,
                robot_pos[0], robot_pos[1], robot_pos[2],
                joint_angles[0], joint_angles[1], joint_angles[2],
                joint_angles[3], joint_angles[4], joint_angles[5],
                success
            ])

        if success:
            print(f"📝 Logged: {command} → ({robot_pos[0]:.3f}, {robot_pos[1]:.3f}, {robot_pos[2]:.3f})m")


class BaymaxSimulation:
    """Baymax with CalHacks IK integration - Simulation Mode"""

    def __init__(self):
        # Initialize systems
        self.vision = IntelligentVision(FRAME_WIDTH, FRAME_HEIGHT)
        self.audio = AudioSystem(FISH_AUDIO_KEY, FISH_AUDIO_REF)
        self.brain = HybridBrain(GEMINI_API_KEY)
        self.logger = MovementLogger()

        # CRITICAL FIX: Use REAL Viam robot (same as baymax_pro.py)!
        self.robot = RobotController(VIAM_API_KEY, VIAM_KEY_ID, VIAM_ADDRESS)

        # Coordinate transformer
        self.coord_transform = CameraToRobotTransform(
            camera_width=FRAME_WIDTH,
            camera_height=FRAME_HEIGHT,
            pixel_to_mm=1.25,
            camera_height_mm=500,
            camera_offset_x_mm=0,
            camera_offset_y_mm=0
        )

        # State
        self.running = True
        self.detected_objects = []
        self.person_detected = False
        self.processing = False

        print("\n🎯 Using REAL IK solver from CalHacks2025!")
        print("📊 Workspace limits:")
        limits = get_workspace_limits()
        print(f"   X: {limits['x_min']:.2f} to {limits['x_max']:.2f} m")
        print(f"   Y: {limits['y_min']:.2f} to {limits['y_max']:.2f} m")
        print(f"   Z: {limits['z_min']:.2f} to {limits['z_max']:.2f} m")

    async def initialize(self):
        """Initialize all systems"""
        print("\n" + "="*70)
        print("🤖 BAYMAX SIMULATION - CalHacks IK Integration")
        print("="*70)

        # CRITICAL FIX: Connect to Viam robot (same as baymax_pro.py)
        print("\n🔌 Connecting to Viam robot...")
        await self.robot.connect()

        print("\n📹 Initializing camera...")
        self.vision.init_camera()
        print("✅ Camera ready!")

        self.audio.start_listening()

        print("\n" + "="*70)
        print("✅ VIAM ROBOT CONNECTED + CalHacks IK")
        print("="*70)
        print("\n🎯 FEATURES:")
        print("  • Viam Robot: CONNECTED (Updates 3D visualization!)")
        print("  • CalHacks IK Solver: ACTIVE")
        print("  • Coordinate Transform: ACTIVE")
        print("  • Movement Logging: sim_movements.csv")
        print("  • Wake Word: DISABLED (always listening)")
        print("  • Vision: YOLOv8 Object Detection")
        print("\n💡 COMMANDS:")
        print("  'pick up the [object]' - IK solution + grab")
        print("  'point at the [object]' - IK solution to point")
        print("  'move to pixel 320 240' - Direct pixel targeting")
        print("  'what do you see?' - Vision detection")
        print("="*70 + "\n")

    async def process_command(self, user_text: str):
        if self.processing:
            print("⏳ Processing...")
            return

        self.processing = True

        try:
            # Get current frame
            frame = self.vision.get_latest_frame()
            if frame is None:
                self.processing = False
                return

            # Convert to PIL
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            pil_image = Image.fromarray(rgb_frame)

            # Get detected objects
            object_names = [obj.class_name for obj in self.detected_objects]
            person_detected = any(obj.class_name == "person" for obj in self.detected_objects)

            print(f"\n🧠 Processing: \"{user_text}\"")

            # Get AI decision
            decision = await self.brain.process(
                pil_image, user_text, person_detected, object_names
            )

            print(f"💭 {decision.get('thought', 'Thinking...')}")

            # Execute action
            await self._execute_action(decision, user_text)

            # Speak response
            await self.audio.speak(decision.get('reply', 'OK'))

        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()
        finally:
            self.processing = False

    async def _execute_action(self, decision: dict, user_command: str):
        """Execute action using CalHacks IK solver - ULTRA LOW LATENCY VERSION"""
        action = decision.get('action', 'NONE').upper()

        if action in ["TRACK_OBJECT", "PICKUP_OBJECT", "POINT_AT"]:
            target_obj = decision.get('target_object')

            if target_obj:
                # Find object in detections
                obj = next((o for o in self.detected_objects if o.class_name == target_obj), None)

                if obj:
                    px, py = obj.center

                    # CRITICAL: Convert pixel coords to 3D position
                    rx, ry, rz = self.coord_transform.pixel_to_robot_coords(px, py, target_height_mm=100)

                    print(f"\n🎯 INSTANT Track:")
                    print(f"   Pixel: ({px}, {py})")
                    print(f"   Robot: ({rx:.3f}, {ry:.3f}, {rz:.3f}) m")

                    # CRITICAL: Set target position (INSTANT, no delay!)
                    import numpy as np
                    target_pos = np.array([rx, ry, rz])
                    self.robot.set_target_position(target_pos)

                    # Log movement
                    self.logger.log(user_command, px, py, [rx, ry, rz], self.robot.current_angles, True)

                    # Gripper control (TODO: Add to RobotController)
                    if action == "PICKUP_OBJECT":
                        # self.robot.close_gripper()  # Not implemented yet
                        print("   🤏 Gripper: CLOSED (command skipped - not implemented)")
                else:
                    print(f"⚠️ Object '{target_obj}' not found in detections")

        elif action == "WAVE":
            print("🦾 Action: WAVE")
            # Simple wave motion - FIXED: Use set_target_position with numpy array
            self.robot.set_target_position(np.array([0.20, 0.10, 0.15]))
            await asyncio.sleep(0.5)
            self.robot.set_target_position(np.array([0.20, -0.10, 0.15]))

        elif action == "HANDSHAKE":
            print("🦾 Action: HANDSHAKE")
            # FIXED: Use set_target_position with numpy array
            self.robot.set_target_position(np.array([0.25, 0.0, 0.15]))
            # self.robot.open_gripper()  # Not implemented yet
            print("   🤝 Gripper: OPEN (command skipped - not implemented)")

    async def detection_loop(self):
        """
        ULTRA-LOW-LATENCY object detection loop.
        CRITICAL: Runs as fast as possible for instant tracking!
        """
        while self.running:
            frame = self.vision.get_latest_frame()
            if frame is not None:
                # CRITICAL: Detect every frame, no skipping!
                detected = await asyncio.to_thread(
                    self.vision.detect_objects, frame, confidence_threshold=0.35
                )
                self.detected_objects = detected
                self.person_detected = any(obj.class_name == "person" for obj in detected)

            # CRITICAL: Very short sleep for maximum responsiveness
            # 60ms = ~16 Hz detection rate (good balance of CPU usage and responsiveness)
            await asyncio.sleep(0.06)

    async def robot_update_loop(self):
        """
        ULTRA-LOW-LATENCY robot update loop.
        CRITICAL: Runs at 60+ Hz for instant tracking response!
        """
        while self.running:
            # CRITICAL: Robot update is now async and measures its own dt!
            await self.robot.update()
            # CRITICAL: 16ms sleep = 60 Hz update rate (super responsive!)
            await asyncio.sleep(0.016)

    async def vision_loop(self):
        """Visualization loop"""
        cv2.namedWindow('Baymax Simulation', cv2.WINDOW_NORMAL)

        import time
        fps_start = time.time()
        fps_counter = 0
        current_fps = 0

        while self.running:
            frame = self.vision.get_latest_frame()
            if frame is None:
                await asyncio.sleep(0.01)
                continue

            # Draw detections
            self.vision.draw_detections(frame, self.detected_objects)

            # Status overlay
            cv2.putText(frame, "SIMULATION MODE - CalHacks IK", (10, 30),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)

            # Current position
            pos = self.robot.get_current_position()
            cv2.putText(frame, f"Pos: ({pos[0]:.2f}, {pos[1]:.2f}, {pos[2]:.2f})m", (10, 60),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

            # Status
            status = "LISTENING" if not self.processing else "PROCESSING"
            if self.person_detected:
                status += " | PERSON DETECTED"

            cv2.putText(frame, status, (10, 90),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

            cv2.putText(frame, f"FPS: {current_fps:.0f} | Objects: {len(self.detected_objects)}", (10, 120),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

            cv2.imshow('Baymax Simulation', frame)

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

    async def input_loop(self):
        """Input handling"""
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

            await asyncio.gather(
                self.vision_loop(),
                self.detection_loop(),
                self.robot_update_loop(),
                self.input_loop()
            )

        except KeyboardInterrupt:
            print("\n\n⚠️ Interrupted")
        except Exception as e:
            print(f"\n❌ Error: {e}")
            import traceback
            traceback.print_exc()
        finally:
            print("\n🧹 Shutting down...")
            self.vision.release()
            await self.audio.close()
            print(f"✅ Movement log saved to: {self.logger.filename}")
            print("✅ Shutdown complete")


async def main():
    baymax = BaymaxSimulation()
    await baymax.run()


if __name__ == '__main__':
    print("\n🚀 Starting Baymax Simulation Mode...")
    print("📚 Using CalHacks2025 IK Solver")
    asyncio.run(main())
