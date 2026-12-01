#!/usr/bin/env bash
# render_pdf.sh — render any HTML to A4 PDF via headless Chrome.
# Usage: scripts/render_pdf.sh <input.html> <output.pdf>
#
# This box has no pandoc/xelatex/wkhtmltopdf, but google-chrome is
# reliably present at /usr/bin/google-chrome. Use this script for
# Anschreiben and Lebenslauf (or anything else HTML→PDF).
#
# Layout knobs that matter:
#   - @page size: A4
#   - @page margin: keep tight (1.4cm top / 0.8cm bottom for one-pagers)
#   - No headers/footers (--print-to-pdf-no-header)

set -euo pipefail

if [[ $# -ne 2 ]]; then
  echo "usage: $0 <input.html> <output.pdf>" >&2
  exit 2
fi

INPUT="$1"
OUTPUT="$2"

if [[ ! -f "$INPUT" ]]; then
  echo "error: input not found: $INPUT" >&2
  exit 3
fi

mkdir -p "$(dirname "$OUTPUT")"

# Use file:// URL so relative refs (e.g. linked CSS/images) work
google-chrome \
  --headless \
  --disable-gpu \
  --no-sandbox \
  --print-to-pdf="$OUTPUT" \
  --print-to-pdf-no-header \
  --no-pdf-header-footer \
  "file://$(realpath "$INPUT")"

echo "rendered: $OUTPUT"