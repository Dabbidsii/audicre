#!/usr/bin/env python3
"""
Audiobook Creator - Standalone Script
Convert PDF or JSON files to audiobooks with voice and language selection.

Run interactively:  python3 run.py
Run with arguments: python3 run.py document.pdf -v de-DE-KatjaNeural --translate-to de
"""

import asyncio
import sys
from pathlib import Path
from tkinter import Tk, filedialog

# Ensure we can import the converter (same folder)
SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from pdf_to_audiobook import TextToAudiobook
import edge_tts

# Preset voices for easy selection
VOICE_PRESETS = [
    ("de-DE-KatjaNeural", "German (female) – Katja"),
    ("de-DE-ConradNeural", "German (male) – Conrad"),
    ("de-DE-AmalaNeural", "German (female) – Amala"),
    ("de-DE-RalfNeural", "German (male) – Ralf"),
    ("en-US-AriaNeural", "English US (female) – Aria"),
    ("en-US-GuyNeural", "English US (male) – Guy"),
    ("en-GB-SoniaNeural", "English UK (female) – Sonia"),
    ("en-GB-RyanNeural", "English UK (male) – Ryan"),
    ("fr-FR-DeniseNeural", "French (female) – Denise"),
    ("es-ES-ElviraNeural", "Spanish (female) – Elvira"),
]

# Translation target languages
LANGUAGE_OPTIONS = [
    ("", "No translation (keep original)"),
    ("de", "German"),
    ("en", "English"),
    ("fr", "French"),
    ("es", "Spanish"),
    ("it", "Italian"),
    ("pt", "Portuguese"),
]


def get_input(prompt: str, default: str = "") -> str:
    """Get user input with optional default."""
    if default:
        result = input(f"{prompt} [{default}]: ").strip()
        return result if result else default
    return input(f"{prompt}: ").strip()


def pick_file():
    """Open native file picker (Finder on macOS). Returns path or None if cancelled."""
    root = Tk()
    root.withdraw()  # Hide the main window
    root.attributes("-topmost", True)  # Bring dialog to front
    file_path = filedialog.askopenfilename(
        title="Select PDF or JSON file",
        filetypes=[
            ("PDF files", "*.pdf"),
            ("JSON files", "*.json"),
            ("All supported", "*.pdf *.json"),
            ("All files", "*.*"),
        ],
    )
    root.destroy()
    return file_path if file_path else None


def pick_output_file(default_path: str):
    """Open save dialog for output MP3. Returns path or None if cancelled."""
    root = Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    file_path = filedialog.asksaveasfilename(
        title="Save audiobook as",
        defaultextension=".mp3",
        initialfile=Path(default_path).name,
        filetypes=[("MP3 audio", "*.mp3"), ("All files", "*.*")],
    )
    root.destroy()
    return file_path if file_path else None


def interactive_mode():
    """Run in interactive mode - prompts for all options."""
    print("\n" + "=" * 50)
    print("  Audiobook Creator")
    print("  Convert PDF/JSON to MP3 audiobooks")
    print("=" * 50 + "\n")

    # 1. File selection – open Finder/file picker
    print("Opening file picker... Select your PDF or JSON file.")
    file_path = pick_file()
    if not file_path:
        print("❌ No file selected (cancelled).")
        sys.exit(1)

    path = Path(file_path)
    if not path.exists():
        print(f"❌ File not found: {path}")
        sys.exit(1)
    if path.suffix.lower() not in (".pdf", ".json"):
        print("❌ Only PDF and JSON files are supported.")
        sys.exit(1)

    # 2. Voice selection
    print("\nSelect voice:")
    for i, (voice_id, label) in enumerate(VOICE_PRESETS, 1):
        print(f"  {i:2}. {label} ({voice_id})")
    print(f"  {'L':>2}. List all available voices")

    voice_choice = get_input("Enter number (or L)", "1")
    if voice_choice.upper() == "L":
        asyncio.run(list_all_voices())
        voice_choice = get_input("Enter voice number", "1")

    try:
        idx = int(voice_choice)
        voice = VOICE_PRESETS[idx - 1][0] if 1 <= idx <= len(VOICE_PRESETS) else VOICE_PRESETS[0][0]
    except (ValueError, IndexError):
        voice = VOICE_PRESETS[0][0]

    # 3. Target language (translation)
    print("\nTranslate to (optional):")
    for i, (code, label) in enumerate(LANGUAGE_OPTIONS, 1):
        print(f"  {i}. {label}")
    lang_choice = get_input("Enter number", "1")
    try:
        idx = int(lang_choice)
        translate_to = LANGUAGE_OPTIONS[idx - 1][0] if 1 <= idx <= len(LANGUAGE_OPTIONS) else ""
    except (ValueError, IndexError):
        translate_to = ""

    # 4. Output path – file picker or default
    default_output = str(path.with_suffix(".mp3"))
    print("\nWhere to save the audiobook?")
    print("  1. Use default (same folder, .mp3 extension)")
    print("  2. Choose location (opens save dialog)")
    save_choice = get_input("Enter 1 or 2", "1")
    if save_choice == "2":
        output_path = pick_output_file(default_output)
        if not output_path:
            print("Using default location.")
            output_path = default_output
    else:
        output_path = default_output

    print(f"\n▶ Converting: {path.name}")
    print(f"  Voice: {voice}")
    if translate_to:
        print(f"  Translate to: {translate_to}")
    print(f"  Output: {output_path}\n")

    return str(path), output_path, voice, translate_to or None


async def list_all_voices():
    """List all available Edge TTS voices."""
    print("\nAvailable voices (first 50):")
    voices = await edge_tts.list_voices()
    for i, v in enumerate(voices[:50], 1):
        print(f"  {i:2}. {v['ShortName']} – {v['FriendlyName']}")
    print("  ... (use voice ID directly in command line for others)\n")


def main():
    """Main entry point - supports both interactive and command-line mode."""
    # Command-line mode: pass through to original script (e.g. run.py doc.pdf -v x, or run.py --list-voices)
    if len(sys.argv) > 1:
        from pdf_to_audiobook import main as converter_main
        converter_main()
        return

    # Interactive mode (no arguments)
    try:
        input_path, output_path, voice, translate_to = interactive_mode()
    except KeyboardInterrupt:
        print("\nCancelled.")
        sys.exit(0)

    try:
        converter = TextToAudiobook(
            input_path,
            output_path=output_path,
            voice=voice,
            translate_to=translate_to,
        )
        asyncio.run(converter.convert())
    except Exception as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
