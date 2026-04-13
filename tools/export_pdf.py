#!/usr/bin/env python3
"""
PDF Export Tool
Converts .pptx to PDF using LibreOffice headless.
Falls back gracefully if LibreOffice is not installed.
"""

import argparse
import os
import shutil
import subprocess
import sys

DEFAULT_INPUT = ".tmp/youtube_research.pptx"
DEFAULT_OUTPUT = ".tmp/youtube_research.pdf"

LIBREOFFICE_PATHS = [
    "/Applications/LibreOffice.app/Contents/MacOS/soffice",
    "libreoffice",
    "soffice",
]


def find_libreoffice():
    """Find LibreOffice binary on the system."""
    for path in LIBREOFFICE_PATHS:
        if os.path.isfile(path):
            return path
        found = shutil.which(path)
        if found:
            return found
    return None


def convert_to_pdf(input_path, output_path):
    """Convert .pptx to PDF using LibreOffice headless."""
    lo_binary = find_libreoffice()
    if not lo_binary:
        print("WARNING: LibreOffice not found. Install with: brew install --cask libreoffice")
        print("  Skipping PDF conversion — .pptx file is still available.")
        return None

    output_dir = os.path.dirname(output_path) or "."
    os.makedirs(output_dir, exist_ok=True)

    print(f"Converting to PDF using: {lo_binary}")
    result = subprocess.run(
        [lo_binary, "--headless", "--convert-to", "pdf", "--outdir", output_dir, input_path],
        capture_output=True, text=True, timeout=120
    )

    if result.returncode != 0:
        print(f"ERROR: LibreOffice conversion failed:\n{result.stderr}")
        return None

    # LibreOffice outputs to same directory with .pdf extension
    generated_name = os.path.splitext(os.path.basename(input_path))[0] + ".pdf"
    generated_path = os.path.join(output_dir, generated_name)

    if generated_path != output_path and os.path.exists(generated_path):
        os.rename(generated_path, output_path)

    if os.path.exists(output_path):
        size_mb = os.path.getsize(output_path) / (1024 * 1024)
        print(f"PDF exported: {output_path} ({size_mb:.1f} MB)")
        return output_path

    print("ERROR: PDF file was not created")
    return None


def main():
    parser = argparse.ArgumentParser(description="Convert .pptx to PDF")
    parser.add_argument("--input", default=DEFAULT_INPUT)
    parser.add_argument("--output", default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    if not os.path.exists(args.input):
        print(f"ERROR: Input file not found: {args.input}")
        sys.exit(1)

    result = convert_to_pdf(args.input, args.output)
    if result:
        print("PDF conversion successful!")
    else:
        print("PDF conversion skipped or failed. The .pptx file can be used directly.")
        sys.exit(0)


if __name__ == "__main__":
    main()
