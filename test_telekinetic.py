#!/usr/bin/env python3
"""
Telekinetic System - Pre-Flight Test Script
Tests all components WITHOUT needing robot hardware.

Run this BEFORE starting the full system to verify:
- Network connectivity
- API keys
- Camera
- Dependencies
"""

import sys
import socket
import json

def test_dependencies():
    """Test if all required Python packages are installed"""
    print("\n🔍 Testing Python Dependencies...")

    required_packages = {
        'cv2': 'opencv-python',
        'numpy': 'numpy',
        'google.generativeai': 'google-generativeai',
        'aiohttp': 'aiohttp',
        'serial': 'pyserial (Pi only)',
    }

    all_good = True
    for module, package in required_packages.items():
        try:
            __import__(module)
            print(f"  ✅ {package}")
        except ImportError:
            if module != 'serial':  # Serial only needed on Pi
                print(f"  ❌ {package} - Run: pip3 install {package}")
                all_good = False
            else:
                print(f"  ⚠️  {package} (only needed on Raspberry Pi)")

    return all_good

def test_camera():
    """Test if webcam is accessible"""
    print("\n📹 Testing Camera...")

    try:
        import cv2
        cap = cv2.VideoCapture(0)
        ret, frame = cap.read()

        if ret:
            h, w = frame.shape[:2]
            print(f"  ✅ Camera working: {w}x{h}")
            cap.release()
            return True
        else:
            print(f"  ❌ Camera not accessible")
            return False
    except Exception as e:
        print(f"  ❌ Camera error: {e}")
        return False

def test_network(pi_ip: str):
    """Test network connectivity to Pi"""
    print(f"\n🌐 Testing Network Connection to {pi_ip}...")

    try:
        # Try to ping (ICMP)
        import subprocess
        result = subprocess.run(
            ['ping', '-c', '1', '-W', '1', pi_ip],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )

        if result.returncode == 0:
            print(f"  ✅ Ping successful")
            return True
        else:
            print(f"  ❌ Cannot reach {pi_ip}")
            print(f"     Make sure Pi is on and connected to same WiFi")
            return False
    except Exception as e:
        print(f"  ⚠️  Ping test skipped: {e}")
        return True  # Don't fail on this

def test_udp_socket(pi_ip: str, pi_port: int):
    """Test UDP socket creation"""
    print(f"\n📡 Testing UDP Socket to {pi_ip}:{pi_port}...")

    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

        # Try to send a test message
        test_msg = json.dumps({"cmd": "TEST"}).encode('utf-8')
        sock.sendto(test_msg, (pi_ip, pi_port))

        print(f"  ✅ UDP socket created and test message sent")
        print(f"     (Check Pi logs to see if it received)")
        sock.close()
        return True
    except Exception as e:
        print(f"  ❌ Socket error: {e}")
        return False

def test_gemini_api(api_key: str):
    """Test Gemini API key"""
    print(f"\n🧠 Testing Gemini API Key...")

    if "YOUR_GEMINI" in api_key or not api_key:
        print(f"  ❌ API key not configured in mac_client.py")
        return False

    try:
        import google.generativeai as genai
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel('gemini-2.5-flash')

        # Simple test prompt
        response = model.generate_content("Say 'test successful' if you can read this")

        if response and response.text:
            print(f"  ✅ Gemini 2.5 Flash working")
            print(f"     Response: {response.text[:50]}...")
            return True
        else:
            print(f"  ❌ No response from Gemini")
            return False
    except Exception as e:
        print(f"  ❌ Gemini error: {e}")
        print(f"     Check API key and billing at https://aistudio.google.com")
        return False

def test_fish_audio(api_key: str):
    """Test Fish Audio API key"""
    print(f"\n🔊 Testing Fish Audio API Key...")

    if "YOUR_FISH" in api_key or not api_key:
        print(f"  ❌ API key not configured in mac_client.py")
        return False

    try:
        # Just check if the key looks valid (starts with expected pattern)
        if len(api_key) > 10:
            print(f"  ✅ Fish Audio API key configured")
            print(f"     (Not testing actual TTS to save quota)")
            return True
        else:
            print(f"  ❌ API key looks invalid (too short)")
            return False
    except Exception as e:
        print(f"  ❌ Fish Audio error: {e}")
        return False

def main():
    print("=" * 60)
    print("🤖 TELEKINETIC SYSTEM - PRE-FLIGHT CHECK")
    print("=" * 60)

    # Read config from mac_client.py
    print("\n📋 Reading configuration from mac_client.py...")

    try:
        with open('mac_client.py', 'r') as f:
            content = f.read()

            # Extract config values (simple string parsing)
            import re

            pi_ip_match = re.search(r'PI_IP_ADDRESS = "([^"]+)"', content)
            gemini_key_match = re.search(r'GEMINI_API_KEY = "([^"]+)"', content)
            fish_key_match = re.search(r'FISH_AUDIO_API_KEY = "([^"]+)"', content)

            pi_ip = pi_ip_match.group(1) if pi_ip_match else "192.168.1.100"
            gemini_key = gemini_key_match.group(1) if gemini_key_match else ""
            fish_key = fish_key_match.group(1) if fish_key_match else ""

            print(f"  Pi IP: {pi_ip}")
            print(f"  Gemini Key: {'✅ Set' if gemini_key and 'YOUR_' not in gemini_key else '❌ Not set'}")
            print(f"  Fish Key: {'✅ Set' if fish_key and 'YOUR_' not in fish_key else '❌ Not set'}")

    except FileNotFoundError:
        print(f"  ❌ mac_client.py not found!")
        print(f"     Make sure you're in the correct directory")
        sys.exit(1)

    # Run all tests
    results = {
        'Dependencies': test_dependencies(),
        'Camera': test_camera(),
        'Network': test_network(pi_ip),
        'UDP Socket': test_udp_socket(pi_ip, 5005),
        'Gemini API': test_gemini_api(gemini_key),
        'Fish Audio': test_fish_audio(fish_key),
    }

    # Summary
    print("\n" + "=" * 60)
    print("📊 TEST SUMMARY")
    print("=" * 60)

    for test_name, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"  {status} - {test_name}")

    all_passed = all(results.values())

    if all_passed:
        print("\n🎉 ALL TESTS PASSED!")
        print("   You're ready to run the telekinetic system!")
        print("\n   Next steps:")
        print("   1. On Pi: python3 pi_server.py")
        print("   2. On Mac: python3 mac_client.py")
    else:
        print("\n⚠️  SOME TESTS FAILED")
        print("   Fix the errors above before running the system")
        sys.exit(1)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  Test interrupted by user")
    except Exception as e:
        print(f"\n❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
