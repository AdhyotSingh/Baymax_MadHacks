#!/usr/bin/env python3
"""
Test 2: Gemini Vision API
Tests if Gemini 2.5 Pro can analyze images from webcam
"""

import cv2
import json
import sys
from io import BytesIO
from PIL import Image
import google.generativeai as genai

# Configuration (from your agent.py)
GEMINI_API_KEY = "AIzaSyAPiqxyHjilQHixEtd8ZMAdrLXfXo6q_98"

def test_gemini_vision():
    print("🧠 Test 2: Gemini Vision API")
    print("=" * 60)

    # Configure Gemini
    print("\n1. Configuring Gemini 2.5 Pro...")
    try:
        genai.configure(api_key=GEMINI_API_KEY)
        model = genai.GenerativeModel('gemini-2.5-pro')
        print("   ✅ Gemini configured")
    except Exception as e:
        print(f"   ❌ Failed to configure Gemini: {e}")
        return False

    # Capture webcam image
    print("\n2. Capturing webcam image...")
    camera = cv2.VideoCapture(0)

    if not camera.isOpened():
        print("   ❌ Cannot open webcam")
        return False

    ret, frame = camera.read()
    camera.release()

    if not ret:
        print("   ❌ Failed to capture frame")
        return False

    print("   ✅ Image captured")

    # Convert to PIL Image
    print("\n3. Converting image format...")
    frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    pil_image = Image.fromarray(frame_rgb)
    print("   ✅ Converted to PIL format")

    # Test Gemini vision analysis
    print("\n4. Testing Gemini vision analysis...")
    print("   Sending image to Gemini...")

    test_prompt = """
    You are a vision AI testing system.

    Analyze this image and describe what you see in JSON format:
    {
      "objects_detected": ["list", "of", "objects"],
      "scene_description": "brief description of the scene",
      "colors": ["dominant", "colors"],
      "confidence": "high/medium/low"
    }
    """

    try:
        response = model.generate_content([test_prompt, pil_image])
        text = response.text.strip()
        text = text.replace('```json', '').replace('```', '').strip()

        print("\n   📊 Gemini Response:")
        print("   " + "-" * 56)

        try:
            analysis = json.loads(text)
            print(json.dumps(analysis, indent=4))
        except json.JSONDecodeError:
            print(text)

        print("   " + "-" * 56)
        print("\n   ✅ Gemini vision analysis successful!")

    except Exception as e:
        print(f"\n   ❌ Gemini API error: {e}")
        return False

    # Test the actual Jarvis prompt format
    print("\n5. Testing Jarvis-style prompt...")

    jarvis_prompt = """You are Jarvis, a robot arm with vision.

Analyze what you see and respond in JSON:
{
  "thought": "What I observe in the scene",
  "voice_reply": "Natural response to user",
  "tool": "NONE"
}
"""

    try:
        response = model.generate_content([jarvis_prompt, pil_image])
        text = response.text.strip()
        text = text.replace('```json', '').replace('```', '').strip()

        print("\n   🤖 Jarvis Response:")
        print("   " + "-" * 56)

        try:
            decision = json.loads(text)
            print(f"   💭 Thought: {decision.get('thought', 'N/A')}")
            print(f"   🗣️  Reply: {decision.get('voice_reply', 'N/A')}")
            print(f"   🔧 Tool: {decision.get('tool', 'N/A')}")
        except json.JSONDecodeError:
            print(f"   Raw: {text}")

        print("   " + "-" * 56)
        print("\n   ✅ Jarvis prompt working!")

    except Exception as e:
        print(f"\n   ❌ Error: {e}")
        return False

    print("\n" + "=" * 60)
    print("✅ Gemini Vision test passed!")
    print("=" * 60)
    return True

if __name__ == '__main__':
    success = test_gemini_vision()
    sys.exit(0 if success else 1)
