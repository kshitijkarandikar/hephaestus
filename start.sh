#!/usr/bin/env bash
# One command to get started on Mac and Linux:   ./start.sh
#   ./start.sh            pick an AI tool and start it in this folder
#   ./start.sh claude     start Claude Code (also: codex, gemini, antigravity)
#   ./start.sh pack       make outputs/pack.md for a chat window (no AI tool needed)
cd "$(dirname "$0")" || exit 1

PROMPT_SETUP="Read setup/BOOTSTRAP.md and do the first run of this kit."
PROMPT_NORMAL="What can you do in this folder?"
# Look for the real first-run entry (its notes field), not a logged command that mentions it.
if grep -qs '"notes": "First run, kit is healthy"' worklog/*.json; then PROMPT="$PROMPT_NORMAL"; else PROMPT="$PROMPT_SETUP"; fi
# Without Python the kit's tools are off. The assistant still works with the files, in a limited way.
HAS_PY=""
for p in python3 python; do
  command -v "$p" >/dev/null 2>&1 && "$p" -c 'import sys; sys.exit(0 if sys.version_info[0]==3 else 1)' 2>/dev/null && HAS_PY=1 && break
done
if [ -z "$HAS_PY" ]; then
  PROMPT="Read setup/BOOTSTRAP.md, the part 'Without Python', and tell me what you can and cannot do in this folder."
  echo "Note: Python 3 is not installed. The kit works in a limited way: no security check, work log, calculator, PDF or Google."
  echo "Install it for the full kit. Mac: xcode-select --install   Windows: winget install Python.Python.3.12"
fi

if [ "$1" = "pack" ]; then
  mkdir -p outputs
  {
    printf '# PACK: paste or upload this once at the start of a chat\n\nYou have no file access. Everything you need is below. When a task matches a skill, follow that skill'"'"'s steps. Output files as text I can copy.\n\n'
    for f in AGENTS.md security/policy.md context/business.md context/rates.csv context/clients.csv context/invoices-log.csv skills/*/SKILL.md; do
      case "$f" in skills/make-it-mine/*) continue ;; esac  # needs file access, not for a chat window
      printf '## FILE: %s\n' "$f"; cat "$f"; printf '\n'
    done
  } > outputs/pack.md
  echo "Made outputs/pack.md. Upload it to a Project or Gem, or paste it as your first message. See integrations/chat-only.md."
  exit 0
fi

# The Codex desktop app (inside ChatGPT.app, or a standalone Codex.app) ships the codex
# command but does not put it on PATH. Use the bundled one when no codex is on PATH.
if ! command -v codex >/dev/null 2>&1; then
  for d in /Applications/ChatGPT.app /Applications/Codex.app "$HOME/Applications/ChatGPT.app" "$HOME/Applications/Codex.app"; do
    if [ -x "$d/Contents/Resources/codex-cli/bin/codex" ]; then PATH="$d/Contents/Resources/codex-cli/bin:$PATH"; break; fi
  done
fi

# Antigravity is a desktop app. Find its app bundle (Mac) or its command (Linux).
has_antigravity() {
  command -v antigravity >/dev/null 2>&1 && return 0
  [ -d /Applications/Antigravity.app ] || [ -d "$HOME/Applications/Antigravity.app" ]
}

tools=""
for t in claude codex gemini; do command -v "$t" >/dev/null 2>&1 && tools="$tools $t"; done
has_antigravity && tools="$tools antigravity"

launch() {
  echo
  echo "Starting $1 in this folder."
  [ "$PROMPT" = "$PROMPT_SETUP" ] && echo "First run: the AI checks the kit (about a minute)."
  echo "If it does not start by itself, type:  $PROMPT"
  echo
  case "$1" in
    antigravity)
      # A desktop app cannot take a first message, so open the folder and copy the message.
      if command -v pbcopy >/dev/null 2>&1; then printf '%s' "$PROMPT" | pbcopy; echo "The message is copied. Paste it into the Antigravity agent panel."; fi
      if command -v antigravity >/dev/null 2>&1; then antigravity "$PWD"; else open -a Antigravity "$PWD"; fi
      exit 0 ;;
    claude|codex) exec "$1" "$PROMPT" ;;
    *) exec "$1" ;;
  esac
}

if [ -n "$1" ]; then
  case "$1" in claude|codex|gemini|antigravity) ;; *) echo "Unknown option: $1"; exit 1;; esac
  if [ "$1" = antigravity ]; then has_antigravity; else command -v "$1" >/dev/null 2>&1; fi \
    || { echo "$1 is not installed. See the install links below."; tools=""; }
  [ -n "$tools" ] && launch "$1"
fi

if [ -n "$tools" ]; then
  echo "Found:$tools"
  set -- $tools
  if [ $# -eq 1 ]; then launch "$1"; fi
  echo "Which one?"
  select t in "$@" quit; do
    [ "$t" = "quit" ] && exit 0
    [ -n "$t" ] && launch "$t"
  done
  exit 0
fi

cat <<'MSG'
No AI tool found. Install one, then run ./start.sh again:

  Claude Code    https://docs.claude.com/en/docs/claude-code/setup
  ChatGPT Codex  https://github.com/openai/codex
  Gemini CLI     https://github.com/google-gemini/gemini-cli
  Antigravity    https://antigravity.google

Only have a chat window (ChatGPT, Gemini, Claude in a browser)? Run: ./start.sh pack
MSG
exit 1
