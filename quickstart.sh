#!/bin/bash

# Tele-Kinetic Agent - Quick Start Script
# This script installs dependencies and runs the agent

set -e  # Exit on error

echo "🤖 Tele-Kinetic Agent - Quick Start"
echo "===================================="
echo ""

# Check Python version
echo "📍 Checking Python version..."
PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
echo "   Found: Python $PYTHON_VERSION"

# Check if requirements.txt exists
if [ ! -f "requirements.txt" ]; then
    echo "❌ requirements.txt not found!"
    exit 1
fi

# Install dependencies
echo ""
echo "📦 Installing Python dependencies..."
pip3 install -r requirements.txt

# Check for audio player
echo ""
echo "🔊 Checking for audio player..."
if command -v afplay &> /dev/null; then
    echo "   ✅ Found: afplay (macOS)"
elif command -v mpg123 &> /dev/null; then
    echo "   ✅ Found: mpg123"
else
    echo "   ⚠️  No audio player found. Installing mpg123..."
    if [[ "$OSTYPE" == "darwin"* ]]; then
        if command -v brew &> /dev/null; then
            brew install mpg123
        else
            echo "   ⚠️  Homebrew not found. Please install mpg123 manually or use afplay (built-in)"
        fi
    elif [[ "$OSTYPE" == "linux-gnu"* ]]; then
        sudo apt-get update && sudo apt-get install -y mpg123
    else
        echo "   ⚠️  Please install mpg123 or afplay manually for TTS support"
    fi
fi

# Run verification test
echo ""
echo "🔍 Running setup verification..."
python3 test_setup.py

# Ask if user wants to run the agent
echo ""
echo "===================================="
read -p "🚀 Ready to launch the agent? (y/n) " -n 1 -r
echo ""

if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo ""
    echo "🤖 Launching Tele-Kinetic Agent..."
    echo "   Press Ctrl+C to stop"
    echo ""
    python3 main.py
else
    echo ""
    echo "📝 To run later, use: python3 main.py"
    echo "   Or run this script again: ./quickstart.sh"
fi
