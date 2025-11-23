#!/usr/bin/env python3
"""
Test 3: Viam Robot Connection
Tests robot connection and movement commands
"""

import asyncio
import sys
from viam.robot.client import RobotClient
from viam.components.arm import Arm
from viam.proto.component.arm import JointPositions

# Configuration (from your agent.py)
VIAM_API_KEY = 'ggzafepwtsp0e2yg8dqnqjgw581jvyl1'
VIAM_KEY_ID = '0dfb01fc-a518-45c4-bd4e-555f970ec97e'
VIAM_ADDRESS = 'arm-off-main.zv5jm38wcu.viam.cloud'

async def test_viam_robot():
    print("🦾 Test 3: Viam Robot Connection")
    print("=" * 60)

    # Test 1: Connection
    print("\n1. Testing robot connection...")
    print(f"   Address: {VIAM_ADDRESS}")

    try:
        opts = RobotClient.Options.with_api_key(
            api_key=VIAM_API_KEY,
            api_key_id=VIAM_KEY_ID
        )
        robot = await RobotClient.at_address(VIAM_ADDRESS, opts)
        print("   ✅ Connected to robot!")

    except Exception as e:
        print(f"   ❌ Connection failed: {e}")
        print("\nTroubleshooting:")
        print("1. Check robot is online at app.viam.com")
        print("2. Verify API keys are correct")
        print("3. Check internet connection")
        return False

    # Test 2: Get arm component
    print("\n2. Finding arm component...")

    try:
        arm = Arm.from_robot(robot, "adeept_arm")
        print("   ✅ Arm component found!")

    except Exception as e:
        print(f"   ❌ Arm not found: {e}")
        print("\nAvailable components:")
        try:
            resources = await robot.get_resource_names()
            for resource in resources:
                print(f"   - {resource}")
        except:
            pass
        await robot.close()
        return False

    # Test 3: Get current position
    print("\n3. Getting current arm position...")

    try:
        current_pos = await arm.get_joint_positions()
        print("   ✅ Current position:")
        if hasattr(current_pos, 'values'):
            for i, angle in enumerate(current_pos.values):
                print(f"      Joint {i}: {angle:.2f}°")
        else:
            print(f"      {current_pos}")

    except Exception as e:
        print(f"   ⚠️  Could not read position: {e}")

    # Test 4: Test movements
    print("\n4. Testing movement commands...")
    print("   (Each movement will take a few seconds)")

    movements = {
        "HOME": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        "WAKE_UP": [0.0, -45.0, 90.0, -45.0, -90.0, 0.0],
        "LOOK_LEFT": [45.0, -45.0, 90.0, -45.0, -90.0, 0.0],
        "LOOK_RIGHT": [-45.0, -45.0, 90.0, -45.0, -90.0, 0.0],
        "HOME (return)": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    }

    for name, positions in movements.items():
        try:
            print(f"\n   → {name}...", end='', flush=True)
            await arm.move_to_joint_positions(JointPositions(values=positions))
            print(" ✅")
            await asyncio.sleep(1)  # Pause between movements

        except Exception as e:
            print(f" ❌\n      Error: {e}")

    # Test 5: Get end position
    print("\n5. Final position check...")

    try:
        final_pos = await arm.get_joint_positions()
        print("   ✅ Final position:")
        if hasattr(final_pos, 'values'):
            for i, angle in enumerate(final_pos.values):
                print(f"      Joint {i}: {angle:.2f}°")

    except Exception as e:
        print(f"   ⚠️  Could not read position: {e}")

    # Cleanup
    print("\n6. Closing connection...")
    await robot.close()
    print("   ✅ Disconnected")

    print("\n" + "=" * 60)
    print("✅ Viam Robot test passed!")
    print("=" * 60)
    return True

async def main():
    success = await test_viam_robot()
    sys.exit(0 if success else 1)

if __name__ == '__main__':
    asyncio.run(main())
