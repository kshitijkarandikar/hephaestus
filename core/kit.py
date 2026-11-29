#!/usr/bin/env python3
"""kit: the freelancer kit's one command. Built from spec/*.md. Standard library only.

Parts, in order: helpers, work log, report, security engine, check/hook, calc, pdf, doctor, main.
"""
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, getcontext

getcontext().prec = 60

# ROOT is the kit folder: the parent of core/. Symlinks resolved so path checks are stable.
ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

HELP = """kit commands:
  kit log help                     the fields for a log entry, with an example
  kit log add key=value ...        add a work log entry
  kit log list [date=YYYY-MM-DD]   show one day
  kit log verify                   check the hash chain
  kit report from= to= ...         hours report (client= by= samples=yes)
  kit check scan <file>            find secrets, personal data, injection
  kit check command "<cmd>"        decision for a shell command
  kit check read <path>            decision for reading a file
  kit check write <path>           decision for writing a file
  kit check tool <name>            decision for a connector tool
  kit check selftest               run security/tests/*.json
  kit check show                   print the rules in force
  kit check integrity              verify the checksum seal
  kit check seal                   write the checksum seal
  kit hook                         Claude Code hook (JSON on stdin)
  kit level [strict|basic|auto]    show or change the security level (the user changes it, not the AI)
  kit calc "<expression>"          safe money math
  kit pdf <html file> [pdf file]   HTML to PDF with a local browser
  kit doctor                       health check of the whole kit
  kit google ...                   Gmail, Calendar, Drive (optional; kit google help)"""


class KitError(Exception):
    """A user mistake: print the message to stderr and exit 1."""


def fail(msg, code=1):
    sys.stderr.write(msg + "\n")
    sys.exit(code)


def parse_kv(words):
    """Turn ['a=b', 'c=d e'] into {'a': 'b', 'c': 'd e'}. Words without '=' are ignored."""
    out = {}
    for w in words:
        if "=" in w:
            k, v = w.split("=", 1)
            out[k.strip()] = v
    return out


def now():
    """Local date and time as (YYYY-MM-DD, HH:MM). KIT_NOW overrides (tests only)."""
    env = os.environ.get("KIT_NOW")
    if env:
        m = re.match(r"^(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2})", env.strip())
        if m:
            return m.group(1), m.group(2)
    n = datetime.datetime.now()
    return n.strftime("%Y-%m-%d"), n.strftime("%H:%M")


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


# --------------------------------------------------------------------------
# Work log
# --------------------------------------------------------------------------

KEY_ORDER = ["id", "time", "kind", "client", "task", "skill", "tool", "minutes", "billable",
             "files", "outcome", "notes", "corrects", "sample"]
KINDS = ["work", "approval", "blocked", "tool", "note"]


def worklog_dir():
    return os.environ.get("KIT_WORKLOG_DIR") or os.path.join(ROOT, "worklog")


def canon_str(s):
    """JSON string, compact rules from worklog.md: escape only quote, backslash, controls."""
    out = ['"']
    names = {"\b": "\\b", "\t": "\\t", "\n": "\\n", "\f": "\\f", "\r": "\\r"}
    for ch in s:
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif ch in names:
            out.append(names[ch])
        elif ord(ch) < 0x20:
            out.append("\\u%04x" % ord(ch))
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def canonical(x):
    """Canonical JSON: no spaces, stored key order, no null."""
    if x is True:
        return "true"
    if x is False:
        return "false"
    if isinstance(x, str):
        return canon_str(x)
    if isinstance(x, int):
        return str(x)
    if isinstance(x, float):
        if x == int(x):
            return str(int(x))
        return repr(x)
    if isinstance(x, list):
        return "[" + ",".join(canonical(i) for i in x) + "]"
    if isinstance(x, dict):
        return "{" + ",".join(canon_str(k) + ":" + canonical(v) for k, v in x.items()) + "}"
    raise TypeError("cannot encode %r" % (x,))


def entry_hash(prev, entry):
    body = {k: v for k, v in entry.items() if k not in ("prev", "hash")}
    return sha256_hex((prev + canonical(body)).encode("utf-8"))


DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}\.json$")


def day_files(d):
    if not os.path.isdir(d):
        return []
    return sorted(f for f in os.listdir(d) if DAY_RE.match(f))


def read_day(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_day(path, data):
    """Write to a temp file in the same folder, then rename over the real file."""
    d = os.path.dirname(path)
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".tmp-", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


class Lock:
    """Lock by creating the folder <worklog>/.lock (mkdir is atomic)."""

    def __init__(self, d):
        self.path = os.path.join(d, ".lock")

    def __enter__(self):
        for _ in range(100):
            try:
                os.mkdir(self.path)
                return self
            except FileExistsError:
                try:
                    if time.time() - os.path.getmtime(self.path) > 10:  # stale lock
                        os.rmdir(self.path)
                        continue
                except OSError:
                    pass
                time.sleep(0.03)
        raise KitError("worklog is locked")

    def __exit__(self, *a):
        try:
            os.rmdir(self.path)
        except OSError:
            pass


def truthy(v):
    return v.strip().lower() in ("true", "yes")


def log_add(kv):
    """Add one entry. Returns the printed confirmation line. Raises KitError on bad input."""
    kv = {k: v for k, v in kv.items() if v != ""}
    kind = kv.get("kind", "work")
    if kind not in KINDS:
        raise KitError("Error: kind must be one of " + ", ".join(KINDS))
    if kind == "work" and not kv.get("task"):
        raise KitError("Error: task is required for kind work")
    minutes = None
    if "minutes" in kv:
        if not re.match(r"^\d+(\.\d+)?$", kv["minutes"].strip()):
            raise KitError("Error: minutes must be a number")
        minutes = float(kv["minutes"])
        if minutes != minutes or minutes in (float("inf"), float("-inf")) or minutes < 0:
            raise KitError("Error: minutes must be a number of 0 or more")
        if minutes == int(minutes):
            minutes = int(minutes)
    date, hhmm = now()
    d = worklog_dir()
    os.makedirs(d, exist_ok=True)
    with Lock(d):
        newest = [f for f in day_files(d) if f > date + ".json"]
        if newest:
            # Writing into an earlier day would break the chain (verify reads days in date order).
            raise KitError("Error: the computer clock says %s, but the log already has entries for %s. "
                           "Check the date and time, then try again." % (date, newest[-1][:-5]))
        path = os.path.join(d, date + ".json")
        day = read_day(path) if os.path.exists(path) else {"date": date, "entries": []}
        # prev: last entry of this day, else of the latest earlier day that has entries
        prev = ""
        if day["entries"]:
            prev = day["entries"][-1].get("hash", "")
        else:
            for f in reversed([f for f in day_files(d) if f < date + ".json"]):
                es = read_day(os.path.join(d, f)).get("entries", [])
                if es:
                    prev = es[-1].get("hash", "")
                    break
        nums = [int(e["id"].rsplit("-", 1)[1]) for e in day["entries"]
                if re.search(r"-\d+$", e.get("id", ""))]
        eid = "%s-%03d" % (date, (max(nums) if nums else 0) + 1)
        e = {"id": eid, "time": hhmm, "kind": kind}
        for k in ("client", "task", "skill", "tool"):
            if k in kv:
                e[k] = kv[k]
        if minutes is not None:
            e["minutes"] = minutes
        if "billable" in kv:
            e["billable"] = truthy(kv["billable"])
        elif kind == "work":
            e["billable"] = True
        if "files" in kv:
            files = [x.strip() for x in kv["files"].split(",") if x.strip()]
            if files:
                e["files"] = files
        for k in ("outcome", "notes", "corrects"):
            if k in kv:
                e[k] = kv[k]
        if "sample" in kv:
            e["sample"] = truthy(kv["sample"])
        e["prev"] = prev
        e["hash"] = entry_hash(prev, e)
        day["entries"].append(e)
        write_day(path, day)
    return "logged %s (%s): %s" % (eid, kind, e.get("task") or e.get("notes") or "")


def log_verify(d=None):
    """Returns (ok, message)."""
    d = d or worklog_dir()
    prev_seen = ""
    n = 0
    for f in day_files(d):
        for e in read_day(os.path.join(d, f)).get("entries", []):
            if e.get("prev", "") != prev_seen:
                return False, "BROKEN at %s %s: link to the previous entry is broken (entry removed or reordered?)" % (f, e.get("id"))
            if entry_hash(prev_seen, e) != e.get("hash"):
                return False, "BROKEN at %s %s: entry content was changed after it was written" % (f, e.get("id"))
            prev_seen = e["hash"]
            n += 1
    return True, "OK: %d entries, chain intact" % n


LOG_HELP = """kit log: the work log. One line per task. Entries are never edited, only added.

  kit log add key=value ...       add an entry
  kit log list [date=YYYY-MM-DD]  show one day (default: today)
  kit log verify                  check that no entry was changed or removed

Fields for add (key=value; put quotes around values with spaces):
  task="..."          what was done (required for work entries)
  client="..."        client name as in context/clients.csv
  skill="..."         skill used; several: skill="summarize-thread, draft-reply"
  minutes=<number>    the user's own time, only if they said it. Never ask, never guess
  files="a.md,b.md"   output files, comma separated
  outcome=done|draft
  billable=no         own work that is not billed (default: billable)
  notes="..."         anything else, for example "Nothing sent"
  corrects=<id>       to fix an entry: add a new one that names the old id
  kind=note           a note instead of work (kind=work is the default)

Example: one job with several steps and files, logged once at the end:
  ./kit log add client="Bloem & Co" task="Summary, invoice details, totals and email" skill="summarize-thread, draft-reply" minutes=15 files="outputs/summary.md,outputs/email.md" outcome=draft notes="Nothing sent"

Entries of kind "tool" and "blocked" are written by the security check for each command it checks.
Only "work" entries count for hours: kit report from=YYYY-MM-DD to=YYYY-MM-DD"""


def cmd_log(args):
    sub = args[0] if args else ""
    if sub in ("", "help", "-h", "--help"):
        print(LOG_HELP)
        return 0
    kv = parse_kv(args[1:])
    if sub == "add":
        try:
            print(log_add(kv))
        except KitError as ex:
            fail(str(ex))
    elif sub == "list":
        date = kv.get("date") or now()[0]
        path = os.path.join(worklog_dir(), date + ".json")
        entries = read_day(path).get("entries", []) if os.path.exists(path) else []
        if not entries:
            print("no entries for " + date)
            return 0
        for e in entries:
            line = "%s %s [%s] " % (e["id"], e.get("time", ""), e.get("kind", ""))
            if e.get("client"):
                line += e["client"] + ": "
            line += e.get("task") or e.get("notes") or ""
            if e.get("minutes"):
                line += " (%s min)" % canonical(e["minutes"])
            if e.get("kind") == "work" and e.get("billable") is False:
                line += " [not billable]"
            if e.get("corrects"):
                line += " [corrects %s]" % e["corrects"]
            print(line)
    elif sub == "verify":
        ok, msg = log_verify()
        if ok:
            print(msg)
            return 0
        fail(msg)
    else:
        fail("Unknown: kit log %s\n\n%s" % (sub, LOG_HELP))
    return 0


# --------------------------------------------------------------------------
# Report
# --------------------------------------------------------------------------

def hours(minutes):
    """minutes -> Decimal hours, 2 decimals, half up."""
    return (Decimal(minutes) / Decimal(60)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def cmd_report(args):
    o = parse_kv(args)
    frm = o.get("from") or "0000-01-01"
    to = o.get("to") or "9999-12-31"
    by = o.get("by") or "client"
    fmt = o.get("format") or "text"
    if by not in ("client", "skill", "day"):
        fail("Error: by must be client, skill or day")
    if fmt not in ("text", "md", "json"):
        fail("Error: format must be text, md or json")
    for k, v in (("from", frm), ("to", to)):
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", v):
            fail("Error: %s must be a date like 2026-12-01" % k)
    d = worklog_dir()
    groups = {}
    missing = []
    with_samples = truthy(o.get("samples", ""))
    skipped_samples = 0
    entries = [(f[:-5], e) for f in day_files(d) for e in read_day(os.path.join(d, f)).get("entries", [])]
    ids = {e.get("id") for _, e in entries}
    # A correction replaces the entry it corrects, and counts on the day of that original entry,
    # so a month that is already invoiced does not change. A correction of a correction works the same way.
    corrected_by = {}
    for _, e in entries:
        if e.get("corrects") in ids:
            corrected_by[e["corrects"]] = e

    def final(e):
        seen = set()
        while e.get("id") in corrected_by and e.get("id") not in seen:
            seen.add(e.get("id"))
            e = corrected_by[e["id"]]
        return e
    for date, orig in entries:
        if orig.get("corrects") in ids:
            continue  # counted at the original entry
        if date < frm or date > to:
            continue
        e = final(orig)
        if e.get("kind") != "work":
            continue
        if o.get("client") and (e.get("client", "").lower() != o["client"].lower()):
            continue
        if "billable" in o and o["billable"] != "":
            want = truthy(o["billable"])
            if (e.get("billable") is not False) != want:
                continue
        if e.get("sample") is True and not with_samples:
            skipped_samples += 1
            continue
        if "minutes" not in e:
            missing.append((date, e.get("id", ""), e.get("task", "")))
            continue
        key = {"client": e.get("client") or "(no client)",
               "skill": e.get("skill") or "(none)", "day": date}[by]
        g = groups.setdefault(key, [Decimal(0), Decimal(0)])
        g[0] += Decimal(str(e["minutes"]))
        if e.get("billable") is not False:
            g[1] += Decimal(str(e["minutes"]))
    tot = sum((g[0] for g in groups.values()), Decimal(0))
    totb = sum((g[1] for g in groups.values()), Decimal(0))
    keys = sorted(groups)
    total_line = "Total: %s h, billable %s h" % (hours(tot), hours(totb))
    miss_lines = []
    if missing:
        miss_lines = ["", "%d work entries have no minutes and are NOT counted:" % len(missing)]
        miss_lines += ["- %s: %s" % (i, t) for (_, i, t) in missing]
    if skipped_samples:
        miss_lines += ["", "%d sample entries are not counted (add samples=yes to count them)." % skipped_samples]
    if fmt == "json":
        out = {"from": frm, "to": to, "by": by,
               "groups": {k: {"hours": float(hours(groups[k][0])),
                              "billable_hours": float(hours(groups[k][1]))} for k in keys},
               "total_hours": float(hours(tot)), "billable_hours": float(hours(totb)),
               "entries_without_minutes": [{"date": a, "id": b, "task": c} for a, b, c in missing],
               "sample_entries_skipped": skipped_samples}
        text = json.dumps(out, indent=2, ensure_ascii=False)
    elif fmt == "md":
        lines = ["# Hours report %s to %s" % (frm, to), "",
                 "| %s | Hours | Billable hours |" % by, "|---|---|---|"]
        lines += ["| %s | %s | %s |" % (k, hours(groups[k][0]), hours(groups[k][1])) for k in keys]
        lines += ["", total_line] + miss_lines
        text = "\n".join(lines)
    else:
        lines = ["Hours report %s to %s" % (frm, to), ""]
        lines += ["%s %7s h   billable %7s h" % (k.ljust(24), hours(groups[k][0]), hours(groups[k][1]))
                  for k in keys]
        lines += ["", total_line] + miss_lines
        text = "\n".join(lines)
    print(text)
    if o.get("save") and truthy(o["save"]):
        name = "%s-hours-report.%s" % (now()[0], "json" if fmt == "json" else "md")
        os.makedirs(os.path.join(ROOT, "outputs"), exist_ok=True)
        with open(os.path.join(ROOT, "outputs", name), "w", encoding="utf-8") as f:
            f.write(text + "\n")
        print("Saved outputs/" + name)
    return 0


# --------------------------------------------------------------------------
# Security engine
# --------------------------------------------------------------------------

STRICT = {"allow": 0, "ask": 1, "deny": 2}


def stricter(a, b):
    return a if STRICT[a] >= STRICT[b] else b


def rx(p):
    return re.compile(p, re.IGNORECASE)


def rule_parts(r):
    """A rule is a regex string, or {"match": regex, "why": plain explanation for the user}."""
    if isinstance(r, dict):
        return r["match"], r.get("why", "")
    return r, ""


def load_rules():
    """Load rules.json plus extensions. Returns (rules, loaded_names, warnings)."""
    with open(os.path.join(ROOT, "security", "rules.json"), encoding="utf-8") as f:
        rules = json.load(f)
    loaded, warnings = [], []
    ext_dir = os.path.join(ROOT, "security", "extensions")
    files = sorted(x for x in os.listdir(ext_dir) if x.endswith(".json")) if os.path.isdir(ext_dir) else []
    list_keys = ["read_deny", "write_deny", "command_deny", "command_ask", "mcp_tool_rules",
                 "blocked_mcp_servers", "injection_patterns", "confidential_terms"]
    for name in files:
        try:
            with open(os.path.join(ext_dir, name), encoding="utf-8") as f:
                ext = json.load(f)
            if not isinstance(ext, dict):
                raise ValueError("top level is not an object")
        except Exception as ex:
            warnings.append("%s: not valid JSON, ignored (%s)" % (name, ex))
            continue
        loaded.append(name)
        for key, val in ext.items():
            if key == "description":
                continue
            if key in ("command_allow", "write_allow", "write_ask", "levels", "level_allow"):
                warnings.append('%s: "%s" would loosen the rules. Edit rules.json by hand for that. Ignored.' % (name, key))
            elif key in list_keys:
                cur = rules.setdefault(key, [])
                for item in val:
                    if item not in cur:
                        cur.append(item)
            elif key == "actions":
                acts = rules.setdefault("actions", {})
                for a, dec in val.items():
                    acts[a] = stricter(acts[a], dec) if a in acts else dec
            elif key == "scan_patterns":
                rules.setdefault("scan_patterns", {}).update(val)
            elif key == "default_decision":
                rules["default_decision"] = stricter(rules.get("default_decision", "ask"), val)
            else:
                warnings.append('%s: unknown key "%s", ignored' % (name, key))
    rules["_level"] = read_level()
    return rules, loaded, warnings


def glob_re(g):
    """Turn a glob into a regex that must match the whole path."""
    if g.startswith("~/"):
        g = os.path.expanduser("~").replace("\\", "/") + g[1:]
    if g == "**":
        return rx(r".*")
    out = ""
    i = 0
    trailing = g.endswith("/**")
    if trailing:
        g = g[:-3]
    while i < len(g):
        if g.startswith("**/", i):
            out += "(?:.*/)?"
            i += 3
        elif g[i] == "*":
            out += "[^/]*"
            i += 1
        elif g[i] == "?":
            out += "[^/]"
            i += 1
        else:
            out += re.escape(g[i])
            i += 1
    if trailing:
        out += "(?:/.*)?"
    return rx("^" + out + "$")


# The folder that relative paths start from. The kit folder, unless the hook learns the AI tool's own folder.
CWD = [ROOT]


def locate(p):
    if p.startswith("~/") or p == "~":
        p = os.path.join(os.path.expanduser("~"), p[2:])
    full = p if os.path.isabs(p) else os.path.join(CWD[0], p)
    full = os.path.normpath(full)
    if os.path.exists(full):
        ab = os.path.realpath(full)
    else:
        ab = os.path.join(os.path.realpath(os.path.dirname(full)), os.path.basename(full))
    try:
        rel = os.path.relpath(ab, ROOT).replace("\\", "/")
    except ValueError:  # another drive on Windows
        rel = ab.replace("\\", "/")
    outside = rel.startswith("..") or os.path.isabs(rel)
    return {"abs": ab.replace("\\", "/"), "rel": rel, "outside": outside}


def path_match(globs, loc):
    for g in globs:
        r = glob_re(g)
        if r.match(loc["abs"]) or (not loc["outside"] and r.match(loc["rel"])):
            return g
    return None


LEVELS = ("strict", "basic", "auto")
LEVEL_FILE = os.path.join(ROOT, "security", "level")


def read_level():
    """The security level: strict, basic (default) or auto. Only the user changes it, with: kit level <name>."""
    try:
        with open(LEVEL_FILE, encoding="utf-8") as f:
            v = f.read().strip().lower()
        return v if v in LEVELS else "basic"
    except OSError:
        return "basic"


def level_rules(rules):
    lv = rules.get("_level") or "basic"
    return lv, rules.get("levels", {}).get(lv, {})


def check_path(rules, mode, p):
    loc = locate(p)
    rel = loc["rel"]
    lv, lr = level_rules(rules)
    g = path_match(rules.get("read_deny", []), loc)
    if g:
        return "deny", "%s is a secret or private file (rule %s)" % (rel, g)
    if mode == "read":
        if loc["outside"]:
            dec = lr.get("read_outside", "ask")
            return dec, "The AI wants to read a file outside the kit folder: %s" % p
        return "allow", "inside kit folder"
    if loc["outside"]:
        return "deny", "writing outside the kit folder is not allowed (%s)" % p
    g = path_match(rules.get("write_deny", []), loc)
    if g:
        return "deny", "%s is protected (rule %s). Only the owner edits it by hand" % (rel, g)
    g = path_match(rules.get("write_allow", []), loc)
    if g:
        return "allow", "%s is a normal output location" % rel
    g = path_match(lr.get("write_allow", []), loc)
    if g:
        return "allow", "%s may be changed at level %s" % (rel, lv)
    g = path_match(rules.get("write_ask", []), loc)
    if g:
        return "ask", "The AI wants to change %s." % rel
    return rules.get("default_decision", "ask"), "The AI wants to write %s." % rel


# Redirects that only move error messages around or throw output away. They write no file.
SAFE_REDIRECT = re.compile(r"(?<![\w>&])(?:[12]?>&[12]|&>\s*/dev/null|[12]?>\s*/dev/null)(?=\s|$|[;&|])")
# Heredoc: cat > file <<'EOF' ... EOF. The body is data, not commands.
HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][\w-]*)\1[^\n]*\n(.*?)(?:\n\2[ \t]*(?=\n|$)|$)", re.S)
# Commands whose file arguments must be readable like the Read tool.
READ_ONLY = ("cat", "head", "tail", "wc", "grep", "ls", "sort", "cut", "nl", "file", "stat", "tr")
WRITERS = ("mkdir", "touch", "cp", "mv")
KIT_NAMES = ("kit", "./kit", ".\\kit", "kit.cmd", "./kit.cmd", ".\\kit.cmd")
# git options that write files, run programs or point git at other files. Blocked at every level.
GIT_BAD = ("--output", "--no-index", "--ext-diff", "--textconv", "--exec-path", "--git-dir", "--work-tree",
           "--upload-pack", "--config-env", "--output-directory", "--open-files-in-pager")
FIND_ACTIONS = {"-exec", "-execdir", "-ok", "-okdir", "-delete", "-fls"}
PLAIN_PATH_HINT = "Use a plain file path instead (no { }, <, $ or ~name)."


def strip_heredocs(cmd):
    """Remove heredoc bodies. Returns (command, has_substitution_in_an_unquoted_body)."""
    subst = []

    def repl(m):
        if not m.group(1) and ("$(" in m.group(3) or "`" in m.group(3)):
            subst.append(True)
        return " "
    return HEREDOC.sub(repl, cmd), bool(subst)


def split_command(cmd):
    """Split a shell command into parts at && || ; | and newlines, outside quotes.
    Returns (parts, flags). flags can hold: subst ($( ), backticks, <( ), ( )), background (a lone &),
    write (a > redirect), unclosed (a quote that never closes)."""
    parts, cur, flags = [], [], set()
    i, q, n = 0, None, len(cmd)
    while i < n:
        c, two = cmd[i], cmd[i:i + 2]
        if q:
            if q == '"' and (c == "`" or two == "$("):
                flags.add("subst")
            cur.append(c)
            if c == "\\" and q == '"' and i + 1 < n:
                cur.append(cmd[i + 1])
                i += 1
            elif c == q:
                q = None
            i += 1
            continue
        if c in "'\"":
            q = c
        elif c == "\\" and i + 1 < n:
            cur.append(c + cmd[i + 1])
            i += 2
            continue
        elif two in ("&&", "||"):
            parts.append("".join(cur))
            cur = []
            i += 2
            continue
        elif c in ";|\n":
            parts.append("".join(cur))
            cur = []
            i += 1
            continue
        elif c == "&":
            flags.add("background")
        elif c == ">":
            flags.add("write")
        elif c in "`()" or two == "$(":
            flags.add("subst")
        cur.append(c)
        i += 1
    if q:
        flags.add("unclosed")
    parts.append("".join(cur))
    return [p.strip() for p in parts if p.strip()], flags


def command_name(word):
    """Lowercase command name without .exe, so Cat, HEAD and cat.exe count as cat, head and cat."""
    name = word.lower()
    return name[:-4] if name.endswith(".exe") else name


def unquoted(part):
    return re.sub(r"'[^']*'|\"[^\"]*\"", "", part)


def expand(a):
    """A path argument, with globs expanded inside the current folder."""
    import glob
    full = os.path.expanduser(a)
    if any(ch in a for ch in "*?["):
        base = full if os.path.isabs(full) else os.path.join(CWD[0], full)
        return glob.glob(base) or [a]
    return [a]


def worst(results):
    """The strictest of several (decision, reason) results, or None if all are fine."""
    bad = [r for r in results if r and r[0] != "allow"]
    if not bad:
        return None
    return max(bad, key=lambda r: STRICT[r[0]])


def check_file_args(rules, paths, mode="read"):
    """Every path must pass the read (or write) check. Returns None or (decision, reason)."""
    out = []
    for a in paths:
        if a.startswith("~") and not (a == "~" or a.startswith("~/")):
            return "deny", "a ~name path can point outside the kit. " + PLAIN_PATH_HINT
        for p in expand(a):
            out.append(check_path(rules, mode, p))
    return worst(out)


def check_folders(rules, folders):
    """Searching whole folders is fine inside the kit, but not through a folder that holds private files
    (the kit folder itself holds secrets/ and .env)."""
    import glob
    bad = check_file_args(rules, folders)
    if bad:
        return bad
    for f in folders:
        full = os.path.expanduser(f)
        full = os.path.realpath(full if os.path.isabs(full) else os.path.join(CWD[0], full))
        if not os.path.isdir(full):
            continue
        for private in [os.path.join(ROOT, "secrets")] + glob.glob(os.path.join(ROOT, ".env*")):
            pr = os.path.realpath(private)
            if pr == full or pr.startswith(full + os.sep):
                return "deny", ("a search through %s would also reach private files (secrets/, .env). "
                                "Search the folders you need instead, like context/ or inbox/." % (f if f != "." else "the whole kit"))
    return None


def redirect_targets(part):
    """Files a part writes with > or >>, as (path, replaces_file)."""
    return [(m.group(2), m.group(1) == ">") for m in re.finditer(r"(>>?)\s*([^\s;&|<>]+)", unquoted(part))]


def overwrite_check(p):
    """Replacing a file that already exists in outputs/ asks first: the old version would be lost."""
    loc = locate(p)
    if not loc["outside"] and loc["rel"].startswith("outputs/") and os.path.isfile(loc["abs"]):
        name, ext = os.path.splitext(loc["rel"])
        return "ask", ("This replaces %s, which already exists. The old version is lost. "
                       "To keep it, save under a new name like %s-v2%s." % (loc["rel"], name, ext))
    return None


def check_args(rules, name, part):
    """Extra checks for allowed commands whose arguments reach files. Returns None or (decision, reason)."""
    import shlex
    reads = name in READ_ONLY or name in WRITERS or name in ("date", "git", "find") or name in KIT_NAMES
    if not reads:
        return None
    if name in KIT_NAMES:
        # Only "kit check scan <file>" reads a file the user names. Other kit commands check their own input.
        try:
            rest = shlex.split(part)[1:]
        except ValueError:
            return "ask", "could not read the command"
        if rest[:2] == ["check", "scan"] and len(rest) > 2:
            if "$" in rest[2] or any(ch in rest[2] for ch in "{}<"):
                return "deny", "a $ name or braces could point to any file. " + PLAIN_PATH_HINT
            return check_file_args(rules, rest[2:3])
        return None
    if "$" in re.sub(r"'[^']*'", "", part):
        return "deny", "a $ name could point to any file. " + PLAIN_PATH_HINT
    odd = "<" if name == "find" else "{}<"  # find uses {} for -exec, which asks below
    if any(ch in unquoted(part).replace("<(", "") for ch in odd):
        return "deny", "braces or < can point to other files. " + PLAIN_PATH_HINT
    try:
        words = shlex.split(part)
    except ValueError:
        return "ask", "could not read the command"
    rest = words[1:]
    if name == "date":
        # BSD/macOS date -j -f is a date format, not a file. GNU date -f reads a file (and refuses -j).
        if "-j" not in rest and any(w.startswith("-f") or w.startswith("--file") for w in rest):
            return "deny", "date -f reads a file. Use ./kit or cat to read files."
        return None
    if name == "git":
        for w in rest[1:]:
            opt = w.split("=", 1)[0]
            if opt == "-c" or opt == "-C" or (opt.startswith("--") and len(opt) >= 4 and
                                             any(b.startswith(opt) for b in GIT_BAD)):
                return "deny", "git option %s can write or read other files. Use plain git status, log, diff or show." % opt[:30]
        return None
    if name == "find":
        act = next((w for w in rest if w in FIND_ACTIONS or w.startswith("-fprint")), None)
        if act:
            return "ask", "find with %s runs, deletes or writes files" % act
        starts = []
        for w in rest:
            if w.startswith("-") or w in ("(", "!", ")"):
                break
            starts.append(w)
        return check_file_args(rules, starts or ["."])  # find shows names, not file contents
    flags = [w for w in rest if w.startswith("-") and w != "-"]
    args = [w for w in rest if not w.startswith("-") or w == "-"]
    if name in WRITERS:
        if name == "touch" or name == "mkdir":
            return check_file_args(rules, args, "write")
        if len(args) < 2:
            return "ask", "could not tell what %s copies or moves" % name
        src = check_file_args(rules, args[:-1], "write" if name == "mv" else "read")
        return worst([src, check_file_args(rules, args[-1:], "write")])
    if any(f.startswith("--") and ("file" in f or "from" in f or "output" in f) for f in flags):
        return "deny", "an option that reads a list of files or writes a file. " + PLAIN_PATH_HINT
    if name == "sort" and any(not f.startswith("--") and "o" in f for f in flags):
        return "ask", "sort -o writes a file"
    if name == "grep":
        pattern_in_flag, recursive = False, False
        for f in flags:
            if f.startswith("--recursive") or f.startswith("--dereference-recursive") or f.startswith("--dir"):
                recursive = True
            if f.startswith("--regexp"):
                pattern_in_flag = True
            if not f.startswith("--"):
                for ch in f[1:]:
                    if ch in "rRd":
                        recursive = True
                    if ch == "f":
                        return "deny", "grep -f reads patterns from a file. Put the search text in the command."
                    if ch == "e":
                        pattern_in_flag = True
                        break  # the rest of this word is the pattern
        if not pattern_in_flag and args:
            args = args[1:]  # the first argument is the search text, not a file
        if recursive:
            return check_folders(rules, [a for a in args if a != "-"] or ["."])
    return check_file_args(rules, [a for a in args if a != "-"])


def check_part(rules, part):
    """Decision for one simple command (no chain). Returns (decision, reason) or (None, reason)."""
    lv, lr = level_rules(rules)
    words = part.split()
    name = command_name(words[0]) if words else ""
    # A simple loop: "for x in a b c; do <command>; done". The loop words are data; the command inside is checked.
    if name == "for" and re.match(r"^for\s+[A-Za-z_]\w*\s+in(\s|$)", part):
        return "allow", "a loop over a list of words"
    if name == "done" and len(words) == 1:
        return "allow", "end of a loop"
    if name == "do" and len(words) == 1:
        return "allow", "start of a loop body"
    if name == "do" and len(words) > 1:
        return check_part(rules, part[part.index("do") + 2:].strip())
    # sed that only prints lines (sed -n '1,40p' file) just reads.
    if name == "sed":
        import shlex
        try:
            sw = shlex.split(part)[1:]
        except ValueError:
            sw = []
        flags = [w for w in sw if w.startswith("-")]
        args = [w for w in sw if not w.startswith("-")]
        if flags == ["-n"] and args and re.match(r"^(\d+|\$)(,(\d+|\$))?p$", args[0]):
            bad = check_file_args(rules, args[1:]) if args[1:] else None
            if "$" in unquoted(part).replace("$p", "") or any(ch in unquoted(part) for ch in "{}<"):
                bad = ("deny", "a $ name or braces could point to any file. " + PLAIN_PATH_HINT)
            return bad or ("allow", "sed that only prints lines")
    if name == "cd":
        target = os.path.expanduser(" ".join(words[1:]).strip("\"'") or "~")
        full = os.path.realpath(target if os.path.isabs(target) else os.path.join(CWD[0], target))
        CWD[0] = full  # later parts of the chain run there
        loc = locate(full)
        if not loc["outside"] or lr.get("read_outside") == "allow":
            return "allow", "cd inside the kit folder"
        return None, "cd to a folder outside the kit"
    if name == "rm":
        import shlex
        try:
            targets = [w for w in shlex.split(part)[1:] if not w.startswith("-")]
        except ValueError:
            targets = []
        bad = check_file_args(rules, targets, "write") if targets else None
        if bad and bad[0] == "deny":
            return bad
    for r in rules.get("command_allow", []):
        if rx(r).search(part):
            bad = check_args(rules, name, part)
            if bad:
                return bad
            return "allow", "command matches allow rule " + r
    if name in WRITERS:
        if lr.get("file_changes") == "allow" or name in ("mkdir", "touch"):
            bad = check_args(rules, name, part)
            if not bad:
                return "allow", "%s inside places you may change at level %s" % (name, lv)
            if bad[0] == "deny":
                return bad
    for r in rules.get("level_allow", {}).get(lv, []):
        if rx(r).search(part):
            return "allow", "allowed at level %s (rule %s)" % (lv, r)
    for r in rules.get("command_ask", []):
        pat, why = rule_parts(r)
        if rx(pat).search(part):
            return "ask", why or "command matches ask rule " + pat
    if lr.get("unknown_command") == "allow":
        return "allow", "level %s allows other commands" % lv
    return None, "The AI wants to run a command the kit does not know. Approve it only if you understand what it does."


def check_command(rules, cmd):
    cmd = cmd.strip()
    for r in rules.get("command_deny", []):
        pat, why = rule_parts(r)
        if rx(pat).search(cmd):
            return "deny", why or "command matches deny rule " + pat
    lv, lr = level_rules(rules)
    body, heredoc_subst = strip_heredocs(SAFE_REDIRECT.sub(" ", cmd))
    parts, flags = split_command(body)
    if heredoc_subst:
        flags.add("subst")
    saved = CWD[0]
    try:
        results = []
        for p in parts:
            res = check_part(rules, p)
            targets = redirect_targets(p)
            if targets:
                w = check_file_args(rules, [t for t, _ in targets], "write")
                if not w:
                    w = worst([overwrite_check(t) for t, replaces in targets if replaces])
                if w and (w[0] == "deny" or res[0] == "allow"):
                    res = w
            results.append((p, res))
    finally:
        CWD[0] = saved
    for p, (dec, why) in results:
        if dec == "deny":
            return "deny", why
    flags.discard("write")  # each > target was checked above
    if lr.get("unknown_command") == "allow":
        flags.discard("background")
        flags.discard("subst")
    if not flags and results and all(dec == "allow" for _, (dec, _) in results):
        if len(results) == 1:
            return results[0][1]
        return "allow", "every part of the chain is allowed"
    for p, (dec, why) in results:
        if dec == "ask":
            return "ask", why if len(results) == 1 else "%s (in: %s)" % (why, p[:60])
    default = rules.get("default_decision", "ask")
    if "subst" in flags or "unclosed" in flags:
        return default, "The command runs another command inside it, so the kit cannot check it. Approve it only if you understand it."
    if "background" in flags:
        return default, "The command keeps running in the background. Approve it only if you understand it."
    for p, (dec, why) in results:
        if dec != "allow":
            return default, why if len(results) == 1 else "%s (in: %s)" % (why, p[:60])
    return default, "The AI wants to run a command the kit does not know. Approve it only if you understand what it does."


def check_tool(rules, name):
    if not name.startswith("mcp__"):
        return "allow", "not a connector tool"
    parts = name.split("__")
    server = parts[1] if len(parts) > 1 else ""
    tool = "_".join(parts[2:]).lower()
    for b in rules.get("blocked_mcp_servers", []):
        if b.lower() in server.lower():
            return "deny", "connector %s is blocked" % server
    best, why = None, None
    for rule in rules.get("mcp_tool_rules", []):
        if rx(rule["match"]).search(tool):
            if best is None or STRICT[rule["decision"]] > STRICT[best]:
                best = rule["decision"]
                why = rule.get("why") or 'connector tool "%s" matches rule "%s"' % (tool, rule["match"])
    if best:
        return best, why
    return rules.get("default_decision", "ask"), 'connector tool "%s" matches no rule' % tool


def mask(s):
    return "***" if len(s) <= 6 else s[:4] + "***" + s[-2:]


def luhn(digits):
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def scan_text(rules, text):
    findings = []
    for ln, line in enumerate(text.splitlines(), 1):
        for name, pat in rules.get("scan_patterns", {}).items():
            for m in rx(pat["regex"]).finditer(line):
                findings.append({"type": name, "severity": pat["severity"], "line": ln, "snippet": mask(m.group(0))})
        if rules.get("card_number_check"):
            for m in rx(r"\b(?:\d[ -]?){13,19}\b").finditer(line):
                digits = re.sub(r"\D", "", m.group(0))
                if 13 <= len(digits) <= 19 and luhn(digits):
                    findings.append({"type": "card_number", "severity": "high", "line": ln, "snippet": mask(digits)})
        for pat in rules.get("injection_patterns", []):
            if rx(pat).search(line):
                findings.append({"type": "prompt_injection", "severity": "high", "line": ln, "snippet": line.strip()[:80]})
        for term in rules.get("confidential_terms", []):
            if term and term.lower() in line.lower():
                findings.append({"type": "confidential_term", "severity": "medium", "line": ln, "snippet": term})
    return findings


def selftest():
    """Returns (passed, failed, failure_lines, loaded, warnings)."""
    rules, loaded, warnings = load_rules()
    passed, failed, lines = 0, 0, []
    tdir = os.path.join(ROOT, "security", "tests")
    for f in sorted(x for x in os.listdir(tdir) if x.endswith(".json")):
        with open(os.path.join(tdir, f), encoding="utf-8") as fh:
            cases = json.load(fh)["cases"]
        for c in cases:
            t, inp, exp = c["type"], c["input"], c["expect"]
            rules["_level"] = c.get("level", "basic")
            if t == "command":
                got = check_command(rules, inp)[0]
            elif t in ("read", "write"):
                got = check_path(rules, t, inp)[0]
            elif t == "tool":
                got = check_tool(rules, inp)[0]
            else:
                types = {x["type"] for x in scan_text(rules, inp)}
                got = exp if (exp in types if exp != "none" else not types) else (",".join(sorted(types)) or "none")
            if got == exp:
                passed += 1
            else:
                failed += 1
                lines.append("FAIL %s: [%s] %s %s expected %s, got %s" % (f, rules["_level"], t, inp[:70], exp, got))
    return passed, failed, lines, loaded, warnings


def core_files():
    """Everything in core/, plus kit, kit.cmd, security/rules.json (relative paths, sorted)."""
    out = []
    for base, dirs, files in os.walk(os.path.join(ROOT, "core")):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for f in files:
            # Files the computer makes by itself (Finder, Windows Explorer) must not break the seal.
            if f.endswith(".pyc") or f.startswith(".") or f.lower() in ("thumbs.db", "desktop.ini"):
                continue
            out.append(os.path.relpath(os.path.join(base, f), ROOT).replace("\\", "/"))
    for extra in ("kit", "kit.cmd", "security/rules.json"):
        if os.path.exists(os.path.join(ROOT, extra)):
            out.append(extra)
    return sorted(set(out))


def file_sha(rel):
    with open(os.path.join(ROOT, rel), "rb") as f:
        return sha256_hex(f.read())


SEAL = os.path.join(ROOT, "setup", "core.sha256.json")


def integrity():
    """Returns (ok, lines). lines are the messages to print."""
    if not os.path.exists(SEAL):
        return False, ["No seal yet. Run: kit check seal"]
    with open(SEAL, encoding="utf-8") as f:
        seal = json.load(f)
    now_files = {p: file_sha(p) for p in core_files()}
    bad = [p for p in sorted(set(seal) | set(now_files)) if seal.get(p) != now_files.get(p)]
    if bad:
        return False, ["CHANGED: " + p for p in bad]
    return True, ["OK: seal matches %d files" % len(seal)]


def cmd_check(args):
    sub = args[0] if args else ""
    rest = " ".join(args[1:])
    if sub in ("seal", "integrity"):
        if sub == "seal":
            seal = {p: file_sha(p) for p in core_files()}
            os.makedirs(os.path.dirname(SEAL), exist_ok=True)
            with open(SEAL, "w", encoding="utf-8", newline="\n") as f:
                json.dump(seal, f, indent=2)
                f.write("\n")
            print("Sealed %d files in setup/core.sha256.json" % len(seal))
            return 0
        ok, lines = integrity()
        if ok:
            print(lines[0])
            return 0
        sys.stdout.write("\n".join(lines) + "\n")
        return 1
    if sub == "selftest":
        p, f, lines, loaded, warnings = selftest()
        for w in warnings:
            sys.stderr.write("WARNING: " + w + "\n")
        for ln in lines:
            print(ln)
        print("%d passed, %d failed. Extensions loaded: %s" % (p, f, ", ".join(loaded) or "none"))
        return 1 if f else 0
    rules, loaded, warnings = load_rules()
    for w in warnings:
        sys.stderr.write("WARNING: " + w + "\n")
    if sub in ("command", "read", "write", "tool"):
        if sub == "command":
            dec, why = check_command(rules, rest)
        elif sub == "tool":
            dec, why = check_tool(rules, rest)
        else:
            dec, why = check_path(rules, sub, rest)
        print(json.dumps({"decision": dec, "reason": why}, indent=2, ensure_ascii=False))
        return 2 if dec == "deny" else 0
    if sub == "scan":
        target = args[1] if len(args) > 1 else ""
        full = os.path.join(ROOT, target) if target else ""
        if not target or not os.path.isfile(full):
            fail("Give a file that exists.")
        with open(full, encoding="utf-8", errors="replace") as f:
            findings = scan_text(rules, f.read())
        print(json.dumps({"file": target, "clean": not findings, "findings": findings}, indent=2, ensure_ascii=False))
        return 2 if any(x["severity"] == "high" for x in findings) else 0
    if sub == "show":
        print(json.dumps({"extensions_loaded": loaded, "warnings": warnings, "rules": rules}, indent=2, ensure_ascii=False))
        return 0
    fail("Usage: kit check scan|command|read|write|tool|selftest|show|integrity|seal\nRun kit help to see all commands.")


def hook_log_text(name, target):
    """What the hook writes in the work log: the command, with Google search words and addresses left out."""
    t = target[len(ROOT):].lstrip("/") if target.startswith(ROOT) else target
    if name == "Bash" and re.search(r"\bkit(\.cmd)?\s+google\b", t):
        words = t.split()
        i = next(k for k, w in enumerate(words) if w == "google")
        t = " ".join(words[:i + 3]) + (" ..." if len(words) > i + 3 else "")
    return ("%s: %s" % (name, t))[:200]


LEVEL_TEXT = {
    "strict": "Strict: the most questions. Also asks before changing your business files in context/ and inbox/, and before anything unusual.",
    "basic": "Basic (default): asks only before things that matter: deleting, moving or replacing files, creating or changing a skill, installing software, running new code, reading outside the kit folder, and Google drafts or sign-in.",
    "auto": "Auto: the fewest questions. Still asks before deleting files, installing software and anything in your Google account.",
}


def cmd_level(args):
    """kit level: show the security level. kit level <strict|basic|auto>: change it (the user does this, not the AI)."""
    if not args:
        lv = read_level()
        print("Security level: " + LEVEL_TEXT[lv])
        print("Change it in your own terminal with: ./kit level strict, ./kit level basic or ./kit level auto")
        return 0
    want = args[0].strip().lower()
    if want not in LEVELS:
        fail("Error: level must be strict, basic or auto")
    with open(LEVEL_FILE, "w", encoding="utf-8", newline="\n") as f:
        f.write(want + "\n")
    print("Security level is now: " + LEVEL_TEXT[want])
    print("Always the same at every level: secrets stay unreadable, the kit's own rules and code stay locked, and deleting, sending or sharing always asks first.")
    return 0


def cmd_hook():
    """Claude Code PreToolUse hook. Any error blocks the tool call (exit 2): it never fails open."""
    try:
        return hook_decide()
    except SystemExit:
        raise
    except BaseException as ex:  # noqa: B902 - fail closed on anything
        try:
            sys.stderr.write("Security hook error: %s\n" % ex)
        except Exception:
            pass
        return 2


def hook_decide():
    raw = sys.stdin.buffer.read().decode("utf-8", "replace")
    try:
        ev = json.loads(raw)
    except ValueError:
        sys.stderr.write("Security hook error: the AI tool sent something that is not JSON\n")
        return 2
    if not isinstance(ev, dict):
        sys.stderr.write("Security hook error: unexpected input\n")
        return 2
    if os.path.exists(SEAL):
        ok, lines = integrity()
        if not ok:
            first = lines[0].replace("CHANGED: ", "")
            sys.stderr.write("Security files were changed (%s). Stopped. Tell the kit owner, or restore the locked files with: git checkout -- core kit kit.cmd security/rules.json\n" % first)
            return 2
    cwd = ev.get("cwd")
    if isinstance(cwd, str) and os.path.isdir(cwd):
        CWD[0] = os.path.realpath(cwd)
    name = ev.get("tool_name", "")
    ti = ev.get("tool_input") or {}
    if not isinstance(ti, dict):
        raise ValueError("tool_input is not an object")
    rules, _, _ = load_rules()
    quiet = False  # allowed reads are not logged
    if name == "Bash":
        target = ti.get("command", "")
        dec, why = check_command(rules, target)
    elif name == "Read":
        target = ti["file_path"]
        dec, why = check_path(rules, "read", target)
        quiet = True
    elif name in ("Grep", "Glob"):
        target = ti.get("path") or CWD[0]
        dec, why = check_path(rules, "read", target)
        quiet = True
    elif name in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        target = ti.get("file_path") or ti["notebook_path"]
        dec, why = check_path(rules, "write", target)
        if name == "Write" and dec == "allow":
            dec, why = overwrite_check(target) or (dec, why)
    elif name.startswith("mcp__"):
        target = name
        dec, why = check_tool(rules, name)
    else:
        return 0
    if not (quiet and dec == "allow"):
        try:
            log_add({"kind": "blocked" if dec == "deny" else "tool", "tool": "claude-code",
                     "task": hook_log_text(name, target), "outcome": dec, "notes": why})
        except Exception:
            pass  # a failure to log must not stop the hook
    if dec == "deny":
        sys.stderr.write("Blocked by security rules: %s\n" % why)
        return 2
    # Say "allow" out loud too: otherwise the AI tool falls back to its own rules and asks anyway.
    out = json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": dec,
                                             "permissionDecisionReason": why}}, separators=(",", ":"))
    sys.stdout.write(out + "\n")
    return 0


# --------------------------------------------------------------------------
# calc
# --------------------------------------------------------------------------

CALC_ERR = 'Use only numbers and + - * / ( ). Example: calc "(4+5+3)*95"'


def cmd_calc(args):
    expr = " ".join(args)
    if not re.match(r"^[0-9+\-*/().\s]*$", expr) or "**" in expr or "//" in expr:
        fail(CALC_ERR)
    toks = re.findall(r"\d+\.?\d*|\.\d+|[+\-*/()]|\S", expr)
    pos = [0]

    def peek():
        return toks[pos[0]] if pos[0] < len(toks) else None

    def take():
        pos[0] += 1
        return toks[pos[0] - 1]

    def expr_():
        v = term()
        while peek() in ("+", "-"):
            v = v + term() if take() == "+" else v - term()
        return v

    def term():
        v = unary()
        while peek() in ("*", "/"):
            if take() == "*":
                v = v * unary()
            else:
                v = v / unary()  # Decimal raises on zero
        return v

    def unary():
        t = peek()
        if t == "-":
            take()
            return -unary()
        if t == "+":
            take()
            return unary()
        if t == "(":
            take()
            v = expr_()
            if take() != ")":
                raise ValueError
            return v
        if t is None:
            raise ValueError
        take()
        return Decimal(t)  # raises on junk such as "1.2.3" or a lone "."

    try:
        v = expr_()
        if pos[0] != len(toks):
            raise ValueError
        out = v.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except (ValueError, InvalidOperation, ZeroDivisionError, IndexError, ArithmeticError):
        fail("That is not a valid calculation.")
    if out == 0:
        out = abs(out)  # no "-0.00"
    print(format(out, "f"))
    return 0


# --------------------------------------------------------------------------
# pdf and doctor
# --------------------------------------------------------------------------

def find_browser():
    if sys.platform == "darwin":
        c = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
             "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
             "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
             "/Applications/Chromium.app/Contents/MacOS/Chromium"]
    elif sys.platform.startswith("win"):
        pf86, pf, la = (os.environ.get(k, "") for k in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"))
        c = [pf86 + r"\Microsoft\Edge\Application\msedge.exe", pf + r"\Microsoft\Edge\Application\msedge.exe",
             pf + r"\Google\Chrome\Application\chrome.exe", la + r"\Google\Chrome\Application\chrome.exe"]
    else:
        c = ["/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser", "/usr/bin/microsoft-edge"]
    for p in c:
        if os.path.isfile(p):
            return p
    return None


def inside(path, folder):
    return os.path.realpath(path).startswith(os.path.realpath(folder) + os.sep)


def cmd_pdf(args):
    if not args:
        fail("Usage: kit pdf <html file> [pdf file]")
    src = os.path.join(ROOT, args[0])
    if not os.path.exists(src):
        fail("File not found: " + args[0])
    if not (inside(src, os.path.join(ROOT, "outputs")) or inside(src, os.path.join(ROOT, "context", "templates"))):
        fail("Only files in outputs/ or context/templates/ can be printed.")
    if len(args) > 1:
        pdf = os.path.join(ROOT, args[1])
    else:
        pdf = os.path.join(ROOT, "outputs", os.path.splitext(os.path.basename(src))[0] + ".pdf")
    pdf = os.path.join(os.path.realpath(os.path.dirname(pdf)), os.path.basename(pdf))
    if not inside(pdf, os.path.join(ROOT, "outputs")):
        fail("The PDF must go in outputs/.")
    browser = find_browser()
    if not browser:
        fail("No Chrome or Edge found. Open the HTML file and use Print, Save as PDF.", 2)
    import pathlib
    prof = tempfile.mkdtemp(prefix="kit-pdf-")
    url = pathlib.Path(os.path.realpath(src)).as_uri()
    # Write to a temp file first, so an old PDF is never mistaken for a new one.
    fd, tmp_pdf = tempfile.mkstemp(dir=os.path.dirname(pdf), prefix=".tmp-", suffix=".pdf")
    os.close(fd)
    os.remove(tmp_pdf)
    # Every web request goes to a dead proxy and WebRTC may not go around it: the page cannot send data anywhere.
    # (Turning scripts off is not possible: headless Chrome then makes no PDF.)
    base = [browser, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
            "--proxy-server=127.0.0.1:9", "--proxy-bypass-list=<-loopback>",
            "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
            "--user-data-dir=" + prof, "--print-to-pdf=" + tmp_pdf]
    err = ""
    for extra in ([], ["--no-sandbox"]):
        try:
            r = subprocess.run(base[:1] + extra + base[1:] + [url], timeout=45,
                               stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            err = r.stderr.decode("utf-8", "replace").strip().splitlines()[-1:] or [""]
            err = err[0][:200]
        except subprocess.TimeoutExpired:
            err = "the browser took too long"
        if os.path.exists(tmp_pdf) and os.path.getsize(tmp_pdf) > 0:
            if extra:
                sys.stderr.write("Note: Chrome's own sandbox could not start here (your AI tool already sandboxes it), so the PDF was made without it.\n")
            break
    shutil.rmtree(prof, ignore_errors=True)
    if not (os.path.exists(tmp_pdf) and os.path.getsize(tmp_pdf) > 0):
        try:
            os.remove(tmp_pdf)
        except OSError:
            pass
        fail("No PDF was made." + (" Browser said: " + err if err else "") +
             " Try again in a normal terminal window, or open the HTML file and use Print, Save as PDF.")
    os.replace(tmp_pdf, pdf)
    print(pdf)
    return 0


def cmd_doctor():
    bad = False
    print("Kit health check")

    def line(tag, text):
        print("  [%s]%s%s" % (tag, " " * (3 if tag == "ok" else 1 if tag == "warn" else 1), text))

    line("ok", "Runtime: Python " + sys.version.split()[0])
    try:
        p, f, _, loaded, _ = selftest()
        if f:
            bad = True
            line("FAIL", "Security rules: %d passed, %d failed" % (p, f))
        else:
            line("ok", "Security rules: %d passed, 0 failed. Extensions loaded: %s" % (p, ", ".join(loaded) or "none"))
    except Exception as ex:
        bad = True
        line("FAIL", "Security rules: %s" % ex)
    try:
        ok, msg = log_verify()
        if not ok:
            bad = True
        line("ok" if ok else "FAIL", "Work log: " + msg)
    except Exception as ex:
        bad = True
        line("FAIL", "Work log: %s" % ex)
    try:
        ok, lines = integrity()
        if ok:
            line("ok", "Integrity seal: " + lines[0])
        elif not os.path.exists(SEAL):
            line("warn", "Integrity seal: " + lines[0])
        else:
            bad = True
            line("FAIL", "Integrity seal: " + ", ".join(lines))
    except Exception as ex:
        bad = True
        line("FAIL", "Integrity seal: %s" % ex)
    line("ok", "Security level: " + read_level() + " (see: kit level)")
    b = find_browser()
    line("ok" if b else "warn", "Browser for PDF: " + (b if b else "none found, PDF will not work"))
    found = [t for t in ("claude", "codex", "gemini") if shutil.which(t)]
    line("ok" if found else "warn", "AI tools on the PATH: " + (", ".join(found) if found else "none found"))
    if bad:
        print("Fix the problems above.")
        return 1
    print("All good.")
    return 0


def utf8_streams():
    """Write UTF-8 even where Windows would use an old code page (output to a pipe), so text like "→" never crashes."""
    for st in (sys.stdout, sys.stderr):
        try:
            st.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def main(argv):
    utf8_streams()
    if not argv or argv[0] in ("help", "-h", "--help"):
        print(HELP)
        return 0
    cmd, rest = argv[0], argv[1:]
    try:
        if cmd == "log":
            return cmd_log(rest)
        if cmd == "report":
            return cmd_report(rest)
        if cmd == "check":
            return cmd_check(rest)
        if cmd == "hook":
            return cmd_hook()
        if cmd == "level":
            return cmd_level(rest)
        if cmd == "calc":
            return cmd_calc(rest)
        if cmd == "pdf":
            return cmd_pdf(rest)
        if cmd == "doctor":
            return cmd_doctor()
        if cmd == "google":
            import importlib.util
            gp = os.path.join(ROOT, "core", "google.py")
            spec = importlib.util.spec_from_file_location("kit_google", gp)
            gm = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(gm)
            return gm.main(rest, sys.modules[__name__])
    except KitError as ex:
        fail(str(ex))
    except (OSError, ValueError, KeyError) as ex:
        fail("Error: %s" % ex)
    fail("Unknown command: %s\n%s" % (cmd, HELP))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
