"""
Diagnose what text is extracted from the user's qpaper.pdf
and show what patterns the current regex finds.
"""
import re
import sys
from pypdf import PdfReader

pdf_path = "qpaper.pdf"

try:
    reader = PdfReader(pdf_path)
except Exception as e:
    print(f"Cannot open {pdf_path}: {e}")
    sys.exit(1)

text = ""
for i, page in enumerate(reader.pages):
    t = page.extract_text()
    if t:
        text += t
    print(f"--- Page {i+1} ({len(t or '')} chars) ---")
    print(t or "(empty)")
    print()

print("="*60)
print(f"TOTAL TEXT: {len(text)} chars")
print("="*60)
print("\nFIRST 2000 CHARS OF COMBINED TEXT:")
print(text[:2000])

# Show what the current regex matches
print("\n" + "="*60)
print("REGEX MATCHES (current extractor):")
print("="*60)
pattern = re.compile(
    r'^(?:Q\s*)?(?P<num>\d{1,2})[.):]?\s*(?P<qtext>.{10,})',
    re.MULTILINE | re.IGNORECASE
)
matches = pattern.findall(text)
print(f"Found {len(matches)} potential question lines:")
for i, (num, qtext) in enumerate(matches[:20]):
    print(f"  [{num}] {qtext[:100]}")
