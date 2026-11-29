#!/usr/bin/env bash
# Rebuild the participant manual PDF from its HTML source, with a local Chrome, Edge or Brave.
#   ./maintainer/manual/build.sh   (writes workshop/hephaestus-getting-started.pdf)
# Edit hephaestus-getting-started.html first. Screenshots live in img/.
cd "$(dirname "$0")" || exit 1

src="hephaestus-getting-started.html"
out="../../workshop/hephaestus-getting-started.pdf"

browser=""
for b in "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
         "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge" \
         "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser" \
         "$(command -v google-chrome 2>/dev/null)" "$(command -v chromium 2>/dev/null)"; do
  if [ -n "$b" ] && [ -x "$b" ]; then browser="$b"; break; fi
done
if [ -z "$browser" ]; then
  echo "No Chrome, Edge or Brave found. Open $src in a browser and use Print, Save as PDF (A4, no headers)."
  exit 1
fi

profile="$(mktemp -d)"
"$browser" --headless=new --disable-gpu --no-pdf-header-footer --user-data-dir="$profile" \
  --print-to-pdf="$(cd ../../workshop && pwd)/hephaestus-getting-started.pdf" "file://$PWD/$src" 2>/dev/null
rm -rf "$profile"

if [ -f "$out" ]; then echo "Made workshop/hephaestus-getting-started.pdf"; else echo "No PDF was made."; exit 1; fi
