# Security engine

The rules are **data** in `security/rules.json`, the same for every language. This spec says how to read and apply them. Human version: `../security/policy.md`.

## Regular expressions

All patterns in the rules use a small common part of regex syntax: `\b \s \S \w \d`, `[...]`, `(...)`, `(?:...)`, `|`, `* + ? {n,m}`, `.`, `^ $`. Always match **case-insensitive**. "Matches" means the pattern is found anywhere in the text, unless the pattern has `^` or `$`. If your language needs the backslashes written differently, convert, do not change the pattern.

## Loading the rules

1. Read `security/rules.json`.
2. Read every `security/extensions/*.json` file in name order (ignore other file types). A file that is not valid JSON: add the warning `<file>: not valid JSON, ignored (<reason>)` and skip it. Otherwise remember its name as loaded.
3. Merge each key of an extension (ignore the key `description`):
   - `command_allow`, `write_allow`, `write_ask`, `levels`, `level_allow`: these would loosen the rules. Ignore them and add the warning `<file>: "<key>" would loosen the rules. Edit rules.json by hand for that. Ignored.`
   - List keys `read_deny`, `write_deny`, `command_deny`, `command_ask`, `mcp_tool_rules`, `blocked_mcp_servers`, `injection_patterns`, `confidential_terms`: append items that are not already in the list (compare the items as JSON).
   - `actions`: per entry, keep the stricter decision.
   - `scan_patterns`: add or replace entries by name.
   - `default_decision`: keep the stricter.
   - Any other key: add the warning `<file>: unknown key "<key>", ignored`.
4. Warnings are printed to stderr as `WARNING: <text>` by every `kit check` command.

## Rules with a reason

An entry in `command_deny` or `command_ask` is a regex string, or an object `{"match": <regex>, "why": <plain sentence>}`. Entries in `mcp_tool_rules` may also have `why`. When an object rule decides, the reason is its `why`. It is written for the user, who sees it in the approval question, so it says in plain words what will happen, and for anything that cannot be undone, that it cannot be undone.

## Security levels

The level is the first word in `security/level`: `strict`, `basic` or `auto`. Missing file or another word: `basic`. `security/` is protected, so only the user changes it, with `kit level <name>` in their own terminal. The rules deny the assistant `kit level <name>` (showing the level with `kit level` is allowed). The level file is not part of the seal.

`rules.json` has `levels.<level>` with:
- `read_outside`: decision for reading a file outside the kit folder (`ask` or `allow`). `read_deny` still wins.
- `write_allow`: extra globs the user may change without a question at this level (checked after `write_deny` and `write_allow`, before `write_ask`).
- `unknown_command`: decision for a command no rule knows (`ask` or `allow`).
- `file_changes`: `allow` lets `cp` and `mv` run without a question when every source and target passes the write check.

`level_allow.<level>`: command regexes that are allowed at that level even though a `command_ask` rule matches (for example running own code at `auto`).

What never changes with the level: `read_deny`, `write_deny`, `command_deny`, writing outside the kit, `blocked_mcp_servers`, and every `command_ask` rule for deleting, publishing, installing, and Google drafts, events, uploads, sign-in, sending, deleting or sharing. Destructive or irreversible actions always **ask** with a plain reason. They are not blocked silently.

## Paths


`locate(p)`:
- If `p` starts with `~/`, replace `~` with the user's home folder.
- `abs` = `p` resolved against the current folder (ROOT, or for the hook the AI tool's `cwd`), with symbolic links resolved. If the file does not exist yet, resolve its folder and add the file name.
- `rel` = `abs` relative to ROOT, with `/` as separator.
- `outside` = `rel` is exactly `..`, or starts with `../`, or is absolute (for example another drive on Windows). A file called `..notes` inside ROOT is not outside.
- All paths use `/` for matching.

Globs: `*` is any characters except `/`, `?` is one character except `/`, `**/` is any number of folders (including none), a trailing `/**` is the folder itself or anything below it, a lone `**` is anything. A glob must match the whole path, case-insensitive. A glob starting with `~/` is turned into the home folder path first.

`matches(globs, loc)`: the first glob that matches `loc.abs`, or (when not outside) `loc.rel`.

`checkPath(mode, p)`, where mode is `read` or `write`:
1. If `matches(read_deny)`: **deny**, reason `<rel> is a secret or private file (rule <glob>)`.
2. mode `read`: outside gives the level's `read_outside` (`The AI wants to read a file outside the kit folder: <p>`), otherwise **allow** (`inside kit folder`).
3. mode `write`:
   - outside: **deny** (`writing outside the kit folder is not allowed (<p>)`)
   - matches `write_deny`: **deny** (`<rel> is protected (rule <glob>). Only the owner edits it by hand`)
   - matches `write_allow`: **allow** (`<rel> is a normal output location`)
   - matches the level's `write_allow`: **allow** (`<rel> may be changed at level <level>`)
   - matches `write_ask`: **ask** (`The AI wants to change <rel>.`)
   - otherwise `default_decision` (`The AI wants to write <rel>.`)

## Commands

`checkCommand(cmd)`, on the trimmed command text:
1. For each rule in `command_deny`: if found in the whole text, **deny** (its `why`, or `command matches deny rule <regex>`).
2. Remove harmless redirects (`2>&1`, `1>&2`, `>&2`, `2>/dev/null`, `>/dev/null`, `&>/dev/null`) and heredoc bodies (`<<'EOF'` ... `EOF`). A heredoc body is data. If its marker is not quoted and the body has `$(` or a backtick, set the `subst` flag.
3. Split the rest into parts at `&&`, `||`, `;`, `|` and newlines, outside quotes, noting flags: `subst` (`$(`, a backtick, `(` or `)`), `background` (a lone `&`), `unclosed` (a quote that never closes).
4. Check the parts in order. The command name is lowercased and loses `.exe` (`Cat`, `HEAD`, `cat.exe`).
   - A simple loop: `for <name> in <words>`, `do`, `done` are **allow**; the command after `do` is checked like any part. (`$name` inside the loop is fine for `kit` commands other than `check scan`.)
   - `sed -n '<line>p'` or `sed -n '<from>,<to>p'` (only printing lines, `$` allowed as the last line): **allow** when its files pass `checkPath(read)`. Any other `sed` has no allow rule.
   - `cd <path>`: later parts are checked as if they run in that folder. Inside the kit: **allow**. Outside: allowed only if the level's `read_outside` is `allow`.
   - `rm`: every target must pass `checkPath(write)`. A deny is a **deny** (so nothing outside the kit or protected is deleted). Otherwise the `command_ask` rule for `rm` asks, with its reason.
   - First regex in `command_allow` that is found: **allow**, after these argument checks:
     - `kit` commands: only `kit check scan <file>` is checked further (a `$` or braces in the file name: **deny**; the file passes `checkPath(read)`).
     - For commands that read files (`cat head tail wc grep ls sort cut nl file stat tr`, `find`, `date`, `git`): an unquoted `$`, `{`, `}` or `<` (not `<(`), or an argument `~name` (not `~/`): **deny** with a hint to use a plain path. These forms can hide which file is read.
     - File arguments pass `checkPath(read)`. Globs are expanded in the current folder and every match is checked. For `grep` without `-e`/`--regexp` (also attached, like `-e.`), the first argument is the search text. `grep -f`/`--file` and long options naming files (`--files0-from`, `--file`, `--output`): **deny**.
     - Recursive `grep` (`-r -R -d --recursive --directories`): allowed for folders inside the kit that do not hold `secrets/` or `.env` files. The kit folder itself holds them: **deny** with the hint to search subfolders.
     - `find`: `-exec -execdir -ok -okdir -delete -fls -fprint*` **ask**. Start folders pass `checkPath(read)`.
     - `sort -o`: **ask**.
     - `date -f` / `--file` without `-j`: **deny** (GNU date reads the file). With `-j` (BSD/macOS) it is a date format.
     - `git`: `-c`, `-C`, and any long option that is a prefix (4 characters or more) of `--output --no-index --ext-diff --textconv --exec-path --git-dir --work-tree --upload-pack --config-env --output-directory --open-files-in-pager`: **deny**. These write files, read other files or run programs.
     - `mkdir`, `touch`: every target passes `checkPath(write)`.
   - `mkdir`/`touch` not on the allow list, or `cp`/`mv` when the level's `file_changes` is `allow`: **allow** when every target (and for `mv` every source) passes the write check; a deny stays a deny.
   - First regex in the level's `level_allow` that is found: **allow**.
   - First rule in `command_ask` that is found: **ask** with its `why`.
   - The level's `unknown_command` is `allow`: **allow**. Otherwise no decision.
   - Every `>` or `>>` target in the part passes `checkPath(write)`. A deny is a **deny**; an ask replaces an allow. A `>` (not `>>`) onto a file that already exists in `outputs/` **asks**: `This replaces <rel>, which already exists. The old version is lost. To keep it, save under a new name like <name>-v2<ext>.`
5. Any part denied: **deny**.
6. At level `auto`, ignore the `subst` and `background` flags.
7. No flags left and every part allowed: **allow** (one part: that part's reason; several: `every part of the chain is allowed`).
8. Any part asked: **ask** with that part's reason (for a chain, followed by ` (in: <part>)`).
9. Otherwise `default_decision` with a plain reason: `The command runs another command inside it, so the kit cannot check it. Approve it only if you understand it.` (subst, unclosed), `The command keeps running in the background. Approve it only if you understand it.`, or `The AI wants to run a command the kit does not know. Approve it only if you understand what it does.`

## Connector tools

`checkTool(name)`:
- Name does not start with `mcp__`: **allow** (`not a connector tool`).
- Split on `__`: `mcp`, `<server>`, then the rest joined with `_` as `<tool>`, lowercased.
- If any entry of `blocked_mcp_servers` appears in the server name (case-insensitive substring): **deny** (`connector <server> is blocked`).
- Look at every rule in `mcp_tool_rules`. If its `match` pattern is found in `<tool>` (the lowercased tool part only, not the server name), it applies. The strictest applying decision wins. Reason: the rule's `why`, or `connector tool "<tool>" matches rule "<match>"`. Sending, deleting and sharing **ask** with a reason that says it cannot be undone.
- No rule applies: `default_decision` (`connector tool "<tool>" matches no rule`).

## The `actions` list

`actions` in `rules.json` (for example `send_email`) is a reference list for people and skills. No `kit` command enforces it by name: the enforcement is the command, path and connector tool rules. Still merge it from extensions as described above, so it stays correct for anyone who reads `kit check show`.

## Scan

`scan(text)` returns findings `{type, severity, line, snippet}`. For every line (line numbers start at 1):
1. Each entry in `scan_patterns` (`type` = its name, `severity` and `regex` from the rule): every match is a finding.
2. If `card_number_check` is true: find `\b(?:\d[ -]?){13,19}\b`. Take only the digits. If there are 13 to 19 digits and they pass the Luhn check: finding `card_number`, severity `high`.
3. Each regex in `injection_patterns`: if found in the line, finding `prompt_injection`, severity `high`, snippet = the line trimmed, at most 80 characters.
4. Each non-empty term in `confidential_terms`: if the line contains it (case-insensitive), finding `confidential_term`, severity `medium`, snippet = the term.

Snippets must be **masked** for every finding that comes from `scan_patterns` and for `card_number`. Injection snippets (the line text) and confidential terms are shown as they are. The mask is: if the text is 6 characters or fewer, `***`, otherwise first 4 characters + `***` + last 2. Never print a full secret.

## `kit check` subcommands

Output for `command`, `read`, `write`, `tool`: JSON with 2-space indent: `{ "decision": "...", "reason": "..." }`. The arguments after the subcommand are joined with a space. Exit 2 if deny, else 0.

`scan <file>`: a relative path is relative to the current folder. File missing: `Give a file that exists.` exit 1. Print `{ "file": <as given>, "clean": <bool>, "findings": [ ... ] }`. Exit 2 if any finding has severity `high`, else 0.

`selftest`: for every `security/tests/*.json` file in name order, for every case `{ "type", "input", "expect" }`:
- `command`, `read`, `write`, `tool`: the decision must equal `expect`.
- `scan`: `expect` is a finding type (the scan must produce that type) or `none` (no findings).
- A case may have `"level"`; without it the case runs at `basic`.
- On a failure print (to standard output) `FAIL <file>: [<level>] <type> <input cut to 70 chars> expected <expect>, got <what you got>`.
- At the end print `<n> passed, <m> failed. Extensions loaded: <names or none>`. Exit 1 if any failed.

`show`: print JSON `{ "extensions_loaded": [...], "warnings": [...], "rules": <merged rules> }`.

`integrity` and `seal`: see below.

## Integrity seal

Purpose: the assistant must not quietly swap the code that enforces the rules.

- The core files are every regular file in `core/` (ignore any `__pycache__` folder, `*.pyc` files and `node_modules`), plus `kit`, `kit.cmd` and `security/rules.json`.
- Files the computer makes by itself in `core/` (names starting with `.`, `Thumbs.db`, `desktop.ini`) and `.pyc` files are not sealed.
- `kit check seal` writes `setup/core.sha256.json` and prints `Sealed <n> files in setup/core.sha256.json`. Security rules deny the assistant from running `seal` once the hook is active: only the owner seals, in a normal terminal. The file is JSON with 2-space indentation and a trailing newline. It looks like this: `{ "<path relative to ROOT>": "<sha256 hex of the file bytes>", ... }` with paths sorted. Line endings: hash the bytes as stored.
- `kit check integrity`: compare. All equal: print `OK: seal matches <n> files`, exit 0. Missing seal file: print `No seal yet. Run: kit check seal`, exit 1. Any file changed, added or missing: print `CHANGED: <path>` per file, exit 1.

## `kit hook` (Claude Code PreToolUse hook)

Claude Code runs this before each Bash, file or connector call. It writes the event as JSON on stdin: `{ "tool_name": "...", "tool_input": { ... }, "cwd": "..." }`. Read stdin as UTF-8 bytes. Write output as ASCII-safe JSON.

1. Any error anywhere, including input that is not a JSON object: **fail closed**: stderr `Security hook error: <reason>`, exit 2.
2. Check the seal as `kit check integrity` does. If it fails, **block** everything: stderr `Security files were changed (<first changed path>). Stopped. Tell the kit owner, or restore the locked files with: git checkout -- core kit kit.cmd security/rules.json`, exit 2. If there is no seal file at all, skip this step.
3. If `cwd` is a folder, relative paths are resolved against it.
4. Decide by tool:
   - `Bash`: `checkCommand(tool_input.command)`, target = the command
   - `Read`: `checkPath("read", tool_input.file_path)`
   - `Grep`, `Glob`: `checkPath("read", tool_input.path or cwd)`
   - `Write`, `Edit`, `MultiEdit`, `NotebookEdit`: `checkPath("write", tool_input.file_path or notebook_path)`. A `Write` that would be allowed but replaces a file that already exists in `outputs/` **asks** with the same reason as a `>` redirect above (an `Edit` changes part of a file and is not asked).
   - name starts with `mcp__`: `checkTool(name)`, target = the name
   - any other tool: exit 0 and log nothing
5. Log it unless it is an allowed `Read`, `Grep` or `Glob`: add a work log entry with `kind` = `blocked` if deny, else `tool`; `tool=claude-code`; `task` = `<tool_name>: <target>`, where `<target>` has `<ROOT>/` removed from its front, `kit google` commands are cut after the sub-command (search words and addresses stay out of the log), and the whole task is cut to 200 characters; `outcome` = the decision; `notes` = the reason. A failure to log must not stop the hook.
6. Deny: stderr `Blocked by security rules: <reason>`, exit 2.
7. Ask or allow: print on stdout `{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"<ask or allow>","permissionDecisionReason":"<reason>"}}`, exit 0. Saying "allow" out loud matters: without it the AI tool falls back to its own rules and asks anyway.

## Other tools

Gemini CLI, Antigravity and Codex do not run this hook. The rules and `kit check` still work as a helper, and `AGENTS.md` asks the assistant to follow them.
