#!/usr/bin/env python3
"""Clean the .tmp/ directory for a fresh pipeline run.

Usage:
    python tools/clean_tmp.py              # Remove all temp files
    python tools/clean_tmp.py --keep-pdf   # Keep generated PDFs, remove everything else
"""

import argparse
import glob
import os

TMP_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".tmp")


def clean_tmp(keep_pdf: bool = False):
    if not os.path.exists(TMP_DIR):
        os.makedirs(TMP_DIR)
        print(f"Created {TMP_DIR}")
        return

    files = glob.glob(os.path.join(TMP_DIR, "*"))
    removed = 0
    kept = 0

    for f in files:
        if os.path.isfile(f):
            if keep_pdf and f.endswith(".pdf"):
                kept += 1
                continue
            os.remove(f)
            removed += 1

    print(f"Cleaned .tmp/: {removed} files removed, {kept} files kept")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Clean the .tmp/ directory")
    parser.add_argument("--keep-pdf", action="store_true", help="Keep PDF files")
    args = parser.parse_args()
    clean_tmp(keep_pdf=args.keep_pdf)
