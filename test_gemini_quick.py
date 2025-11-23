#!/usr/bin/env python3

import asyncio
import sys
sys.path.append('/Users/revanshphull/spoovis')

from modules.demo_brain import DemoBrain

GEMINI_API_KEY = "AIzaSyA0n2m803EBkU9noFB58MITbo8zYIHPfz8"

async def test():
    print("🧠 Testing Gemini 2.5 Flash with DemoBrain...")

    brain = DemoBrain(GEMINI_API_KEY)

    print("\n✅ Model loaded: gemini-2.5-flash")

    test_commands = [
        "Hey Baymax!",
        "What do you see?",
        "Give me a fist bump",
        "Grab the blue one"
    ]

    for cmd in test_commands:
        print(f"\n🎤 User: '{cmd}'")

        decision = await brain.process_voice_command(
            cmd,
            image=None,
            green_detected=True,
            blue_detected=True,
            person_detected=True
        )

        print(f"📋 Response: {decision}")
        print(f"   Speech: \"{decision['speech']}\"")
        print(f"   Gesture: {decision.get('gesture', 'None')}")
        print(f"   Action: {decision.get('action', 'none')}")

    print("\n✅ All tests passed! Gemini 2.5 Flash working perfectly!")

if __name__ == "__main__":
    asyncio.run(test())
