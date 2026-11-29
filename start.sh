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

# Desktop apps (the ChatGPT/Codex app, Antigravity) often do not put their command on
# the PATH. Then the script asks the user where it is, instead of searching the disk.
AG_APP=""
hint() {
  case "$1" in
    codex) echo "Mac, ChatGPT app: /Applications/ChatGPT.app/Contents/Resources/codex-cli/bin" ;;
    antigravity) echo "Mac: you can also drag Antigravity.app from Applications into this window" ;;
  esac
}
ask_folder() {
  [ -t 0 ] || return 1
  echo "$1 is not on your PATH. If it is installed, give the folder that holds the $1 program."
  hint "$1"
  printf 'Folder (press Enter to skip): '
  IFS= read -r dir || return 1
  dir=$(printf '%s' "$dir" | sed -e 's/\\ / /g' -e 's/^["'\'']//' -e 's/["'\'']$//' -e 's:/*$::' -e 's/ *$//')
  [ -n "$dir" ] || return 1
  case "$dir" in
    *.app) [ "$1" = antigravity ] && [ -d "$dir" ] && { AG_APP="$dir"; return 0; } ;;
  esac
  [ -f "$dir" ] && dir=$(dirname "$dir")   # they gave the program itself
  if [ -x "$dir/$1" ]; then PATH="$dir:$PATH"; return 0; fi
  echo "No $1 program found in: $dir"
  return 1
}
has_tool() { [ "$1" = antigravity ] && [ -n "$AG_APP" ] && return 0; command -v "$1" >/dev/null 2>&1; }

tools=""
for t in claude codex gemini antigravity; do has_tool "$t" && tools="$tools $t"; done

launch() {
  echo
  echo "Starting $1 in this folder."
  [ "$PROMPT" = "$PROMPT_SETUP" ] && echo "First run: the AI checks the kit (about a minute)."
  echo "If it does not start by itself, type:  $PROMPT"
  echo
  case "$1" in
    antigravity)
      # A desktop app cannot take a first message, so open the folder and copy the message.
      if command -v pbcopy >/dev/null 2>&1; then printf '%s' "$PROMPT" | pbcopy; echo "The message is copied. Paste it into the Antigravity agent panel, or just say hello."; fi
      if [ -n "$AG_APP" ]; then open -a "$AG_APP" "$PWD"; else antigravity "$PWD"; fi
      exit 0 ;;
    claude|codex) exec "$1" "$PROMPT" ;;
    *) exec "$1" ;;
  esac
}

if [ -n "$1" ]; then
  case "$1" in claude|codex|gemini|antigravity) ;; *) echo "Unknown option: $1"; exit 1;; esac
  if has_tool "$1" || ask_folder "$1"; then launch "$1"; fi
  echo "$1 was not found. See the install links below."
  tools=""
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
No AI tool found on your PATH.

Easiest: open this folder in your AI app or editor (Claude Code, the ChatGPT/Codex app,
Antigravity, VS Code with Copilot) and say hello. The assistant does the setup.

Installed the ChatGPT/Codex app or Antigravity? Run ./start.sh codex or ./start.sh antigravity
and give the folder when asked.

No AI tool yet? Install one:

  Claude Code    https://docs.claude.com/en/docs/claude-code/setup
  ChatGPT Codex  https://github.com/openai/codex
  Gemini CLI     https://github.com/google-gemini/gemini-cli
  Antigravity    https://antigravity.google

Only have a chat window (ChatGPT, Gemini, Claude in a browser)? Run: ./start.sh pack
MSG
exit 1
