#!/bin/bash
# Baymax Pro Installation - Installs YOLOv8 and PyTorch

echo "🤖 Installing Baymax Pro dependencies..."

# Check for macOS
if [[ "$OSTYPE" == "darwin"* ]]; then
    echo "📦 Detected macOS"

    if ! command -v brew &> /dev/null; then
        echo "⚠️  Homebrew not found. Install from https://brew.sh"
        exit 1
    fi

    echo "🔧 Installing PortAudio for microphone..."
    brew install portaudio

elif [[ "$OSTYPE" == "linux-gnu"* ]]; then
    echo "📦 Detected Linux"
    echo "🔧 Installing system dependencies..."
    sudo apt-get update
    sudo apt-get install -y portaudio19-dev python3-pyaudio
fi

echo "🐍 Installing Python packages (this may take a few minutes)..."
echo "   Installing PyTorch (for YOLOv8)..."
pip3 install torch torchvision --index-url https://download.pytorch.org/whl/cpu

echo "   Installing YOLOv8..."
pip3 install ultralytics

echo "   Installing other dependencies..."
pip3 install -r requirements.txt

echo ""
echo "✅ Installation complete!"
echo ""
echo "🚀 Run Baymax Pro with:"
echo "   python3 baymax_pro.py"
echo ""
echo "📊 This uses:"
echo "   - YOLOv8 for real object detection"
echo "   - Gemini 2.0 for intelligent decisions"
echo "   - Smooth 30 FPS video"
echo ""
