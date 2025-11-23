#!/usr/bin/env python3

import asyncio
import json
import re
from typing import Optional, Dict
from PIL import Image
import google.generativeai as genai

class DemoBrain:
    """
    Hackathon Demo Brain - Gemini + Gesture Control
    Triggers hardcoded gestures based on voice commands
    """

    def __init__(self, api_key: str):
        genai.configure(api_key=api_key)

        safety_settings = [
            {
                "category": "HARM_CATEGORY_HARASSMENT",
                "threshold": "BLOCK_NONE"
            },
            {
                "category": "HARM_CATEGORY_HATE_SPEECH",
                "threshold": "BLOCK_NONE"
            },
            {
                "category": "HARM_CATEGORY_SEXUALLY_EXPLICIT",
                "threshold": "BLOCK_NONE"
            },
            {
                "category": "HARM_CATEGORY_DANGEROUS_CONTENT",
                "threshold": "BLOCK_NONE"
            }
        ]

        self.model = genai.GenerativeModel(
            'gemini-2.5-flash',
            generation_config={
                'temperature': 0.7,
                'top_p': 0.95,
                'top_k': 40,
                'max_output_tokens': 200,
            },
            safety_settings=safety_settings
        )

        self.system_prompt = """You are BAYMAX, an advanced interactive robot at a hackathon demo. You can see, understand, and physically interact with the world.

AVAILABLE GESTURES (use naturally in conversation):
- wave: Friendly greeting wave
- fist_bump: Fist bump gesture
- nod: Nod agreement
- dance: Dance celebration
- point: Point at objects/people
- thinking: Contemplative pose
- celebrate: Victory celebration
- shake_hands: Handshake
- thumbs_up: Approval gesture
- excited: Excited movement

PHYSICAL ACTIONS:
- grab_green: Grab and hold green object
- grab_blue: Grab and hold blue object
- track_person: Follow person with camera
- hold: Keep current object in gripper
- release: Release held object

CONVERSATION STYLE:
- Be FRIENDLY and NATURAL (not robotic)
- Keep responses SHORT (1-2 sentences max)
- Use gestures to EXPRESS yourself
- React to what you SEE in the camera
- Be ENTHUSIASTIC and ENGAGING

RESPONSE FORMAT (JSON):
{
  "gesture": "gesture_name or null",
  "speech": "natural friendly response",
  "action": "grab_green/grab_blue/track_person/hold/release/none"
}

EXAMPLES:
User: "Hey Baymax!"
Camera: person detected
Response: {"gesture": "wave", "speech": "Hey! Good to see you!", "action": "track_person"}

User: "What do you see?"
Camera: green and blue objects
Response: {"gesture": "point", "speech": "I see a green and blue object over there!", "action": "none"}

User: "Can you grab the blue one for me?"
Response: {"gesture": "nod", "speech": "Sure thing! Grabbing it now.", "action": "grab_blue"}

User: "That's awesome!"
Response: {"gesture": "celebrate", "speech": "Thanks! I'm pretty cool!", "action": "none"}

User: "Give me a fist bump"
Response: {"gesture": "fist_bump", "speech": "Boom! Yeah!", "action": "none"}

Be NATURAL, FUN, and CONVERSATIONAL!"""

    async def process_voice_command(self,
                                    user_text: str,
                                    image: Optional[Image.Image] = None,
                                    green_detected: bool = False,
                                    blue_detected: bool = False,
                                    person_detected: bool = False) -> Dict:
        """
        Process voice command and return gesture + speech + action

        Args:
            user_text: What user said
            image: Optional camera image
            green_detected: Is green object visible
            blue_detected: Is blue object visible
            person_detected: Is person visible

        Returns:
            dict with gesture, speech, action
        """
        try:
            context = f"{self.system_prompt}\n\n"
            context += f"User command: \"{user_text}\"\n"
            context += f"Green object visible: {green_detected}\n"
            context += f"Blue object visible: {blue_detected}\n"
            context += f"Person visible: {person_detected}\n"
            context += "\nRespond in JSON format."

            if image:
                response = await asyncio.to_thread(
                    self.model.generate_content,
                    [context, image]
                )
            else:
                response = await asyncio.to_thread(
                    self.model.generate_content,
                    context
                )

            if not response.text:
                print(f"⚠️ Gemini blocked response (safety filter)")
                print(f"   Finish reason: {response.candidates[0].finish_reason if response.candidates else 'unknown'}")
                return {
                    "gesture": "wave",
                    "speech": "Hey there!",
                    "action": "none"
                }

            text = response.text.strip()
            text = re.sub(r'```json\s*|\s*```', '', text).strip()

            decision = json.loads(text)

            decision.setdefault('gesture', None)
            decision.setdefault('speech', 'Understood')
            decision.setdefault('action', 'none')

            return decision

        except json.JSONDecodeError as e:
            print(f"⚠️ JSON parse error: {e}")
            try:
                print(f"Raw: {response.text[:200] if response.text else 'No text'}")
            except:
                print(f"Raw: Unable to get text")
            return {
                "gesture": None,
                "speech": "Got it!",
                "action": "none"
            }
        except AttributeError as e:
            print(f"⚠️ Safety block: {e}")
            return {
                "gesture": "nod",
                "speech": "I understand!",
                "action": "none"
            }
        except Exception as e:
            print(f"❌ Error: {e}")
            return {
                "gesture": None,
                "speech": "Got it!",
                "action": "none"
            }

    def parse_quick_command(self, text: str) -> Dict:
        """
        Quick hardcoded command parsing for common demo phrases
        Faster than Gemini for known commands
        """
        text_lower = text.lower()

        quick_commands = {
            'hi': {'gesture': 'wave', 'speech': 'Hello there!', 'action': 'none'},
            'hey': {'gesture': 'wave', 'speech': 'Hey!', 'action': 'none'},
            'hello': {'gesture': 'wave', 'speech': 'Hi!', 'action': 'none'},
            'wave': {'gesture': 'wave', 'speech': 'Waving!', 'action': 'none'},
            'fist bump': {'gesture': 'fist_bump', 'speech': 'Boom!', 'action': 'none'},
            'bump': {'gesture': 'fist_bump', 'speech': 'Yeah!', 'action': 'none'},
            'dance': {'gesture': 'dance', 'speech': 'Check this out!', 'action': 'none'},
            'celebrate': {'gesture': 'celebrate', 'speech': 'Woohoo!', 'action': 'none'},
            'yes': {'gesture': 'nod', 'speech': 'Yes!', 'action': 'none'},
            'nod': {'gesture': 'nod', 'speech': 'Yep!', 'action': 'none'},
            'point': {'gesture': 'point', 'speech': 'Pointing!', 'action': 'none'},
            'think': {'gesture': 'thinking', 'speech': 'Hmm...', 'action': 'none'},
            'shake': {'gesture': 'shake_hands', 'speech': 'Nice to meet you!', 'action': 'none'},
            'thumbs up': {'gesture': 'thumbs_up', 'speech': 'Good job!', 'action': 'none'},
            'excited': {'gesture': 'excited', 'speech': 'So excited!', 'action': 'none'},
            'awesome': {'gesture': 'celebrate', 'speech': 'Thanks!', 'action': 'none'},
            'cool': {'gesture': 'thumbs_up', 'speech': 'Yeah!', 'action': 'none'},
            'grab green': {'gesture': 'nod', 'speech': 'Grabbing green!', 'action': 'grab_green'},
            'grab blue': {'gesture': 'nod', 'speech': 'Grabbing blue!', 'action': 'grab_blue'},
            'green object': {'gesture': 'nod', 'speech': 'Getting it!', 'action': 'grab_green'},
            'blue object': {'gesture': 'nod', 'speech': 'Getting it!', 'action': 'grab_blue'},
            'track person': {'gesture': None, 'speech': 'Tracking you!', 'action': 'track_person'},
            'track me': {'gesture': None, 'speech': 'Following you!', 'action': 'track_person'},
            'follow me': {'gesture': None, 'speech': 'Following!', 'action': 'track_person'},
            'release': {'gesture': None, 'speech': 'Releasing!', 'action': 'release'},
            'let go': {'gesture': None, 'speech': 'Releasing!', 'action': 'release'},
            'drop': {'gesture': None, 'speech': 'Dropping it!', 'action': 'release'},
        }

        for keyword, command in quick_commands.items():
            if keyword in text_lower:
                return command

        return None
