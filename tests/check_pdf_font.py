"""Exit 0 when the PDF names the font (plain or inside a compressed stream): check_pdf_font.py FILE NAME."""
import re
import sys
import zlib

raw = open(sys.argv[1], "rb").read()
blobs = [raw]
for s in re.findall(rb"stream\r?\n(.*?)endstream", raw, re.S):
    try:
        blobs.append(zlib.decompressobj().decompress(s))
    except zlib.error:
        pass
sys.exit(0 if any(sys.argv[2].encode() in b for b in blobs) else 1)
