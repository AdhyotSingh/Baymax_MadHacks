#!/usr/bin/env python3
"""
Test 4: Fish Audio TTS
Tests Text-to-Speech generation and playback
"""

import os
import sys
import subprocess
import tempfile
import httpx

# Configuration
FISH_AUDIO_KEY = os.getenv('FISH_AUDIO_KEY', '8e0b7ada0d4e457e9a00a3e7d6e595ca')  # Pre-configured API key
FISH_AUDIO_ENDPOINT = "https://api.fish.audio/v1/tts"
FISH_AUDIO_REFERENCE_ID = "8ef4a238714b45718ce04243307c57a7"  # Jarvis voice model

def test_audio_player():
    """Check if audio player is available"""
    print("🔊 Test 4: Fish Audio TTS")
    print("=" * 60)

    print("\n1. Checking for audio player...")

    # Try afplay (macOS)
    try:
        result = subprocess.run(['which', 'afplay'],
                              capture_output=True, text=True)
        if result.returncode == 0:
            print("   ✅ Found: afplay (macOS)")
            return 'afplay'
    except:
        pass

    # Try mpg123 (Linux/macOS)
    try:
        result = subprocess.run(['which', 'mpg123'],
                              capture_output=True, text=True)
        if result.returncode == 0:
            print("   ✅ Found: mpg123")
            return 'mpg123'
    except:
        pass

    print("   ⚠️  No audio player found")
    print("\nInstall options:")
    print("   macOS: afplay (built-in)")
    print("   Linux: sudo apt-get install mpg123")
    print("   Or: brew install mpg123")
    return None

async def test_fish_audio():
    """Test Fish Audio API"""

    player = test_audio_player()

    # Check API key
    print("\n2. Checking Fish Audio API key...")

    if FISH_AUDIO_KEY == 'YOUR_FISH_AUDIO_KEY_HERE':
        print("   ⚠️  API key not configured")
        print("\n   To test Fish Audio:")
        print("   1. Get API key from: https://fish.audio")
        print("   2. Set environment variable:")
        print("      export FISH_AUDIO_KEY='your_key_here'")
        print("   3. Run this test again")
        print("\n   Skipping TTS test...")
        return True  # Not a failure, just not configured

    print("   ✅ API key found")

    # Test API connection
    print("\n3. Testing Fish Audio API connection...")

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            headers = {
                "Authorization": f"Bearer {FISH_AUDIO_KEY}",
                "Content-Type": "application/json"
            }

            test_text = "Hello! This is a test of the Fish Audio text to speech system."

            payload = {
                "text": test_text,
                "format": "mp3",
                "reference_id": FISH_AUDIO_REFERENCE_ID
            }

            print(f"   Generating speech: \"{test_text}\"")

            response = await client.post(
                FISH_AUDIO_ENDPOINT,
                headers=headers,
                json=payload
            )

            if response.status_code != 200:
                print(f"   ❌ API error: {response.status_code}")
                print(f"      Response: {response.text}")
                return False

            print("   ✅ Speech generated successfully!")

            # Save to file
            print("\n4. Saving audio file...")

            with tempfile.NamedTemporaryFile(suffix='.mp3', delete=False) as tmp:
                tmp.write(response.content)
                tmp_path = tmp.name

            file_size = len(response.content)
            print(f"   ✅ Saved: {tmp_path}")
            print(f"      Size: {file_size:,} bytes")

            # Play audio
            if player:
                print("\n5. Playing audio...")
                print("   (You should hear the test message)")

                try:
                    subprocess.run([player, tmp_path], check=True)
                    print("   ✅ Playback complete!")

                except subprocess.CalledProcessError as e:
                    print(f"   ❌ Playback failed: {e}")

                finally:
                    # Cleanup
                    if os.path.exists(tmp_path):
                        os.unlink(tmp_path)
            else:
                print("\n5. Audio playback skipped (no player)")
                print(f"   To manually play: {player or 'mpg123'} {tmp_path}")

        except httpx.TimeoutException:
            print("   ❌ Request timeout")
            return False

        except Exception as e:
            print(f"   ❌ Error: {e}")
            return False

    print("\n" + "=" * 60)
    print("✅ Fish Audio test passed!")
    print("=" * 60)
    return True

async def main():
    import asyncio
    success = await test_fish_audio()
    sys.exit(0 if success else 1)

if __name__ == '__main__':
    import asyncio
    asyncio.run(main())
