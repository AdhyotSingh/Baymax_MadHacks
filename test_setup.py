#!/usr/bin/env python3
"""
Setup Verification Script
Tests all dependencies and configurations for the Tele-Kinetic Agent
"""

import sys
import subprocess

def test_import(module_name, package_name=None):
    """Test if a module can be imported."""
    try:
        __import__(module_name)
        print(f"✅ {package_name or module_name}")
        return True
    except ImportError as e:
        print(f"❌ {package_name or module_name}: {e}")
        return False

def test_audio_player():
    """Test if audio player is available."""
    try:
        result = subprocess.run(['which', 'afplay'],
                              capture_output=True, text=True)
        if result.returncode == 0:
            print("✅ Audio player: afplay (macOS)")
            return True

        result = subprocess.run(['which', 'mpg123'],
                              capture_output=True, text=True)
        if result.returncode == 0:
            print("✅ Audio player: mpg123")
            return True

        print("⚠️  Audio player: Not found (TTS will use text fallback)")
        print("   Install: 'brew install mpg123' or 'apt-get install mpg123'")
        return False
    except Exception as e:
        print(f"⚠️  Audio player check failed: {e}")
        return False

def test_webcam():
    """Test if webcam is accessible."""
    try:
        import cv2
        camera = cv2.VideoCapture(0)
        if camera.isOpened():
            ret, frame = camera.read()
            camera.release()
            if ret:
                print("✅ Webcam: Accessible")
                return True
        print("❌ Webcam: Cannot open camera 0")
        return False
    except Exception as e:
        print(f"❌ Webcam: {e}")
        return False

def check_api_keys():
    """Check if API keys are configured."""
    print("\n📋 API Key Configuration Check:")

    try:
        with open('main.py', 'r') as f:
            content = f.read()

        checks = {
            'VIAM_API_KEY': 'ggzafepwtsp0e2yg8dqnqjgw581jvyl1' not in content or 'your_viam' not in content,
            'GEMINI_API_KEY': 'AIzaSyA0n2m803EBkU9noFB58MITbo8zYIHPfz8' not in content or 'your_gemini' not in content,
            'FISH_AUDIO_KEY': 'YOUR_FISH_AUDIO_KEY_HERE' not in content
        }

        # Viam
        if 'ggzafepwtsp0e2yg8dqnqjgw581jvyl1' in content:
            print("✅ VIAM_API_KEY: Configured")
        else:
            print("⚠️  VIAM_API_KEY: Not configured")

        # Gemini
        if 'AIzaSyA0n2m803EBkU9noFB58MITbo8zYIHPfz8' in content:
            print("✅ GEMINI_API_KEY: Configured")
        else:
            print("⚠️  GEMINI_API_KEY: Not configured")

        # Fish Audio
        if 'YOUR_FISH_AUDIO_KEY_HERE' in content:
            print("⚠️  FISH_AUDIO_KEY: Using placeholder (TTS will be disabled)")
            print("   Add your Fish Audio API key to main.py")
        else:
            print("✅ FISH_AUDIO_KEY: Configured")

    except Exception as e:
        print(f"❌ Could not check API keys: {e}")

def main():
    """Run all tests."""
    print("🔍 Tele-Kinetic Agent - Setup Verification")
    print("=" * 60)

    print("\n📦 Python Dependencies:")
    all_deps_ok = True

    dependencies = [
        ('cv2', 'opencv-python'),
        ('google.generativeai', 'google-generativeai'),
        ('PIL', 'pillow'),
        ('viam', 'viam-sdk'),
        ('httpx', 'httpx'),
    ]

    for module, package in dependencies:
        if not test_import(module, package):
            all_deps_ok = False

    print("\n🔧 System Components:")
    audio_ok = test_audio_player()
    webcam_ok = test_webcam()

    check_api_keys()

    print("\n" + "=" * 60)

    if all_deps_ok and webcam_ok:
        print("✅ Core system ready!")
        if not audio_ok:
            print("⚠️  Audio TTS will use text fallback (install mpg123 for voice)")
        print("\n🚀 You can now run: python3 main.py")
    else:
        print("❌ Setup incomplete. Please install missing dependencies:")
        print("   pip3 install -r requirements.txt")
        sys.exit(1)

if __name__ == '__main__':
    main()
