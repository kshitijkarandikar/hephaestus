#!/usr/bin/env python3
"""Maintainer test runner. Run from anywhere: python3 maintainer/run-tests.py
Runs: security rule tests, CLI conformance, work log scenario, report rules, Google offline tests.
Uses temp folders for the work log, so the real worklog/ is never touched."""
import json, os, re, shutil, subprocess, sys, tempfile

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fails = 0


def run(cmd, env_extra=None, temp_log=True):
    env = dict(os.environ)
    if temp_log:
        env["KIT_WORKLOG_DIR"] = tempfile.mkdtemp()
    env.update(env_extra or {})
    return subprocess.run(cmd, shell=True, cwd=KIT, capture_output=True, text=True, env=env)


def lst(t, k):
    v = t.get(k, [])
    return [v] if isinstance(v, str) else v


def sub(a, b):
    return all(k in b and (sub(v, b[k]) if isinstance(v, dict) else v == b[k]) for k, v in a.items())


def check(t, r):
    e = []
    if r.returncode != t["exit"]:
        e.append("exit %d != %d" % (r.returncode, t["exit"]))
    for x in lst(t, "stdout_contains"):
        if x not in r.stdout:
            e.append("stdout missing %r" % x)
    for x in lst(t, "stderr_contains"):
        if x not in r.stderr:
            e.append("stderr missing %r" % x)
    for x in lst(t, "stdout_not_contains"):
        if x in r.stdout:
            e.append("stdout has forbidden %r" % x)
    if "stdout" in t and r.stdout.rstrip("\n") != t["stdout"].rstrip("\n"):
        e.append("stdout differs")
    if "stderr" in t and r.stderr.rstrip("\n") != t["stderr"].rstrip("\n"):
        e.append("stderr differs")
    if "stdout_matches" in t and not re.search(t["stdout_matches"], r.stdout, re.M):
        e.append("no match")
    if "stdout_json" in t:
        try:
            if not sub(t["stdout_json"], json.loads(r.stdout)):
                e.append("json differs")
        except ValueError:
            e.append("bad json")
    return e


def report(name, errs, r):
    global fails
    if errs:
        fails += 1
        print("FAIL", name, errs, "\n  stdout:", r.stdout[:300], "\n  stderr:", r.stderr[:300])


def suite_rules():
    r = run("./kit check selftest")
    print("rules:", r.stdout.strip().splitlines()[-1])
    report("selftest", [] if r.returncode == 0 else ["exit %d" % r.returncode], r)


def suite_cli():
    spec = json.load(open(os.path.join(KIT, "spec/conformance.json")))
    for t in spec["tests"]:
        tmp = tempfile.mkdtemp()
        r = run(t["cmd"].replace("<temp folder>", tmp), temp_log=False)
        report(t["name"], check(t, r), r)
        shutil.rmtree(tmp, ignore_errors=True)
    print("cli: %d tests" % len(spec["tests"]))


def suite_worklog():
    tmp = tempfile.mkdtemp()
    env = {"KIT_WORKLOG_DIR": tmp}
    steps = [
        ("KIT_NOW='2026-01-05 09:30' ./kit log add client=\"Test & Co\" task=\"Café design\" minutes=90 files=\"a.pdf, b.pdf\"", "logged 2026-01-05-001 (work): Café design"),
        ("KIT_NOW='2026-01-05 10:00' ./kit log add kind=note notes=\"hello\"", "logged 2026-01-05-002 (note): hello"),
        ("KIT_NOW='2026-01-06 08:15' ./kit log add task=\"Next day\" billable=no", "logged 2026-01-06-001 (work): Next day"),
        ("./kit log verify", "OK: 3 entries, chain intact"),
    ]
    empty = subprocess.CompletedProcess("", 0, "", "")
    for cmd, want in steps:
        r = run(cmd, env)
        report("worklog " + cmd[:40], [] if want in r.stdout else ["want %r got %r" % (want, r.stdout)], r)
    first = json.load(open(os.path.join(tmp, "2026-01-05.json")))
    entries = first["entries"] if isinstance(first, dict) else first
    good = "6b27e45ef5f580147e6680165b48aaf19c18212535edd31d650976ccafb3f5bc"
    report("worklog first hash", [] if entries[0].get("hash") == good else ["hash " + str(entries[0].get("hash"))], empty)
    print("worklog: scenario done")
    shutil.rmtree(tmp, ignore_errors=True)


def suite_report():
    """Corrections replace the entry they correct; sample entries are skipped unless samples=yes."""
    tmp = tempfile.mkdtemp()
    env = {"KIT_WORKLOG_DIR": tmp}
    for cmd in [
        "KIT_NOW='2026-11-24 10:00' ./kit log add client=\"Bloem & Co\" task=\"Summary\" minutes=2",
        "KIT_NOW='2026-11-24 10:05' ./kit log add client=\"Bloem & Co\" task=\"Summary\" minutes=8 corrects=2026-11-24-001",
        "KIT_NOW='2026-11-24 11:00' ./kit log add client=Acme task=\"Invoice\" minutes=30",
        "KIT_NOW='2026-11-25 09:00' ./kit log add client=Acme task=\"Invoice\" minutes=45 corrects=2026-11-24-003",
        "KIT_NOW='2026-11-25 09:10' ./kit log add client=Acme task=\"Invoice\" minutes=40 corrects=2026-11-25-001",
        "KIT_NOW='2026-11-25 10:00' ./kit log add client=Sample task=\"Old\" minutes=60 sample=true",
    ]:
        run(cmd, env)
    cases = [
        ("report corrections", "./kit report from=2026-11-24 to=2026-11-25 format=json",
         {"groups": {"Bloem & Co": {"hours": 0.13}, "Acme": {"hours": 0.67}}, "total_hours": 0.8, "sample_entries_skipped": 1}),
        ("report correction counts on the original day", "./kit report from=2026-11-24 to=2026-11-24 format=json",
         {"groups": {"Bloem & Co": {"hours": 0.13}, "Acme": {"hours": 0.67}}, "total_hours": 0.8}),
        ("report correction leaves the later day alone", "./kit report from=2026-11-25 to=2026-11-25 samples=yes format=json",
         {"groups": {"Sample": {"hours": 1.0}}, "total_hours": 1.0, "sample_entries_skipped": 0}),
        ("report sample note respects filters", "./kit report from=2026-11-24 to=2026-11-25 client=Nobody format=json",
         {"total_hours": 0.0, "sample_entries_skipped": 0}),
    ]
    for name, cmd, want in cases:
        r = run(cmd, env)
        report(name, check({"exit": 0, "stdout_json": want}, r), r)
    r = run("./kit report from=2026-11-24 to=2026-11-25", env)
    report("report sample note", check({"exit": 0, "stdout_contains": "1 sample entries are not counted"}, r), r)
    r = run("./kit report to=2026-11", env)
    report("report checks dates", check({"exit": 1, "stderr_contains": "Error: to must be a date"}, r), r)
    r = run("./kit report by=foo", env)
    report("report error prefix", check({"exit": 1, "stderr_contains": "Error: by must be client, skill or day"}, r), r)
    print("report: %d tests" % (len(cases) + 3))
    shutil.rmtree(tmp, ignore_errors=True)


def suite_hook_and_log():
    """Hook edge cases and work log input checks."""
    tmp = tempfile.mkdtemp()
    env = {"KIT_WORKLOG_DIR": tmp}
    cases = [
        ("log refuses odd minutes", "KIT_NOW='2026-12-01 10:00' ./kit log add task=x minutes=1e2",
         {"exit": 1, "stderr_contains": "Error: minutes must be a number"}),
        ("log accepts decimals", "KIT_NOW='2026-12-02 10:00' ./kit log add task=x minutes=7.5", {"exit": 0}),
        ("log refuses a clock that went back", "KIT_NOW='2026-12-01 23:00' ./kit log add task=y minutes=5",
         {"exit": 1, "stderr_contains": "Check the date and time"}),
        ("hook fails closed on bad input", "echo 'not json' | ./kit hook", {"exit": 2}),
        ("hook checks Grep paths", "echo '{\"tool_name\":\"Grep\",\"tool_input\":{\"pattern\":\"x\",\"path\":\"secrets\"}}' | ./kit hook",
         {"exit": 2, "stderr_contains": "secret"}),
        ("hook allows reads out loud", "echo '{\"tool_name\":\"Read\",\"tool_input\":{\"file_path\":\"context/clients.csv\"}}' | ./kit hook",
         {"exit": 0, "stdout_contains": "\"permissionDecision\":\"allow\""}),
        ("hook uses the AI tool folder for cd", "echo '{\"tool_name\":\"Bash\",\"cwd\":\"%s/context\",\"tool_input\":{\"command\":\"cat ../secrets/x\"}}' | ./kit hook" % KIT,
         {"exit": 2}),
        ("level shows", "./kit level", {"exit": 0, "stdout_contains": "Security level:"}),
        ("hook asks before replacing a file in outputs", "echo '{\"tool_name\":\"Write\",\"tool_input\":{\"file_path\":\"outputs/.gitkeep\"}}' | ./kit hook",
         {"exit": 0, "stdout_contains": ["\"permissionDecision\":\"ask\"", "old version is lost"]}),
        ("log help lists the fields", "./kit log help", {"exit": 0, "stdout_contains": ["files=", "billable=no", "Only \"work\" entries count"]}),
        ("log list marks not billable", "KIT_NOW='2026-12-03 09:00' ./kit log add task=own billable=no minutes=5 && KIT_NOW='2026-12-03 09:05' ./kit log list date=2026-12-03",
         {"exit": 0, "stdout_contains": "[not billable]"}),
    ]
    for name, cmd, want in cases:
        r = run(cmd, env, temp_log=False)
        report(name, check(want, r), r)
    print("hook and log: %d tests" % len(cases))
    shutil.rmtree(tmp, ignore_errors=True)


def suite_google():
    spec = json.load(open(os.path.join(KIT, "spec/google-conformance.json")))
    tmp = tempfile.mkdtemp()
    env_s = spec["env"].replace("<temp folder>", tmp)
    os.makedirs(os.path.join(KIT, "outputs"), exist_ok=True)
    open(os.path.join(KIT, "outputs/test-body.md"), "w").write("Hi Daan, two warmer options attached. Best, Sam")
    for t in spec["tests"]:
        r = run(t["cmd"].replace("<env>", env_s).replace("<temp folder>", tmp))
        report(t["name"], check(t, r), r)
    for f in ("outputs/test-body.md", "inbox/thread-t1.txt", "inbox/drive-Invoice-template-2026.txt"):
        try:
            os.remove(os.path.join(KIT, f))
        except OSError:
            pass
    shutil.rmtree(tmp, ignore_errors=True)
    print("google: %d tests" % len(spec["tests"]))


if __name__ == "__main__":
    for s in (suite_rules, suite_cli, suite_worklog, suite_report, suite_hook_and_log, suite_google):
        s()
    print("TOTAL FAILURES:", fails)
    sys.exit(1 if fails else 0)
