#!/usr/bin/env python3
"""
PDF/JSON zu Audiobook Konverter
Konvertiert PDF-Dateien oder JSON-Dateien in Audiobooks (MP3)

JSON-Format-Beispiele:
  {"text": "Dein Text hier"}
  {"content": "Dein Text hier"}
  ["Text 1", "Text 2", "Text 3"]
  "Einfacher Text-String"
"""

import os
import sys
import argparse
from pathlib import Path
import pdfplumber
import edge_tts
import asyncio
from typing import Optional
import tempfile
import shutil
import numpy as np
from PIL import Image
import json
import re

# Translation-Import (optional)
try:
    from deep_translator import GoogleTranslator
    TRANSLATION_AVAILABLE = True
except ImportError:
    TRANSLATION_AVAILABLE = False

# Alternative PDF-Bibliothek (PyMuPDF) für bessere Textextraktion
try:
    import fitz  # PyMuPDF
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False

# OCR-Imports (optional, falls nicht verfügbar)
# Versuche zuerst EasyOCR (reine Python, keine System-Abhängigkeiten)
try:
    import easyocr
    EASYOCR_AVAILABLE = True
except ImportError:
    EASYOCR_AVAILABLE = False

# Fallback: Tesseract (benötigt System-Installation)
try:
    from pdf2image import convert_from_path
    import pytesseract
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False

OCR_AVAILABLE = EASYOCR_AVAILABLE or TESSERACT_AVAILABLE


class TextToAudiobook:
    def __init__(self, input_path: str, output_path: Optional[str] = None, voice: str = "de-DE-KatjaNeural", force_ocr: bool = False, translate_to: Optional[str] = None):
        """
        Initialisiert den Text-zu-Audiobook Konverter
        
        Args:
            input_path: Pfad zur PDF- oder JSON-Datei
            output_path: Pfad für die Ausgabedatei (optional)
            voice: Stimme für Text-to-Speech (Standard: de-DE-KatjaNeural)
            force_ocr: Erzwingt OCR auch wenn Text direkt extrahiert werden kann (nur für PDFs)
            translate_to: Übersetzt Text in diese Sprache (z.B. 'de' für Deutsch, 'en' für Englisch)
        """
        self.input_path = Path(input_path)
        if not self.input_path.exists():
            raise FileNotFoundError(f"Datei nicht gefunden: {input_path}")
        
        # Erkenne Dateityp
        self.file_type = self.input_path.suffix.lower()
        
        if output_path:
            self.output_path = Path(output_path)
        else:
            # Standard: gleicher Name wie Eingabedatei, aber mit .mp3 Endung
            self.output_path = self.input_path.with_suffix('.mp3')
        
        self.voice = voice
        self.force_ocr = force_ocr
        self.translate_to = translate_to
        self.text_chunks = []
    
    def extract_text_from_json(self) -> str:
        """Extrahiert Text aus einer JSON-Datei"""
        print(f"Lese JSON: {self.input_path}")
        
        try:
            with open(self.input_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Verschiedene JSON-Strukturen unterstützen
            text_parts = []
            
            # Wenn es ein String ist
            if isinstance(data, str):
                text_parts.append(data)
            
            # Wenn es ein Dictionary ist
            elif isinstance(data, dict):
                # Versuche verschiedene häufige Schlüssel
                for key in ['text', 'content', 'body', 'message', 'description', 'transcript']:
                    if key in data and isinstance(data[key], str):
                        text_parts.append(data[key])
                
                # Falls kein bekannter Schlüssel, durchsuche rekursiv
                if not text_parts:
                    text_parts = self._extract_text_from_dict(data)
            
            # Wenn es eine Liste ist
            elif isinstance(data, list):
                for item in data:
                    if isinstance(item, str):
                        text_parts.append(item)
                    elif isinstance(item, dict):
                        text_parts.extend(self._extract_text_from_dict(item))
            
            if not text_parts:
                raise Exception("Kein Text in der JSON-Datei gefunden!")
            
            result = "\n\n".join(text_parts)
            print(f"Text erfolgreich aus JSON extrahiert: {len(result)} Zeichen")
            return result
            
        except json.JSONDecodeError as e:
            raise Exception(f"Ungültige JSON-Datei: {str(e)}")
        except Exception as e:
            raise Exception(f"Fehler beim Lesen der JSON-Datei: {str(e)}")
    
    def _extract_text_from_dict(self, data: dict) -> list:
        """Hilfsfunktion zum rekursiven Extrahieren von Text aus einem Dictionary"""
        text_parts = []
        for key, value in data.items():
            if isinstance(value, str) and value.strip():
                text_parts.append(value)
            elif isinstance(value, dict):
                text_parts.extend(self._extract_text_from_dict(value))
            elif isinstance(value, list):
                for item in value:
                    if isinstance(item, str):
                        text_parts.append(item)
                    elif isinstance(item, dict):
                        text_parts.extend(self._extract_text_from_dict(item))
        return text_parts
    
    def extract_text_from_pdf(self) -> str:
        """Extrahiert Text aus der PDF-Datei (direkt oder mit OCR)"""
        print(f"Lese PDF: {self.input_path}")
        
        # Wenn OCR erzwungen wird, überspringe direkte Extraktion
        if self.force_ocr:
            print("OCR wird erzwungen...")
            if not OCR_AVAILABLE:
                error_msg = "OCR-Bibliotheken nicht installiert!\n"
                if not EASYOCR_AVAILABLE:
                    error_msg += "Installiere EasyOCR (empfohlen): pip install easyocr\n"
                if not TESSERACT_AVAILABLE:
                    error_msg += "Oder installiere Tesseract: pip install pdf2image pytesseract\n"
                raise Exception(error_msg)
            return self.extract_text_with_ocr()
        
        full_text = []
        
        # Versuche zuerst direkte Textextraktion mit pdfplumber
        try:
            with pdfplumber.open(self.input_path) as pdf:
                total_pages = len(pdf.pages)
                print(f"Gefunden: {total_pages} Seiten")
                
                for i, page in enumerate(pdf.pages, 1):
                    print(f"Verarbeite Seite {i}/{total_pages}...", end='\r')
                    text = page.extract_text()
                    if text:
                        full_text.append(text)
                
                extracted_text = "\n\n".join(full_text)
                
                # Wenn Text gefunden wurde, verwende ihn
                if extracted_text and extracted_text.strip():
                    print(f"\nText erfolgreich extrahiert!")
                    return extracted_text
        
        except Exception as e:
            print(f"\nWarnung bei direkter Textextraktion (pdfplumber): {str(e)}")
        
        # Versuche alternative Methode mit PyMuPDF
        if (not full_text or not "\n\n".join(full_text).strip()) and PYMUPDF_AVAILABLE:
            print(f"\nVersuche alternative Textextraktion mit PyMuPDF...")
            try:
                doc = fitz.open(self.input_path)
                total_pages = len(doc)
                print(f"Gefunden: {total_pages} Seiten")
                
                import sys
                from io import StringIO
                
                for i, page in enumerate(doc, 1):
                    if i % 10 == 0 or i == 1:
                        print(f"Verarbeite Seite {i}/{total_pages}...", end='\r')
                    try:
                        # Unterdrücke stderr während get_text() um zlib-Fehler zu verstecken
                        old_stderr = sys.stderr
                        sys.stderr = StringIO()
                        try:
                            text = page.get_text()
                        finally:
                            sys.stderr = old_stderr
                        
                        if text and text.strip():
                            full_text.append(text)
                    except Exception:
                        # Überspringe fehlerhafte Seiten stumm
                        continue
                
                doc.close()
                
                extracted_text = "\n\n".join(full_text)
                if extracted_text and extracted_text.strip():
                    print(f"\nText erfolgreich mit PyMuPDF extrahiert!")
                    return extracted_text
            except Exception as e:
                print(f"\nWarnung bei PyMuPDF-Extraktion: {str(e)}")
        
        # Falls kein Text gefunden wurde, versuche OCR
        if not full_text or not "\n\n".join(full_text).strip():
            print(f"\nKein Text direkt gefunden. Versuche OCR (Text-Erkennung)...")
            if not OCR_AVAILABLE:
                error_msg = "OCR-Bibliotheken nicht installiert!\n"
                if not EASYOCR_AVAILABLE:
                    error_msg += "Installiere EasyOCR (empfohlen, keine System-Abhängigkeiten):\n"
                    error_msg += "  pip install easyocr\n"
                if not TESSERACT_AVAILABLE:
                    error_msg += "\nOder installiere Tesseract:\n"
                    error_msg += "  pip install pdf2image pytesseract\n"
                    error_msg += "  macOS: brew install tesseract poppler\n"
                raise Exception(error_msg)
            return self.extract_text_with_ocr()
        
        return "\n\n".join(full_text)
    
    def extract_text_with_ocr(self) -> str:
        """Extrahiert Text aus PDF mit OCR (für gescannte PDFs)"""
        print("Starte OCR-Text-Erkennung...")
        print("Hinweis: Dies kann bei großen PDFs einige Zeit dauern.")
        
        # Verwende EasyOCR falls verfügbar (keine System-Abhängigkeiten)
        if EASYOCR_AVAILABLE:
            return self.extract_text_with_easyocr()
        
        # Fallback zu Tesseract
        if TESSERACT_AVAILABLE:
            return self.extract_text_with_tesseract()
        
        raise Exception("Keine OCR-Bibliothek verfügbar!")
    
    def extract_text_with_easyocr(self) -> str:
        """Extrahiert Text mit EasyOCR (reine Python-Lösung)"""
        print("Verwende EasyOCR (reine Python, keine System-Abhängigkeiten)...")
        
        if not PYMUPDF_AVAILABLE:
            raise Exception("PyMuPDF benötigt für EasyOCR. Installiere mit: pip install PyMuPDF")
        
        # Initialisiere EasyOCR Reader (Englisch + Deutsch)
        print("Initialisiere EasyOCR (beim ersten Mal werden Modelle heruntergeladen - kann einige Minuten dauern)...")
        reader = easyocr.Reader(['en', 'de'], gpu=False)
        
        # Öffne PDF mit PyMuPDF
        doc = fitz.open(self.input_path)
        total_pages = len(doc)
        print(f"Verarbeite {total_pages} Seiten mit EasyOCR...")
        
        import sys
        from io import StringIO
        
        full_text = []
        for i, page in enumerate(doc, 1):
            if i % 10 == 0 or i == 1:
                print(f"OCR Seite {i}/{total_pages}...", end='\r')
            
            try:
                # Unterdrücke stderr während Bild-Rendering um zlib-Fehler zu verstecken
                old_stderr = sys.stderr
                sys.stderr = StringIO()
                try:
                    # Rendere Seite als Bild (300 DPI für gute Qualität)
                    mat = fitz.Matrix(300/72, 300/72)  # 300 DPI
                    pix = page.get_pixmap(matrix=mat)
                finally:
                    sys.stderr = old_stderr
                
                # Konvertiere zu numpy-Array für EasyOCR
                import numpy as np
                from PIL import Image
                import io
                
                # Konvertiere Pixmap zu PIL Image
                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                # Konvertiere zu numpy-Array
                img_array = np.array(img)
                
                # Führe OCR durch
                try:
                    results = reader.readtext(img_array)
                    # Kombiniere alle erkannten Texte
                    page_text = "\n".join([result[1] for result in results])
                    if page_text and page_text.strip():
                        full_text.append(page_text)
                except Exception:
                    # Überspringe OCR-Fehler für diese Seite stumm
                    continue
            except Exception:
                # Überspringe fehlerhafte Seiten (z.B. zlib-Fehler) stumm
                continue
        
        doc.close()
        print(f"\nOCR abgeschlossen!")
        return "\n\n".join(full_text)
    
    def extract_text_with_tesseract(self) -> str:
        """Extrahiert Text mit Tesseract OCR (benötigt System-Installation)"""
        print("Verwende Tesseract OCR...")
        
        temp_dir = None
        try:
            # Erstelle temporäres Verzeichnis für Bilder
            temp_dir = tempfile.mkdtemp()
            
            # Konvertiere PDF-Seiten zu Bildern
            print("Konvertiere PDF-Seiten zu Bildern...")
            images = convert_from_path(
                str(self.input_path),
                dpi=300,  # Hohe Auflösung für bessere OCR-Qualität
                output_folder=temp_dir,
                fmt='png'
            )
            
            total_pages = len(images)
            print(f"Verarbeite {total_pages} Seiten mit Tesseract OCR...")
            
            full_text = []
            for i, image in enumerate(images, 1):
                print(f"OCR Seite {i}/{total_pages}...", end='\r')
                # Führe OCR durch
                text = pytesseract.image_to_string(image, lang='eng+deu')  # Englisch + Deutsch
                if text and text.strip():
                    full_text.append(text)
            
            print(f"\nOCR abgeschlossen!")
            return "\n\n".join(full_text)
        
        except Exception as e:
            raise Exception(f"Fehler bei Tesseract OCR: {str(e)}")
        
        finally:
            # Räume temporäres Verzeichnis auf
            if temp_dir and os.path.exists(temp_dir):
                shutil.rmtree(temp_dir)
    
    def translate_text(self, text: str, target_lang: str) -> str:
        """Übersetzt Text in die Zielsprache"""
        if not TRANSLATION_AVAILABLE:
            raise Exception(
                "Übersetzungs-Bibliothek nicht installiert!\n"
                "Installiere mit: pip install deep-translator"
            )
        
        print(f"Übersetze Text nach {target_lang}...")
        print("Hinweis: Dies kann bei langen Texten einige Zeit dauern.")
        
        # Teile Text in Chunks für Übersetzung (Google Translator hat Limits)
        max_chunk_size = 4500  # Sicher unter 5000 Zeichen Limit
        chunks = self.split_text_into_chunks(text, max_chunk_size)
        
        translated_chunks = []
        for i, chunk in enumerate(chunks, 1):
            print(f"Übersetze Chunk {i}/{len(chunks)}...", end='\r')
            try:
                # Versuche automatische Spracherkennung (source='auto')
                translator = GoogleTranslator(source='auto', target=target_lang)
                translated = translator.translate(chunk)
                translated_chunks.append(translated)
            except Exception as e:
                print(f"\nWarnung bei Chunk {i}: {str(e)}")
                # Falls Übersetzung fehlschlägt, verwende Original
                translated_chunks.append(chunk)
        
        print(f"\nÜbersetzung abgeschlossen!")
        return "\n\n".join(translated_chunks)
    
    def clean_text(self, text: str) -> str:
        """Bereinigt den Text für bessere Sprachausgabe und flüssigen Redefluss"""
        # Ersetze Tabs durch Leerzeichen
        text = text.replace('\t', ' ')
        
        # Ersetze alle Arten von Whitespace-Zeichen (außer Zeilenumbrüchen) durch normale Leerzeichen
        text = re.sub(r'[ \u00A0\u1680\u2000-\u200B\u202F\u205F\u3000]+', ' ', text)
        
        # Markiere Absätze: Mehrere aufeinanderfolgende Zeilenumbrüche (2+) werden zu einem Platzhalter
        # Einzelne Zeilenumbrüche werden später zu Leerzeichen
        text = re.sub(r'\n{2,}', ' __PARAGRAPH__ ', text)
        text = text.replace('\n', ' ')  # Einzelne Zeilenumbrüche zu Leerzeichen
        
        # Reduziere mehrere aufeinanderfolgende Leerzeichen zu einem
        text = re.sub(r' +', ' ', text)
        
        # Ersetze Absatz-Platzhalter durch doppelten Zeilenumbruch (für natürliche Pausen)
        text = text.replace(' __PARAGRAPH__ ', '\n\n')
        
        # Entferne Leerzeichen am Anfang und Ende jeder Zeile
        lines = text.split('\n')
        cleaned_lines = []
        
        for line in lines:
            line = line.strip()
            if line:
                # Reduziere mehrere Leerzeichen innerhalb der Zeile zu einem
                line = re.sub(r' +', ' ', line)
                cleaned_lines.append(line)
        
        # Kombiniere wieder: Zeilen mit Leerzeichen, Absätze mit doppeltem Zeilenumbruch
        result = '\n\n'.join(cleaned_lines)
        
        # Finale Bereinigung: Reduziere mehrere Leerzeichen zu einem
        result = re.sub(r' +', ' ', result)
        
        # Entferne führende und abschließende Leerzeichen
        result = result.strip()
        
        return result
    
    def split_text_into_chunks(self, text: str, max_chars: int = 5000) -> list:
        """Teilt Text in kleinere Chunks für die Verarbeitung"""
        # Teile nach Absätzen, aber nicht größer als max_chars
        paragraphs = text.split('\n\n')
        chunks = []
        current_chunk = ""
        
        for para in paragraphs:
            if len(current_chunk) + len(para) + 2 <= max_chars:
                if current_chunk:
                    current_chunk += "\n\n" + para
                else:
                    current_chunk = para
            else:
                if current_chunk:
                    chunks.append(current_chunk)
                current_chunk = para
        
        if current_chunk:
            chunks.append(current_chunk)
        
        return chunks
    
    async def text_to_speech_chunk(self, text: str, chunk_index: int, total_chunks: int) -> bytes:
        """Konvertiert einen Text-Chunk zu Audio"""
        print(f"Konvertiere Chunk {chunk_index + 1}/{total_chunks}...", end='\r')
        
        try:
            communicate = edge_tts.Communicate(text, self.voice)
            audio_data = b""
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    audio_data += chunk["data"]
            return audio_data
        except Exception as e:
            print(f"\nFehler bei Chunk {chunk_index + 1}: {str(e)}")
            return b""
    
    async def convert_to_audio(self, text: str):
        """Konvertiert den gesamten Text zu Audio"""
        print(f"Starte Text-to-Speech Konvertierung...")
        print(f"Verwende Stimme: {self.voice}")
        
        # Teile Text in Chunks
        chunks = self.split_text_into_chunks(text)
        print(f"Text in {len(chunks)} Chunks aufgeteilt")
        
        # Konvertiere alle Chunks
        audio_chunks = []
        for i, chunk in enumerate(chunks):
            audio_data = await self.text_to_speech_chunk(chunk, i, len(chunks))
            if audio_data:
                audio_chunks.append(audio_data)
        
        # Kombiniere alle Audio-Chunks
        print(f"\nKombiniere Audio-Chunks...")
        combined_audio = b"".join(audio_chunks)
        
        # Speichere als MP3
        print(f"Speichere Audiobook: {self.output_path}")
        with open(self.output_path, "wb") as f:
            f.write(combined_audio)
        
        print(f"✓ Fertig! Audiobook gespeichert: {self.output_path}")
        file_size = os.path.getsize(self.output_path) / (1024 * 1024)  # MB
        print(f"  Dateigröße: {file_size:.2f} MB")
    
    async def convert(self):
        """Hauptmethode für die Konvertierung"""
        # Extrahiere Text je nach Dateityp
        if self.file_type == '.json':
            text = self.extract_text_from_json()
        elif self.file_type == '.pdf':
            text = self.extract_text_from_pdf()
        else:
            raise Exception(f"Nicht unterstützter Dateityp: {self.file_type}\nUnterstützt: .pdf, .json")
        
        if not text or not text.strip():
            raise Exception("Kein Text gefunden!")
        
        # Bereinige Text
        text = self.clean_text(text)
        print(f"Textlänge: {len(text)} Zeichen")
        
        # Übersetze Text falls gewünscht
        if self.translate_to:
            text = self.translate_text(text, self.translate_to)
            print(f"Textlänge nach Übersetzung: {len(text)} Zeichen")
        
        # Konvertiere zu Audio
        await self.convert_to_audio(text)
    
    @staticmethod
    async def list_available_voices(language: str = "de"):
        """Listet verfügbare Stimmen auf"""
        print(f"Verfügbare Stimmen für '{language}':")
        voices = await edge_tts.list_voices()
        
        for voice in voices:
            if language.lower() in voice["Locale"].lower():
                print(f"  - {voice['ShortName']}: {voice['FriendlyName']}")


# Alias für Rückwärtskompatibilität
PDFToAudiobook = TextToAudiobook


def main():
    parser = argparse.ArgumentParser(
        description="Konvertiert PDF- oder JSON-Dateien in Audiobooks (MP3)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Beispiele:
  python pdf_to_audiobook.py dokument.pdf
  python pdf_to_audiobook.py text.json
  python pdf_to_audiobook.py dokument.pdf -o ausgabe.mp3
  python pdf_to_audiobook.py text.json -v en-US-AriaNeural
  python pdf_to_audiobook.py english_text.json --translate-to de
  python pdf_to_audiobook.py --list-voices
        """
    )
    
    parser.add_argument(
        "input_path",
        nargs="?",
        help="Pfad zur PDF- oder JSON-Datei"
    )
    
    parser.add_argument(
        "-o", "--output",
        help="Ausgabepfad für das Audiobook (Standard: Eingabedatei-Name mit .mp3 Endung)"
    )
    
    parser.add_argument(
        "-v", "--voice",
        default="de-DE-KatjaNeural",
        help="Stimme für Text-to-Speech (Standard: de-DE-KatjaNeural)"
    )
    
    parser.add_argument(
        "--list-voices",
        action="store_true",
        help="Listet alle verfügbaren deutschen Stimmen auf"
    )
    
    parser.add_argument(
        "--force-ocr",
        action="store_true",
        help="Erzwingt OCR auch wenn Text direkt extrahiert werden kann"
    )
    
    parser.add_argument(
        "--translate-to",
        help="Übersetzt Text in die angegebene Sprache (z.B. 'de' für Deutsch, 'en' für Englisch, 'fr' für Französisch)"
    )
    
    args = parser.parse_args()
    
    if args.list_voices:
        asyncio.run(TextToAudiobook.list_available_voices("de"))
        return
    
    if not args.input_path:
        parser.print_help()
        print("\n❌ Fehler: Eingabedatei-Pfad ist erforderlich!")
        sys.exit(1)
    
    try:
        converter = TextToAudiobook(args.input_path, args.output, args.voice, args.force_ocr, args.translate_to)
        asyncio.run(converter.convert())
    except Exception as e:
        print(f"\n❌ Fehler: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()

