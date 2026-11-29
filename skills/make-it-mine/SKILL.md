---
name: make-it-mine
description: Swap the example business (Studio Sam) for the user's own business. Use when the user says "make this kit mine", "use my own business", "fill in my business details" or wants to replace the example data.
---

# Make this kit mine

## Inputs
The user's answers. Nothing else. The blank template is `skills/make-it-mine/business-template.md`.

## Steps
1. **Explain and offer two versions.** Say, in a few short lines:
   - **Quick (about 5 minutes, suggest this one):** only `context/business.md` becomes yours (who you are, money, how you write). The example clients, prices, invoices and inbox emails stay.
   - **Full:** your own empty client, price and invoice lists also take the place of the example ones.
   - Either way, the example files are kept in `examples/studio-sam/` (nothing is deleted), and the practice tasks keep working with Studio Sam's own settings (VAT, payment terms, voice), so the workshop exercises give the same results.
   - "What you type goes to your AI provider. Real details are fine, and so are made-up ones while you practise."
   Ask: "Quick or full?"
2. **Keep a copy of the example.** Only if `examples/studio-sam/business.md` does not exist yet. With your normal file tools (read each file, write the same text), copy into `examples/studio-sam/`:
   - Quick: `context/business.md`.
   - Full: `context/business.md`, `context/clients.csv`, `context/rates.csv`, `context/invoices-log.csv`.
   Do not use shell commands like `mv` or `mkdir`: the file tools work the same on Mac and Windows.
3. **Put in blank files** with your file tool:
   - `context/business.md`: the text of `skills/make-it-mine/business-template.md`.
   - Full only: `context/clients.csv`, `context/rates.csv`, `context/invoices-log.csv` with only their first (header) line.
4. **Ask how to fill it in:** "Do you want to fill in `context/business.md` yourself, or shall I ask you the questions?"
   - **Themselves:** tell them to open `context/business.md` in any text editor, fill in what they know, save, and say "done". Then read it back and go to step 6.
   - **Questions:** go to step 5.
5. **Interview, one section per message.** Ask the lines of one section at a time (About me, Money and invoices, How I write, My rules). Say they can skip any line. Write the answers into `context/business.md` after each section, in their words. An answer of "skip" or nothing leaves the line empty. Short on time: About me and How I write are enough for now.
6. **Clients and prices (full version, optional).** Ask: "Add clients and prices now, or later?" If now: one client or service per message, add one row to `clients.csv` or `rates.csv`. Put a value with a comma in double quotes.
7. **Show the result.** List which lines are filled and which are empty. Say: "Empty lines are fine. I will ask when I need one." Say that practice tasks (the Studio Sam files in `inbox/`, its clients and invoices) still use Studio Sam's settings from `examples/studio-sam/`, and their own work uses theirs. Full version: also mention that the hours report leaves out the example work log entries.

## Rules
- Never invent a value. Empty is better than a guess.
- Never delete the example files. The copy in `examples/studio-sam/` is the way back.
- Do not touch `worklog/`, `skills/` or any protected folder.
- To undo: copy the files from `examples/studio-sam/` back into `context/` (ask first: the user's own files would be replaced).
- The kit may ask the user to approve file changes (always at security level strict). That is expected. Say so once, before the first change.

## Log
Last step: `./kit log add kind=note notes="Switched to own business (quick)"` or `(full)`.
