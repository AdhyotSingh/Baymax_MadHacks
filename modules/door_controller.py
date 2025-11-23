#!/usr/bin/env python3
"""
Door Controller - Simulates smart door lock/unlock
For the locked-out demo scenario
"""

import asyncio
import time
from typing import Callable, Optional
import random


class DoorController:
    """
    Simulates a smart door with gesture-based unlock
    """

    def __init__(self):
        self.is_locked = True
        self.unlock_triggered = False
        self.last_unlock_time = 0

        # Visual states for display
        self.door_state = "LOCKED"
        self.unlock_progress = 0
        self.wave_detected_count = 0

        print("🚪 Door Controller initialized (LOCKED)")

    def is_door_locked(self) -> bool:
        """Check if door is currently locked"""
        return self.is_locked

    async def unlock_with_gesture(self, gesture_detected: bool) -> bool:
        """
        Attempt to unlock door when gesture is detected

        Args:
            gesture_detected: True if wave gesture was detected

        Returns:
            True if door was unlocked, False otherwise
        """
        if not gesture_detected:
            return False

        if not self.is_locked:
            print("⚠️ Door already unlocked!")
            return False

        self.wave_detected_count += 1
        print(f"🤚 Wave detected! (#{self.wave_detected_count})")

        # Unlock sequence with visual feedback
        print("🔓 Unlocking door...")
        self.door_state = "UNLOCKING"

        # Simulate unlock delay with progress
        for progress in range(0, 101, 20):
            self.unlock_progress = progress
            await asyncio.sleep(0.2)

        self.is_locked = False
        self.unlock_triggered = True
        self.last_unlock_time = time.time()
        self.door_state = "UNLOCKED"
        self.unlock_progress = 100

        print("✅ DOOR UNLOCKED!")
        return True

    async def lock_door(self):
        """Lock the door (for testing/reset)"""
        if self.is_locked:
            print("⚠️ Door already locked!")
            return

        print("🔒 Locking door...")
        self.door_state = "LOCKING"

        for progress in range(100, -1, -20):
            self.unlock_progress = progress
            await asyncio.sleep(0.2)

        self.is_locked = True
        self.unlock_triggered = False
        self.door_state = "LOCKED"
        self.unlock_progress = 0

        print("✅ DOOR LOCKED!")

    def get_status(self) -> dict:
        """Get current door status"""
        return {
            'locked': self.is_locked,
            'state': self.door_state,
            'progress': self.unlock_progress,
            'wave_count': self.wave_detected_count,
            'last_unlock': self.last_unlock_time
        }

    def reset(self):
        """Reset door to locked state"""
        self.is_locked = True
        self.unlock_triggered = False
        self.door_state = "LOCKED"
        self.unlock_progress = 0
        self.wave_detected_count = 0
        print("🔄 Door reset to LOCKED state")


class VideoCallSimulator:
    """
    Simulates a FaceTime/video call experience
    Shows "incoming call" UI and connects to Baymax
    """

    def __init__(self):
        self.call_active = False
        self.call_start_time = 0
        self.call_state = "IDLE"  # IDLE, RINGING, CONNECTED, ENDED

        print("📞 Video Call Simulator initialized")

    async def start_incoming_call(self, caller_name: str = "You (Locked Out)") -> bool:
        """
        Simulate incoming call with ringing

        Returns:
            True if call was answered, False if missed
        """
        print(f"\n📱 Incoming call from: {caller_name}")
        self.call_state = "RINGING"

        # Simulate ringing for a few seconds
        for i in range(3):
            print(f"📞 Ring... {i+1}/3")
            await asyncio.sleep(1)

        # Auto-answer (Baymax always helps!)
        print("✅ Call answered!")
        self.call_state = "CONNECTED"
        self.call_active = True
        self.call_start_time = time.time()

        return True

    def get_call_duration(self) -> float:
        """Get current call duration in seconds"""
        if not self.call_active:
            return 0.0
        return time.time() - self.call_start_time

    async def end_call(self):
        """End the video call"""
        if not self.call_active:
            return

        duration = self.get_call_duration()
        print(f"\n📞 Call ended (duration: {duration:.1f}s)")

        self.call_state = "ENDED"
        self.call_active = False

    def get_status(self) -> dict:
        """Get current call status"""
        return {
            'active': self.call_active,
            'state': self.call_state,
            'duration': self.get_call_duration() if self.call_active else 0
        }


if __name__ == "__main__":
    """Test door controller and video call simulator"""
    import cv2
    import numpy as np

    async def test_demo():
        print("\n" + "="*60)
        print("🚪 Testing Door Controller & Video Call")
        print("="*60)

        door = DoorController()
        call = VideoCallSimulator()

        # Test 1: Video call
        print("\n📱 TEST 1: Video Call Simulation")
        await call.start_incoming_call("Friend (Locked Out)")

        # Wait a bit
        await asyncio.sleep(2)

        # Test 2: Door unlock with gesture
        print("\n🚪 TEST 2: Door Unlock")
        print("Simulating wave gesture...")

        # Simulate gesture detection
        success = await door.unlock_with_gesture(gesture_detected=True)
        print(f"Unlock successful: {success}")

        # Wait
        await asyncio.sleep(2)

        # Test 3: End call
        print("\n📞 TEST 3: End Call")
        await call.end_call()

        # Test 4: Lock door again
        print("\n🔒 TEST 4: Lock Door")
        await door.lock_door()

        # Show final status
        print("\n📊 FINAL STATUS:")
        print(f"Door: {door.get_status()}")
        print(f"Call: {call.get_status()}")

        print("\n✅ All tests complete!")

    asyncio.run(test_demo())
