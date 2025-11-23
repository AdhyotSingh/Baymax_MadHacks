#!/bin/bash
echo "========================================="
echo "uArm Swift Pro Connection Diagnostics"
echo "========================================="

echo -e "\n1. Checking USB devices:"
lsusb

echo -e "\n2. Checking serial ports:"
ls -la /dev/ttyUSB* /dev/ttyACM* 2>/dev/null || echo "No USB/ACM ports found"

echo -e "\n3. Checking recent USB events:"
dmesg | grep -i usb | tail -20

echo -e "\n4. Checking user permissions:"
groups
id

echo -e "\n5. Checking if user in dialout group:"
groups | grep dialout && echo "✅ In dialout group" || echo "❌ NOT in dialout group - need to add!"

echo -e "\n6. Python uarm package check:"
python3 -c "import uarm; print('✅ uarm package installed')" 2>/dev/null || echo "❌ uarm package not found"

echo -e "\n7. Checking ModemManager (can interfere):"
systemctl status ModemManager 2>/dev/null | grep Active || echo "ModemManager not found"

echo -e "\n========================================="
echo "SOLUTIONS:"
echo "========================================="
echo "If no ports found:"
echo "  1. Replug USB cable"
echo "  2. Check robot power LED is ON"
echo "  3. Try different USB port"
echo ""
echo "If permission denied:"
echo "  sudo usermod -a -G dialout \$USER"
echo "  sudo usermod -a -G tty \$USER"
echo "  Then logout and login"
echo ""
echo "If ModemManager interfering:"
echo "  sudo systemctl stop ModemManager"
echo "  sudo systemctl disable ModemManager"
echo "========================================="
