#!/bin/bash
# Audiobook Creator - Double-click to run
# Works from any location (Desktop, Documents, etc.)

# Go to this script's folder (wherever the user put it)
cd "$(dirname "$0")"
FOLDER="$(pwd)"

echo "=============================================="
echo "  Audiobook Creator"
echo "=============================================="
echo ""
echo "Folder: $FOLDER"
echo ""

# Check for Python 3
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 not found. Please install Python from python.org"
    echo ""
    read -p "Press Enter to close..."
    exit 1
fi

# Install dependencies if needed (first run only - takes ~1 minute)
echo "Checking dependencies..."
if ! python3 -c "import pdfplumber" 2>/dev/null; then
    echo "First run: Installing required packages (~1 minute)..."
    python3 -m pip install -r requirements-minimal.txt --user -q
    if [ $? -ne 0 ]; then
        echo "❌ Could not install packages. Try running in Terminal:"
        echo "   pip3 install -r requirements.txt"
        echo ""
        read -p "Press Enter to close..."
        exit 1
    fi
    echo "✓ Done. Starting..."
    echo ""
fi

# Run the app
python3 run.py

echo ""
read -p "Press Enter to close..."
