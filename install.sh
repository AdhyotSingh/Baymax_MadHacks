#!/bin/bash
# Baymax Installation Script

echo "🤖 Installing Baymax dependencies..."

# Check for macOS
if [[ "$OSTYPE" == "darwin"* ]]; then
    echo "📦 Detected macOS"

    # Check if Homebrew is installed
    if ! command -v brew &> /dev/null; then
        echo "⚠️  Homebrew not found. Install from https://brew.sh"
        exit 1
    fi

    echo "🔧 Installing PortAudio for microphone support..."
    brew install portaudio

elif [[ "$OSTYPE" == "linux-gnu"* ]]; then
    echo "📦 Detected Linux"
    echo "🔧 Installing PortAudio for microphone support..."
    sudo apt-get update
    sudo apt-get install -y portaudio19-dev python3-pyaudio
fi

echo "🐍 Installing Python packages..."
pip3 install -r requirements.txt

echo ""
echo "✅ Installation complete!"
echo ""
echo "🚀 Run Baymax with:"
echo "   python3 baymax.py"
echo ""
