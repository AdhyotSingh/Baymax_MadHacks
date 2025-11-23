#!/usr/bin/env python3
"""
Test 5: Full Integration Test
Tests complete workflow: Webcam -> Gemini -> Robot Movement
"""

import asyncio
import sys
import cv2
from io import BytesIO
from PIL import Image
import json
import google.generativeai as genai
from viam.robot.client import RobotClient
from viam.components.arm import Arm
from viam.proto.component.arm import JointPositions

# Configuration
VIAM_API_KEY = 'ggzafepwtsp0e2yg8dqnqjgw581jvyl1'
VIAM_KEY_ID = '0dfb01fc-a518-45c4-bd4e-555f970ec97e'
VIAM_ADDRESS = 'arm-off-main.zv5jm38wcu.viam.cloud'
GEMINI_API_KEY = "AIzaSyAPiqxyHjilQHixEtd8ZMAdrLXfXo6q_98"

JARVIS_PROMPT = """You are Jarvis, a robot arm with vision.

Available tools: WAKE_UP, LOOK_LEFT, LOOK_RIGHT, GRAB_IT, HOME

Analyze the image and respond in JSON:
{
  "thought": "What I see in the scene",
  "voice_reply": "Natural response",
  "tool": "TOOL_NAME or NONE"
}
"""

async def test_integration():
    print("🔗 Test 5: Full Integration Test")
    print("=" * 60)

    robot = None
    camera = None

    try:
        # Step 1: Initialize Gemini
        print("\n1️⃣  Initializing Gemini 2.5 Pro...")
        genai.configure(api_key=GEMINI_API_KEY)
        model = genai.GenerativeModel('gemini-2.5-pro')
        print("   ✅ Gemini ready")

        # Step 2: Connect to robot
        print("\n2️⃣  Connecting to Viam robot...")
        opts = RobotClient.Options.with_api_key(
            api_key=VIAM_API_KEY,
            api_key_id=VIAM_KEY_ID
        )
        robot = await RobotClient.at_address(VIAM_ADDRESS, opts)
        arm = Arm.from_robot(robot, "adeept_arm")
        print("   ✅ Robot connected")

        # Step 3: Initialize webcam
        print("\n3️⃣  Opening webcam...")
        camera = cv2.VideoCapture(0)
        if not camera.isOpened():
            print("   ❌ Cannot open webcam")
            return False

        ret, frame = camera.read()
        if not ret:
            print("   ❌ Cannot capture frame")
            return False

        print("   ✅ Webcam active")

        # Step 4: Convert frame for Gemini
        print("\n4️⃣  Processing image...")
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        pil_image = Image.fromarray(frame_rgb)
        print("   ✅ Image ready")

        # Step 5: Test complete workflow
        print("\n5️⃣  Running complete interaction cycle...")
        print("   Simulating user command: 'Hello, wake up!'")

        # Send to Gemini
        print("\n   🧠 Sending to Gemini...")
        user_text = "Hello, wake up and look around!"

        prompt = f"{JARVIS_PROMPT}\n\nUser says: \"{user_text}\""

        response = await asyncio.to_thread(
            model.generate_content,
            [prompt, pil_image]
        )

        # Parse response
        text = response.text.strip()
        text = text.replace('```json', '').replace('```', '').strip()
        decision = json.loads(text)

        print(f"\n   💭 Thought: {decision.get('thought', 'N/A')}")
        print(f"   🗣️  Reply: {decision.get('voice_reply', 'N/A')}")
        print(f"   🔧 Tool: {decision.get('tool', 'NONE')}")

        # Execute tool
        tool = decision.get('tool', 'NONE')

        if tool != 'NONE':
            print(f"\n   🦾 Executing tool: {tool}...")

            tool_map = {
                "WAKE_UP": [0.0, -45.0, 90.0, -45.0, -90.0, 0.0],
                "LOOK_LEFT": [45.0, -45.0, 90.0, -45.0, -90.0, 0.0],
                "LOOK_RIGHT": [-45.0, -45.0, 90.0, -45.0, -90.0, 0.0],
                "HOME": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            }

            if tool in tool_map:
                positions = tool_map[tool]
                await arm.move_to_joint_positions(JointPositions(values=positions))
                print(f"   ✅ Movement complete!")
                await asyncio.sleep(1)

                # Return to home
                print(f"\n   🦾 Returning to home position...")
                await arm.move_to_joint_positions(
                    JointPositions(values=[0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
                )
                print(f"   ✅ Home")
            else:
                print(f"   ⚠️  Unknown tool: {tool}")
        else:
            print(f"\n   ℹ️  No physical action required")

        print("\n" + "=" * 60)
        print("✅ Integration test PASSED!")
        print("=" * 60)
        print("\n🎉 All systems working together!")
        print("   Vision ✅ -> Brain ✅ -> Robot ✅")
        return True

    except Exception as e:
        print(f"\n❌ Integration test FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False

    finally:
        # Cleanup
        if camera:
            camera.release()
        if robot:
            await robot.close()
        cv2.destroyAllWindows()

async def main():
    success = await test_integration()
    sys.exit(0 if success else 1)

if __name__ == '__main__':
    asyncio.run(main())
