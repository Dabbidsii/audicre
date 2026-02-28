# Audiobook Creator

Convert PDF or JSON files to audiobooks (MP3) using high-quality text-to-speech.

## For Recipients (easiest)

1. Put the **AudiobookCreator** folder anywhere (e.g. Desktop)
2. **Double-click** `Audiobook Creator.command`
3. First run: It will install required packages (1–2 min). After that it starts immediately.
4. Select your PDF in the file picker, choose voice and language – done.

No Terminal, no typing. Python must be installed (macOS usually has it).

## Manual Start (Terminal)

### 1. Install dependencies (first time only)

```bash
pip3 install -r requirements.txt
```

### 2. Run

```bash
python3 run.py
```

> **Note:** On macOS/Linux use `python3`. On Windows you may need `python` or `py`.

You'll be asked for:
- **File** – Path to your PDF or JSON
- **Voice** – Choose from German, English, French, Spanish voices
- **Language** – Optional: translate text before converting (e.g. English → German)
- **Output** – Where to save the MP3 (default: same name as input)

**Command-line mode** (for scripts or automation):

```bash
# Basic conversion
python3 run.py document.pdf

# With voice and translation
python3 run.py document.pdf -v de-DE-KatjaNeural --translate-to de

# Custom output file
python3 run.py document.pdf -o my_audiobook.mp3

# List all available voices
python3 run.py --list-voices
```

## Sharing

1. Zip the entire `AudiobookCreator` folder
2. Send the ZIP
3. Recipient: Unzip, put folder on Desktop (or anywhere), double-click `Audiobook Creator.command`

## Supported

- **Input:** PDF, JSON (PDFs with selectable text)
- **Output:** MP3
- **Voices:** German, English (US/UK), French, Spanish, and more
- **Translation:** Optional (via Google Translate)

**Scanned PDFs:** If you get an OCR error, run `pip3 install easyocr` for scanned document support.
