#!/bin/bash

# 🚪 LOCKED-OUT DEMO LAUNCHER 🚪
# Starts the Baymax locked-out rescue demo

echo "╔════════════════════════════════════════════════════════════════╗"
echo "║          🚪 BAYMAX LOCKED-OUT DEMO 🚪                         ║"
echo "╚════════════════════════════════════════════════════════════════╝"
echo ""

# Check if we're in the right directory
if [ ! -f "lockedout_demo.py" ]; then
    echo "❌ Error: lockedout_demo.py not found!"
    echo "   Please run this script from the spoovis directory"
    exit 1
fi

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 not found!"
    exit 1
fi

echo "✅ Python 3 found"

# Check required modules
echo ""
echo "🔍 Checking required modules..."

python3 -c "import cv2" 2>/dev/null
if [ $? -ne 0 ]; then
    echo "❌ OpenCV not installed! Run: pip3 install opencv-python"
    exit 1
fi
echo "  ✅ OpenCV"

python3 -c "import mediapipe" 2>/dev/null
if [ $? -ne 0 ]; then
    echo "❌ MediaPipe not installed! Run: pip3 install mediapipe"
    exit 1
fi
echo "  ✅ MediaPipe"

python3 -c "import google.generativeai" 2>/dev/null
if [ $? -ne 0 ]; then
    echo "❌ Gemini API not installed! Run: pip3 install google-generativeai"
    exit 1
fi
echo "  ✅ Gemini AI"

python3 -c "import speech_recognition" 2>/dev/null
if [ $? -ne 0 ]; then
    echo "❌ SpeechRecognition not installed! Run: pip3 install SpeechRecognition"
    exit 1
fi
echo "  ✅ Speech Recognition"

echo ""
echo "════════════════════════════════════════════════════════════════"
echo "                    🎬 DEMO SCENARIO 🎬"
echo "════════════════════════════════════════════════════════════════"
echo ""
echo "You are LOCKED OUT of your room, but Baymax is inside!"
echo ""
echo "1. Press SPACE to start the 'FaceTime call' to Baymax"
echo "2. Baymax answers and greets you"
echo "3. Say: 'Baymax I am locked out!'"
echo "4. Baymax uses AI to understand and help"
echo "5. Baymax thinks, then waves at the gesture-based door lock"
echo "6. The door UNLOCKS - you're saved!"
echo ""
echo "════════════════════════════════════════════════════════════════"
echo ""
echo "⌨️  DEMO CONTROLS:"
echo "   SPACE - Start incoming call / Reset demo"
echo "   C     - Auto-complete (skip voice, go straight to unlock)"
echo "   R     - Reset to beginning"
echo "   Q     - Quit demo"
echo ""
echo "════════════════════════════════════════════════════════════════"
echo ""

# Check if Pi server is running (optional)
echo "📡 Checking if Raspberry Pi robot is available..."
if ping -c 1 -W 1 10.141.54.76 &> /dev/null; then
    echo "   ✅ Pi robot is online!"
else
    echo "   ⚠️  Pi robot not found (demo will work without real robot)"
fi

echo ""
echo "🚀 Starting demo in 3 seconds..."
sleep 1
echo "   3..."
sleep 1
echo "   2..."
sleep 1
echo "   1..."
sleep 1

echo ""
echo "▶️  LAUNCHING LOCKED-OUT DEMO!"
echo ""

# Run the demo
python3 lockedout_demo.py

echo ""
echo "✅ Demo finished. Thanks for watching!"
