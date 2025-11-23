#!/usr/bin/env python3
"""
Locked-Out Scenario Brain
Handles AI logic for the FaceTime locked-out demo scenario
"""

import google.generativeai as genai
from PIL import Image
from typing import Optional, Dict
import asyncio


class LockedOutBrain:
    """
    AI brain specifically designed for the locked-out scenario
    User is locked out, calls Baymax via FaceTime, Baymax helps unlock door
    """

    def __init__(self, gemini_api_key: str):
        genai.configure(api_key=gemini_api_key)
        self.model = genai.GenerativeModel('gemini-2.0-flash-exp')

        # Scenario state
        self.user_locked_out = False
        self.door_unlocked = False
        self.conversation_history = []

        print("🧠 Locked-Out Brain initialized (Gemini 2.0 Flash)")

    async def process_distress_call(
        self,
        user_text: str,
        video_frame: Optional[Image.Image] = None
    ) -> Dict[str, any]:
        """
        Process user's distress call (e.g., "Baymax I am locked out")

        Returns decision dict:
        {
            'understood': bool,
            'response': str,
            'action': 'unlock_door' | 'ask_clarification' | 'none',
            'gesture': 'wave' | 'thinking' | None
        }
        """

        # Quick pattern matching for common phrases
        locked_out_keywords = ['locked out', 'cant get in', "can't get in", 'door locked',
                                'help me get in', 'unlock door', 'open door', 'stuck outside']

        is_locked_out_request = any(keyword in user_text.lower() for keyword in locked_out_keywords)

        if is_locked_out_request:
            print("🚨 DETECTED: User is locked out!")
            self.user_locked_out = True

            # Quick hardcoded response for demo speed
            return {
                'understood': True,
                'response': "Oh no! You're locked out? Let me help you get back in!",
                'action': 'unlock_door',
                'gesture': 'thinking',  # First think about it
                'thinking_text': "Analyzing the situation... I need to unlock the door for my friend."
            }

        # If not a clear locked-out request, use Gemini for understanding
        try:
            prompt = self._build_prompt(user_text)

            if video_frame:
                response = await asyncio.to_thread(
                    self.model.generate_content,
                    [prompt, video_frame]
                )
            else:
                response = await asyncio.to_thread(
                    self.model.generate_content,
                    prompt
                )

            ai_text = response.text.strip()
            print(f"🧠 Gemini: {ai_text}")

            # Parse AI response to determine action
            action = 'none'
            gesture = None

            if 'unlock' in ai_text.lower() or 'help' in ai_text.lower():
                action = 'unlock_door'
                gesture = 'thinking'
                self.user_locked_out = True

            return {
                'understood': True,
                'response': ai_text,
                'action': action,
                'gesture': gesture,
                'thinking_text': "Let me help you with that..."
            }

        except Exception as e:
            print(f"⚠️ Gemini error: {e}")
            # Fallback response
            return {
                'understood': False,
                'response': "I'm not sure I understood. Are you locked out?",
                'action': 'ask_clarification',
                'gesture': None,
                'thinking_text': None
            }

    def _build_prompt(self, user_text: str) -> str:
        """Build prompt for Gemini"""
        return f"""You are Baymax, a helpful healthcare companion robot. You are currently inside a room,
and your friend is calling you via video call. They just said: "{user_text}"

Analyze their request:
1. Are they asking for help because they're locked out?
2. Do they need you to unlock the door?

Respond naturally and helpfully as Baymax would. Keep your response under 20 words.
If they're locked out, express concern and offer to help unlock the door.

Response:"""

    def create_unlock_sequence(self) -> Dict[str, any]:
        """
        Create the complete unlock sequence for the demo

        Returns sequence of actions Baymax will perform
        """
        return {
            'steps': [
                {
                    'action': 'speak',
                    'text': "I understand. You're locked out!",
                    'duration': 2.0
                },
                {
                    'action': 'gesture',
                    'gesture_name': 'thinking',
                    'text': "Let me think about how to help...",
                    'duration': 3.0
                },
                {
                    'action': 'speak',
                    'text': "I can activate the gesture-based door lock from here!",
                    'duration': 2.5
                },
                {
                    'action': 'gesture',
                    'gesture_name': 'wave',
                    'text': "Opening the door for you now!",
                    'duration': 4.0
                },
                {
                    'action': 'wait_for_door',
                    'duration': 2.0
                },
                {
                    'action': 'speak',
                    'text': "There you go! The door is unlocked. Welcome back!",
                    'duration': 2.0
                }
            ],
            'total_duration': 15.5
        }

    def get_initial_greeting(self) -> str:
        """Get Baymax's initial greeting when video call starts"""
        return "Hello! I am Baymax, your personal healthcare companion. How can I help you today?"

    def get_success_message(self) -> str:
        """Get message after successfully unlocking door"""
        self.door_unlocked = True
        return "Door unlocked successfully! I'm glad I could help you get back in."


if __name__ == "__main__":
    """Test the locked-out brain"""
    import asyncio
    import os

    async def test_brain():
        # Get API key
        api_key = os.getenv('GEMINI_API_KEY', 'AIzaSyA0n2m803EBkU9noFB58MITbo8zYIHPfz8')

        brain = LockedOutBrain(api_key)

        print("\n" + "="*60)
        print("🧠 Testing Locked-Out Brain")
        print("="*60)

        # Test scenarios
        test_phrases = [
            "Baymax I am locked out!",
            "Help! I can't get in the room!",
            "The door is locked and I need to get in",
            "Hey Baymax, what's up?"
        ]

        for phrase in test_phrases:
            print(f"\n📢 User: \"{phrase}\"")
            decision = await brain.process_distress_call(phrase)

            print(f"✅ Understood: {decision['understood']}")
            print(f"💬 Response: {decision['response']}")
            print(f"🎬 Action: {decision['action']}")
            print(f"🎭 Gesture: {decision['gesture']}")
            if decision.get('thinking_text'):
                print(f"💭 Thinking: {decision['thinking_text']}")

            print("-" * 60)

        # Test unlock sequence
        print("\n🔓 Testing unlock sequence...")
        sequence = brain.create_unlock_sequence()
        print(f"Total steps: {len(sequence['steps'])}")
        print(f"Total duration: {sequence['total_duration']}s")

        for i, step in enumerate(sequence['steps'], 1):
            print(f"  Step {i}: {step['action']}")
            if 'text' in step:
                print(f"    Text: {step['text']}")

        print("\n✅ Test complete!")

    asyncio.run(test_brain())
