# Participant manual

`workshop/hephaestus-getting-started.pdf` is the step-by-step guide for participants. This folder holds its source. It for someone starting with the kit: install, first run, approvals, first tasks, work log, make it mine, build a skill, troubleshooting and a cheat sheet.

## How to change it

1. Edit `hephaestus-getting-started.html` in any text editor. It is plain HTML: each chapter is one `<section>`, with the text in normal paragraphs, lists and tables. You can also ask the AI to make the change.
2. Screenshots are in `img/`. Replace a file with the same name to update a picture.
3. Rebuild the PDF:

   ```
   ./maintainer/manual/build.sh
   ```

   It uses your local Chrome, Edge or Brave. Without one, open the HTML file in a browser and use Print, Save as PDF (A4, headers and footers off).
4. Open `workshop/hephaestus-getting-started.pdf` and check the page breaks. A chapter starts on a new page unless its `<section>` has `class="flow"`, which lets it follow the chapter before it. Change that class if a page ends up almost empty.

## Keep it in step with the kit

The manual describes the kit's behaviour (first-run suggestions, what asks for approval, skill names, commands). When you change `AGENTS.md`, `setup/BOOTSTRAP.md`, the skills or the security rules, check chapters 6 to 11 and 13.

The screenshots come from a test run on 24 Nov 2026 (Mac, Claude Code). If Claude Code's screens change, take new ones.
