---
name: draft-reply
description: Draft an email reply or follow-up to a client in the freelancer's voice. Use when the user wants an email written, answered or followed up. Never sends anything.
---

# Draft an email

## Inputs
What the email is for, plus the thread or notes (`inbox/` or pasted). Client from `context/clients.csv`.

## Steps
1. Read "How I write" and "My rules" in `context/business.md`, and the client's row in `context/clients.csv` (the notes column matters).
2. Read the thread or notes. Find: what they asked, what I promised, what I need.
3. Write the draft:
   - Subject line.
   - First two lines: the point or the answer.
   - Answer every question they asked. Skip nothing.
   - Close with one next step and a date.
4. Save as `outputs/<date>-email-<client>.md`. Show it.
5. The user copies the text, or asks for a Gmail draft. Only when the user asks for a Gmail draft:
   - Run `./kit google status`.
   - Signed in with level draft: ask for the recipient's email address if `context/clients.csv` has none. Then run `./kit google gmail draft to=<address> subject=<subject> body_file=<the file you saved> thread=<thread id>`. Nothing is sent.
   - Signed in with level read: say drafts need a second sign-in, and offer `./kit google auth level=draft`.
   - Not signed in: say Google is not connected yet, and that they can say "connect Google" to set it up.

## Rules
- Do not invent prices, dates or promises. Put `[CHECK: ...]` where a fact is missing.
- Do not agree to anything about money (payment dates, discounts, extra work) unless the user asked for it or a file in `context/` says so. Put `[CHECK: ...]` instead.
- Match the language of the client's last email.
- Max 150 words unless the user asks for more.

## Log
Last step: run `./kit log add client="<client>" task="<what you did>" skill=draft-reply files=<output file> outcome=<done|draft>`. Do not ask for minutes: add `minutes=<n>` only if the user already said how long it took.
