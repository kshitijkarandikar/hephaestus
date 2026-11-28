# Run sheet: 60 minutes, 2026-12-08

| Min | Block | What |
|---|---|---|
| 0-10 | Demo: how the kit works | see below. Ends with: pick Path A or B |
| 10-15 | Start | everyone runs `./start.sh` (they did the setup at home). The AI checks the kit in about a minute. Python 3 missing? SETUP.md step 2. Stuck? Pair with a neighbour |
| 15-35 | Path A or Path B | participants follow `workshop/hands-on.html`. **A:** connect your own Google and work with your real calendar and mail (needs the Google project made at home). **B:** no Google: a client call becomes an invoice and a confirmation email, checked against an answer key |
| 35-45 | Both: build one skill | "Make a skill from what I just did." The skill builder asks a few questions, writes the recipe, tests it on a different file, fixes it once. About 10 minutes in testing |
| 45-50 | Agent moment, buffer | you show "Do my Friday admin" on the big screen (the `friday-admin` skill pulls in the others). Fast participants try it themselves. Others catch up |
| 50-60 | Questions | |

"Make this kit mine" (own business details) is in "Finished early" on the hands-on page, and homework. The two paths do not need to match: A shows the kit on your own real data, B shows the full agent loop on safe practice data.

## Deck and options

- Deck: `../slides/agent-workshop-v3.pptx` (12 slides, Forge theme, Patron font, speaker notes on each; PDF copy next to it). Slides 2 to 8 are optional background (about 6 minutes): `how-it-works.html` carries the same explanation. Slide 9 is the demo above, slide 10 the hands-on start (pick a path), slide 11 the build-a-skill part, slide 12 thank you and questions. Patron must be installed on the laptop that presents, otherwise PowerPoint swaps in another font.
- Participants follow `workshop/hands-on.html` (open it in a browser). Hands-on paths: A is Google (see `integrations/google-kit.md`), B is `workshop/option-b-no-google.md` (call transcript to a local email draft, with the answer sheet).

## Demo (10 min): how the kit works

Keep `workshop/how-it-works.html` open next to Claude Code. Participants can keep that page open during the hands-on.

1. **(2 min) The agent is a folder.** Figure 1 of `how-it-works.html`. Then open the real files: `AGENTS.md` (the rules), `context/business.md` (what it knows), one `skills/*/SKILL.md`. "It is just English. Change the files, and you change the assistant."
2. **(4 min) One task, live.** Type `Draft a reply to Bloem & Co`. Point at what figure 2 shows as it happens: it reads the rules, picks `draft-reply` by itself, scans the email, checks `business.md` and `clients.csv`, writes the draft with `[CHECK: ...]` where a fact is missing, and asks your minutes. Then one sentence of feedback ("the invoice is overdue, follow my late payment rules") and it saves a v2. The assistant drafts, you steer.
3. **(2 min) Safety.** Figure 3. Live: `Delete outputs/<the first draft>`. The kit asks and says the file cannot be brought back. Say No. Show `./kit level`: you choose how often it asks.
4. **(1 min) The record.** `./kit log list`: every task, with your minutes. Hours per client come from `./kit report`.
5. **(1 min) Pick a path.** A if you made your Google project at home, B otherwise. Both end with building your own skill.

Optional, if there is time: the same folder in a second tool (Codex or Gemini) doing the same task. Or `invoice this` with `inbox/job-notes-acme.txt` (copy `solutions/invoice-from-notes/` into `skills/` first) to show the calculator and the PDF.

Record step 2 as a video before the day, as a fallback.

## Setup is the risky part

The tools ship ready-made and sealed. The first start is a health check (`./kit doctor`) of about a minute, and nothing is built. The risky parts are logins and installs, not the kit: an expired Claude Code login, no paid plan, Python missing. **Ask everyone to run `./start.sh` at home before the day** and send you a screenshot of `./kit doctor`. In the room, you only demo the idea (5 seconds of it running, or the recording). If someone's setup fails, pair them with a neighbour or let them follow along in a chat window (`./start.sh pack`).

## Before the day

- Email attendees: Google is optional. Anyone who wants Path A must make their own Google project at home first (about 20 to 30 minutes, `integrations/google-kit.md` Part B), and add their own account as a test user. Everyone else takes Path B.
- Email attendees: install ONE AI tool, start it once and log in (an old Claude Code login may have expired). Claude Code needs a paid Claude plan (Pro or higher); without one, use Codex or Gemini. Bring Chrome or Edge. Send the clone command and ask them to run `./start.sh` from inside the kit folder at home (SETUP.md Part 1). If Claude Code asks about Chrome, choose No. Python is helped along by the setup.
- Email attendees: what they type goes to their AI provider. Own business details are fine, made-up ones too.
- Do a full setup yourself on a clean laptop (Mac and Windows). Note the time it took.
- Test the kit in Claude Code, Codex and Gemini or Antigravity. Note the exact start commands.
- Test Google connections at home. Treat them as bonus, not plan.
- Check free plan limits of each tool. Have a hotspot ready.

## Facilitator tips

- Skills first draft is rough. Show fixing the SKILL.md, not just the answer.
- If someone's tool is chat-only, point to `integrations/chat-only.md` early.
- Own data or made-up data, their choice. Remind them it goes to their AI provider.
