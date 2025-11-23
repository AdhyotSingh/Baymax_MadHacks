#!/usr/bin/env python3

import asyncio
import numpy as np
from typing import List, Tuple, Dict
import time

class RobotGestures:
    """
    Hardcoded gesture library for impressive hackathon demo
    Each gesture is a sequence of (x, y, z, duration) positions
    """

    def __init__(self):
        self.gestures = {
            'wave': self.wave_gesture,
            'fist_bump': self.fist_bump_gesture,
            'nod': self.nod_gesture,
            'dance': self.dance_gesture,
            'point': self.point_gesture,
            'thinking': self.thinking_gesture,
            'celebrate': self.celebrate_gesture,
            'shake_hands': self.shake_hands_gesture,
            'thumbs_up': self.thumbs_up_gesture,
            'excited': self.excited_gesture,
        }

    def wave_gesture(self) -> List[Tuple[int, int, int, float]]:
        """Wave hello - side to side motion - FLAT EXTENDED POSITION"""
        return [
            (220, 0, 25, 0.5),
            (220, -120, 25, 0.3),
            (220, 120, 25, 0.3),
            (220, -120, 25, 0.3),
            (220, 120, 25, 0.3),
            (220, 0, 25, 0.5),
        ]

    def fist_bump_gesture(self) -> List[Tuple[int, int, int, float]]:
        """Fist bump - forward punch motion"""
        return [
            (180, 0, 120, 0.5),
            (250, 0, 120, 0.4),
            (180, 0, 120, 0.4),
            (250, 0, 120, 0.3),
            (180, 0, 120, 0.5),
        ]

    def nod_gesture(self) -> List[Tuple[int, int, int, float]]:
        """Nod yes - up and down motion"""
        return [
            (200, 0, 150, 0.3),
            (200, 0, 100, 0.3),
            (200, 0, 150, 0.3),
            (200, 0, 100, 0.3),
            (200, 0, 150, 0.3),
        ]

    def dance_gesture(self) -> List[Tuple[int, int, int, float]]:
        """Dance - complex multi-axis motion"""
        return [
            (200, -100, 150, 0.3),
            (200, 100, 120, 0.3),
            (180, -100, 150, 0.3),
            (220, 100, 120, 0.3),
            (200, -100, 150, 0.3),
            (200, 100, 120, 0.3),
            (200, 0, 150, 0.5),
        ]

    def point_gesture(self) -> List[Tuple[int, int, int, float]]:
        """Point at something - forward extended"""
        return [
            (200, 0, 150, 0.5),
            (270, 0, 150, 0.6),
            (270, 0, 150, 1.0),
            (200, 0, 150, 0.6),
        ]

    def thinking_gesture(self) -> List[Tuple[int, int, int, float]]:
        """Thinking pose - modified for flat position"""
        return [
            (220, 0, 25, 0.5),
            (200, -60, 40, 0.8),
            (200, -60, 40, 1.0),
            (220, 0, 25, 0.6),
        ]

    def celebrate_gesture(self) -> List[Tuple[int, int, int, float]]:
        """Celebration - jumping motion"""
        return [
            (200, 0, 100, 0.2),
            (200, 0, 180, 0.2),
            (200, 0, 100, 0.2),
            (200, 0, 180, 0.2),
            (200, 0, 100, 0.2),
            (200, 0, 180, 0.2),
            (200, 0, 150, 0.3),
        ]

    def shake_hands_gesture(self) -> List[Tuple[int, int, int, float]]:
        """Handshake - forward reach and shake"""
        return [
            (200, 0, 150, 0.5),
            (250, 50, 120, 0.6),
            (250, 70, 120, 0.2),
            (250, 30, 120, 0.2),
            (250, 70, 120, 0.2),
            (250, 30, 120, 0.2),
            (200, 0, 150, 0.6),
        ]

    def thumbs_up_gesture(self) -> List[Tuple[int, int, int, float]]:
        """Thumbs up - raised position"""
        return [
            (200, 0, 150, 0.5),
            (200, 0, 180, 0.5),
            (200, 0, 180, 1.0),
            (200, 0, 150, 0.5),
        ]

    def excited_gesture(self) -> List[Tuple[int, int, int, float]]:
        """Excited shaking - rapid movements"""
        return [
            (200, -50, 150, 0.15),
            (200, 50, 150, 0.15),
            (200, -50, 140, 0.15),
            (200, 50, 160, 0.15),
            (200, -50, 150, 0.15),
            (200, 50, 150, 0.15),
            (200, 0, 150, 0.3),
        ]

    def get_gesture(self, name: str) -> List[Tuple[int, int, int, float]]:
        """Get gesture sequence by name"""
        gesture_func = self.gestures.get(name.lower())
        if gesture_func:
            return gesture_func()
        return [(200, 0, 150, 0.5)]

    def list_gestures(self) -> List[str]:
        """Get list of available gestures"""
        return list(self.gestures.keys())


class GestureController:
    """
    Controls robot to execute gesture sequences
    """

    def __init__(self, robot_remote):
        self.remote = robot_remote
        self.gesture_lib = RobotGestures()
        self.is_executing = False
        self.current_gesture = None

    async def execute_gesture(self, gesture_name: str, speed_multiplier: float = 1.0):
        """
        Execute a gesture sequence with optional speed control

        Args:
            gesture_name: Name of gesture to execute
            speed_multiplier: Speed multiplier (1.0 = normal, 2.0 = 2x speed)
        """
        if self.is_executing:
            print(f"⚠️ Gesture already executing, skipping {gesture_name}")
            return

        gesture_sequence = self.gesture_lib.get_gesture(gesture_name)
        if not gesture_sequence:
            print(f"❌ Unknown gesture: {gesture_name}")
            return

        self.is_executing = True
        self.current_gesture = gesture_name

        print(f"🎭 Executing gesture: {gesture_name}")

        for i, (x, y, z, duration) in enumerate(gesture_sequence):
            print(f"  Step {i+1}/{len(gesture_sequence)}: ({x}, {y}, {z})")

            self.remote.move_to_position(x, y, z, force=True)

            adjusted_duration = duration / speed_multiplier
            await asyncio.sleep(adjusted_duration)

        self.is_executing = False
        self.current_gesture = None

        print(f"✅ Gesture complete: {gesture_name}")

    async def execute_gesture_with_audio(self, gesture_name: str, audio_text: str, audio_system):
        """
        Execute gesture synchronized with audio

        Args:
            gesture_name: Name of gesture
            audio_text: Text to speak
            audio_system: AudioSystem instance
        """
        print(f"🎭 Executing {gesture_name} with audio: '{audio_text}'")

        audio_task = asyncio.create_task(audio_system.speak(audio_text))
        gesture_task = asyncio.create_task(self.execute_gesture(gesture_name))

        await asyncio.gather(audio_task, gesture_task)

        print(f"✅ Gesture + audio complete")

    def stop_gesture(self):
        """Stop current gesture execution"""
        self.is_executing = False
        print(f"⏹️ Stopped gesture: {self.current_gesture}")

    def list_available_gestures(self) -> List[str]:
        """Get list of available gestures"""
        return self.gesture_lib.list_gestures()
