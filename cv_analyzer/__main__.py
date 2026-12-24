"""Try the CV Analyzer on your own files:

    python -m cv_analyzer cv.pdf [more files...]     # full analysis: sections + skills + unmatched terms
    python -m cv_analyzer cv.docx --extract          # Stage 1 only: extraction JSON
    python -m cv_analyzer cv.pdf --text              # the extracted text only
"""

from __future__ import annotations

import argparse
import json
import sys

from cv_analyzer import CVProcessingError, extract_text_from_path
from cv_analyzer.analyzer import analyze_text


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m cv_analyzer")
    parser.add_argument("files", nargs="+")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--text", action="store_true", help="print only the extracted text")
    mode.add_argument("--extract", action="store_true", help="print only the extraction result")
    args = parser.parse_args()

    status = 0
    for path in args.files:
        print(f"===== {path}", file=sys.stderr)
        try:
            extraction = extract_text_from_path(path)
        except CVProcessingError as exc:
            print(json.dumps(exc.to_envelope(), ensure_ascii=False, indent=2))
            status = 1
            continue
        except OSError as exc:
            print(f"cannot read file: {exc}", file=sys.stderr)
            status = 1
            continue
        if args.text:
            print(extraction.text)
        elif args.extract:
            print(json.dumps({"success": True, "data": extraction.to_dict()}, ensure_ascii=False, indent=2))
        else:
            analysis = analyze_text(extraction.text, extraction=extraction)
            print(json.dumps({"success": True, "data": analysis.to_dict()}, ensure_ascii=False, indent=2))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
