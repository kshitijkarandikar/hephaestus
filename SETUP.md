# Setup: start here

Read the steps one by one and do each one. Each step says what you should see. If you do not see it, go to "If something goes wrong" at the bottom.

**Part 1** gets the kit running. It takes about 10 minutes. **Part 2** connects Google (Gmail, Calendar, Drive). It is optional. You make your own Google project, which takes about 20 to 30 minutes once, mostly clicking in Google's website. Do Part 1 and, if you want Google, Part 2 before the workshop. At the workshop, only the sign-in and the tests are left (about 10 minutes). Skipping Google is fine: the workshop has a path that needs none.

Everything you type goes to your AI provider. Your own business details are fine. You can also make them up while you practise.

---

## Part 1: Get the kit running

### Step 1. Install an AI tool that works in a folder

You need one of these. Pick the one you already have an account for:

- **Claude Code** (best tested): https://docs.claude.com/en/docs/claude-code/setup. You need a paid Claude plan (Pro or higher). No paid plan? Use Codex or Gemini.
- **ChatGPT Codex**: https://github.com/openai/codex
- **Gemini CLI**: https://github.com/google-gemini/gemini-cli
- **An AI app or editor** you already use also works: the ChatGPT/Codex app, Antigravity (https://antigravity.google) or VS Code with GitHub Copilot. These are less tested.

You should see: the install page finishes without errors.

**Start the tool once now and log in**, so it works on the day. For Claude Code: type `claude` in a terminal, then `/login`, and choose **Claude account with subscription** (the other option charges per use). A browser page asks you to authorize: check it is your own account and click Authorize. If you used Claude Code before, do this anyway: an old login may have expired.

### Step 2. Install Python 3 and git

Python is strongly recommended. Without it the kit still works with your files, but the security check, work log, calculator, PDF and Google are off.

Open a terminal (Mac: the app "Terminal". Windows: "Windows Terminal" or "Command Prompt"). Type:

```
python3 --version
git --version
```

(On Windows, type `python --version` for the first line.)

You should see two version numbers. If one says "command not found":

- **Python, Mac:** type `xcode-select --install`. A window opens. Click Install and wait. This also installs git.
- **Python, Windows:** type `winget install Python.Python.3.12`, then close the terminal and open a new one.
- **git, Windows:** download it from https://git-scm.com/downloads, then open a new terminal.

### Step 3. Download the kit

In the terminal, type these two lines:

```
git clone https://github.com/kshitijkarandikar/hephaestus.git
cd hephaestus
```

You should see: a new folder `hephaestus`, and your terminal is now inside it. Type `ls` (Mac) or `dir` (Windows) to see files like `AGENTS.md` and `README.md`.

### Step 4. Start the kit

Open the `hephaestus` folder in your AI tool:

- **Claude Code, Codex or Gemini CLI** (command line): in the terminal, inside the kit folder, type `claude` (or `codex`, or `gemini`).
- **An app or editor** (the ChatGPT/Codex app, Antigravity, VS Code): open the `hephaestus` folder as a project or workspace, then open the AI chat or agent panel.
  - ChatGPT/Codex app: below the message box, set approvals to **Ask for approval**, not "Approve for me". Even then, the app does not ask before changing or deleting files inside the kit folder. There the kit's own rules make the AI ask you first.

Then type:

```
Hi, let's start
```

Any first message works. The AI sees the kit is not set up yet and starts the setup by itself. If it does not, type: `Read setup/BOOTSTRAP.md and do the first run of this kit.`

Always open the kit folder itself, not your home folder or the folder above it.

Claude Code may ask a few questions first:
- **Trust this folder?** Choose **Yes**. It is the kit you just downloaded.
- **Use your Chrome browser?** Choose **No**. The kit does not need it.
- **Try the new fullscreen mode?** Choose **Not now**.
- **Login expired?** Type `/login` and follow step 1 again.

**Or start from the terminal.** Inside the kit folder, type `./start.sh` (Mac and Linux) or `start.cmd` (Windows). It finds your AI tool, starts it and gives it the first message. Do this yourself in the terminal, never ask the AI to run it. On a Mac you may see `permission denied`: type `chmod +x start.sh` and try again.

### Step 5. Let it check the kit

The AI runs a health check. This takes about a minute. The kit is already built and tested, so the AI builds nothing and you review nothing.

Most things run without a question. When the kit does ask, the question says in plain words what will happen, for example "This deletes files. They cannot be brought back." Read it, then choose Yes or No. Commands that start with `./kit` only touch this folder. The kit starts at security level **Basic**. You can change it later with `./kit level` (see `README.md`).

You should see: `All good.`, then the first question: shall we make this kit yours now? Say **yes** to answer a few questions about your business (about 5 minutes, choose **Quick**), or **later** to practise on the example business, Studio Sam, first. You can say "Make this kit mine" any time.

### Step 6. Try it

Type these one at a time:

```
What can you do in this folder?
```

You should see a list of skills: summarize, draft a reply, next steps, Friday admin, find emails, PDF, make it mine, skill builder.

```
Summarize inbox/email-thread-bloem.txt
```

You should see: a summary with decisions, promises and open questions. It saves a file in `outputs/` and logs the task. It does not ask how long it took. If you want a task in your hours, say so, for example "that took 10 minutes".

### Step 7. Check your work log

Open a second terminal in the kit folder and type:

```
./kit log list
```

You should see: a line for the task you just did. Also try `./kit doctor`. You should see `All good.`

**Part 1 is done.**

---

## Part 2: Connect Google (optional)

This lets the AI read your Gmail, Calendar and Drive, and prepare drafts. It never sends, deletes or shares anything.

1. **Make your Google project and download the client file.** Follow `integrations/google-kit.md`, Part B, steps 1 to 4. The AI can read the steps out one at a time. Use a test Google account if you can. At the end you have a `.json` file in your Downloads folder. Part 1 must be done first: `./kit doctor` says `All good.`
2. In the AI, type **connect Google** and tell it where the file is. (Codex: it will ask you to approve each Google command, because Google needs the internet. Click Approve each time.) The AI runs one command that saves the file safely. You never move files or make folders.
3. The AI runs the sign-in. A browser tab opens. Choose your Google account and click **Allow**. If Google says "hasn't verified this app", click **Advanced**, then **Go to ... (unsafe)**. That warning is normal for a test app.
4. The AI tests it by reading your next 7 days of calendar and 3 recent emails.

The AI checks in this order: sign-in succeeds, then `./kit google status` says `signed in, level read`, then it reads your calendar and emails. You should see a short list of both. If status still says "not signed in", see the table below. In test mode, Google signs you out after 7 days. Run step 2 again then.

---

## Part 3: Make it yours

1. If you said "later" at the first run, ask the AI: `Make this kit mine.` It keeps a copy of the example business (nothing is deleted) and asks you about your business, one section at a time. Practice tasks keep using the example business's settings. You can also fill in `context/business.md` yourself. Skip any line that does not apply. What you type goes to your AI provider: real details are fine, and so are made-up ones while you practise.
2. Add clients and prices now or later. The AI can add them one at a time.
3. Ask the AI: `Make a skill for something I do every week.` It will interview you and write the skill.

---

## If something goes wrong

| What you see | What to do |
|---|---|
| `No AI tool found` | Install one (step 1), close the terminal, open a new one. Or open the kit folder in your AI app and say hello |
| `permission denied` on `./start.sh` | Type `chmod +x start.sh`, or `bash start.sh` |
| The AI says it cannot start itself or a daemon folder fails | You asked the AI to run `start.sh`. You do not need it there. Type: `Read setup/BOOTSTRAP.md and do the first run of this kit.` |
| The AI answers your hello but does not start the setup | Type: `Read setup/BOOTSTRAP.md and do the first run of this kit.` |
| `Python 3 is not installed` | Do step 2, then open a new terminal and start again |
| The AI says a kit file was changed ("CHANGED") | Type `git checkout -- core kit kit.cmd security/rules.json` in the kit folder, then start again. This restores only the kit's locked files. Do not use `git checkout .`: it would also put back the example business over your own |
| `./kit: command not found` | You are not in the kit folder. Type `cd hephaestus` |
| Google sign-in says the file is missing | Tell the AI where the downloaded file is. It runs `./kit google client file=...` |
| `Error: PermissionError`, a sandbox message, or `Could not reach Google` | Codex or another sandboxed tool: click **Approve** when it asks to run a Google command outside the sandbox. It asks every time. If you cannot approve, open a normal terminal in the kit folder and run `./kit google auth` there (Claude Code: type `! ./kit google auth`). Then go back to the AI and say "done" |
| Google stopped working after a week | Test mode signs you out after 7 days. Say "connect Google" again |
| Something else | Run `./kit doctor` and read its `[FAIL]` and `[warn]` lines. Send them to the person running the workshop |
