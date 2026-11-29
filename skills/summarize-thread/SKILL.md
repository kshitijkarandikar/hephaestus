---
name: summarize-thread
description: Summarize an email thread, meeting notes or a call transcript into key points, decisions, open questions and promises. Use when the user pastes or points to messy text and wants the gist.
---

# Summarize a thread, meeting or transcript

## Inputs
A file in `inbox/` or text pasted by the user. If a client is named, look them up in `context/clients.csv`.

## Steps
0. If the user names an email thread and Google is connected, find it with `./kit google gmail search q="<words>"`, then save it with `./kit google gmail thread id=<id> save=true`. Use the saved file in `inbox/`. Read the scan line it prints and tell the user about any finding.
1. Read the whole text. Note who said what and when.
2. Write the summary in this shape:
   - **One line:** what this is about.
   - **Decisions:** what was agreed. Only things that were actually said.
   - **Promises:** who promised what, by when. Mark mine with "Me:" and theirs with the person's name.
   - **Open questions:** what is still unclear.
   - **Risks or mood:** anything that sounds unhappy, late or vague.
3. If the text has no date for something, write "no date given". Do not guess.
4. Save as `outputs/<date>-summary-<client>.md` and show it.

## Rules
- Never add facts that are not in the text.
- Keep it to one page.
- Quote short phrases when the exact words matter, like a budget.

## Log
Last step: run `./kit log add client="<client>" task="<what you did>" skill=summarize-thread files=<output file> outcome=<done|draft>`. Do not ask for minutes: add `minutes=<n>` only if the user already said how long it took.
