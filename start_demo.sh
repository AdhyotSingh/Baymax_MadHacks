#!/bin/bash

clear

cat << "EOF"
╔════════════════════════════════════════════════════════════════╗
║                                                                 ║
║         🤖  BAYMAX DEMO MODE - FACETIME READY  🎥             ║
║                                                                 ║
╚════════════════════════════════════════════════════════════════╝

EOF

echo "🎯 WHAT THIS DOES:"
echo "   - Social personality mode (friendly & funny responses)"
echo "   - Always listening (no wake word needed)"
echo "   - Movement logging (for hardware replay later)"
echo "   - Perfect for FaceTime demonstrations"
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "📱 FACETIME SETUP:"
echo "   1. Position laptop camera pointing DOWN at desk (45° angle)"
echo "   2. Place pills/objects on desk"
echo "   3. FaceTime your friend"
echo "   4. Point phone at laptop screen so friend sees AR visualization"
echo "   5. Speak commands - robot responds with personality!"
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "🎬 DEMO COMMANDS TO TRY:"
echo ""
echo "   GREETINGS:"
echo "      'Hello'              → Friendly wave + greeting"
echo "      'Hi there'           → Welcome message"
echo ""
echo "   SOCIAL INTERACTION:"
echo "      'Shake hands'        → 'Don't leave me hanging! 🤝'"
echo "      'Wave goodbye'       → Warm farewell with wave"
echo ""
echo "   OBJECT MANIPULATION:"
echo "      'Pick up the pill'   → Healthcare humor + precision grab"
echo "      'Track the bottle'   → Points at object"
echo ""
echo "   PERSONALITY MODES:"
echo "      'Social mode'        → Friendly, funny responses (default)"
echo "      'Technical mode'     → Brief, precise responses"
echo "      'Auto mode'          → Context-aware switching"
echo ""
echo "   SCENE UNDERSTANDING:"
echo "      'What do you see?'   → Describes scene with personality"
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "💡 PRO TIPS:"
echo "   • Start with 'Hello' to test everything works"
echo "   • Try 'Shake hands' for the wow factor"
echo "   • Movement log saves to movements_log.csv"
echo "   • Press 'q' in video window to quit"
echo ""
echo "📚 DOCUMENTATION:"
echo "   • Full guide: FACETIME_DEMO_SETUP.md"
echo "   • Simulation ideas: SIMULATION_GUIDE.md"
echo "   • Performance fixes: PERFORMANCE_FIXES.md"
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
read -p "Press ENTER to start Baymax Demo Mode... "

echo ""
echo "🚀 Starting Baymax Demo Mode..."
echo ""

# Check if Python 3 is available
if ! command -v python3 &> /dev/null; then
    echo "❌ Error: python3 not found!"
    echo "   Please install Python 3 first."
    exit 1
fi

# Check if required modules exist
if [ ! -f "baymax_demo.py" ]; then
    echo "❌ Error: baymax_demo.py not found!"
    echo "   Make sure you're in the spoovis directory."
    exit 1
fi

# Run the demo
python3 baymax_demo.py
