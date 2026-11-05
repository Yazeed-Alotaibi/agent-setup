#!/usr/bin/env python3
"""
bench.py - fair, repeatable speed test for computer-use agents.

Run the SAME task with each agent (Claude + this skill, Claude default
computer use, ChatGPT Work, ...), time it, and let this script compare.

    python bench.py setup                     create the sandbox test folder
    python bench.py tasks                     show the test tasks to give each agent
    python bench.py start F1 --agent claude-fast   resets the sandbox, starts the clock
    python bench.py stop  --steps 6           stops the clock, auto-checks the result
    python bench.py log F1 --agent chatgpt-work --seconds 95 --success y
    python bench.py report                    table + speed-up vs the baseline agent
    python bench.py reset                     put the sandbox back to its start state

Fair-test rules: run each agent 3 times per task, same PC, same window state,
start the clock when you paste the task, stop it when the agent says done.
ChatGPT Work runs in OpenAI's cloud browser, so compare it on W tasks only.

Results are saved in bench_results.csv next to this script.
"""
import argparse
import csv
import json
import os
import random
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "bench_results.csv"
STATE = HERE / ".bench_running.json"
SANDBOX = Path(os.environ.get("FASTCU_SANDBOX", Path.home() / "fastcu-sandbox"))
MARKER = ".fastcu_sandbox"  # reset only ever deletes a folder that carries this
FIELDS = ["when", "task", "agent", "seconds", "steps", "success", "notes"]

TASKS = {
    # Files and folders - checked automatically
    "F1": "In the folder {sb}\\inbox, move every file into a subfolder named after "
          "its extension (pdf, xlsx, docx, xer, txt).",
    "F2": "In {sb}\\inbox, find the 5 largest files and write their names, one per "
          "line, into {sb}\\largest.txt.",
    "F3": "Rename every .xer file in {sb}\\inbox so it starts with today's date as "
          "YYYY-MM-DD_ (example: 2026-11-03_Baseline.xer).",
    # Desktop apps - checked automatically
    "A1": "Open Notepad, type the 3 lines from {sb}\\note_source.txt, and save it as "
          "{sb}\\status_note.txt.",
    # Web - you mark success yourself
    "W1": "Open en.wikipedia.org/wiki/Critical_path_method and write the article's "
          "first sentence into {sb}\\cpm.txt.",
    "W2": "Open httpbin.org/forms/post, fill customer name 'Test User', size Medium, "
          "topping Bacon. Do NOT submit. Report when the form is filled.",
    # Work apps - you mark success yourself
    "P1": "In Primavera P6, open any sample project and report its data date and "
          "number of activities.",
}
EXTS = ["pdf", "xlsx", "docx", "xer", "txt"]


def task_text(tid):
    return TASKS[tid].format(sb=str(SANDBOX))


# ------------------------------------------------------------ sandbox
def cmd_setup(a):
    inbox = SANDBOX / "inbox"
    if SANDBOX.exists() and any(SANDBOX.iterdir()) and not getattr(a, "force", False):
        sys.exit(f"{SANDBOX} already has files. Use: python bench.py reset")
    inbox.mkdir(parents=True, exist_ok=True)
    (SANDBOX / MARKER).write_text("created by bench.py; safe to delete\n")
    rnd = random.Random(42)  # same files every time = fair comparison
    names = ["Baseline", "Update_W12", "Progress_Report", "Risk_Register",
             "Cost_Plan", "Minutes", "RFI_Log", "Look_Ahead", "Cashflow",
             "Change_Order", "Scope", "Submittal"]
    for i in range(36):
        ext = EXTS[i % len(EXTS)]
        size = rnd.randint(2, 400) * 1024
        p = inbox / f"{names[i % len(names)]}_{i:02d}.{ext}"
        p.write_bytes(bytes(rnd.getrandbits(8) for _ in range(size)))
    (SANDBOX / "note_source.txt").write_text(
        "Status: on track\nNext milestone: IFC drawings\nRisk: long-lead valves\n",
        encoding="utf-8")
    print(f"Sandbox ready: {SANDBOX}  ({len(list(inbox.iterdir()))} files in inbox)")


def reset_sandbox():
    import shutil
    if SANDBOX.exists():
        if not (SANDBOX / MARKER).exists():
            sys.exit(f"Refusing to delete {SANDBOX}: it was not created by bench.py")
        shutil.rmtree(SANDBOX)
    a = argparse.Namespace(force=True)
    cmd_setup(a)


def cmd_reset(a):
    reset_sandbox()


# ------------------------------------------------------------ checks
def check_kind(tid):
    return tid in ("F1", "F2", "F3", "A1", "W1")


def check(tid):
    """Return True/False for tasks we can verify, None for manual ones."""
    inbox = SANDBOX / "inbox"
    if tid == "F1":
        loose = [p for p in inbox.iterdir() if p.is_file()]
        ok = all((inbox / e).is_dir() and all(f.suffix == "." + e for f in (inbox / e).iterdir())
                 for e in EXTS)
        return ok and not loose
    if tid == "F2":
        out = SANDBOX / "largest.txt"
        if not out.exists():
            return False
        files = [p for p in inbox.rglob("*") if p.is_file()]
        want = {p.name for p in sorted(files, key=lambda p: p.stat().st_size, reverse=True)[:5]}
        got = {line.strip() for line in out.read_text(encoding="utf-8").splitlines() if line.strip()}
        return got == want
    if tid == "F3":
        prefix = datetime.now().strftime("%Y-%m-%d_")
        xers = [p for p in inbox.rglob("*.xer")]
        return bool(xers) and all(p.name.startswith(prefix) for p in xers)
    if tid == "A1":
        out = SANDBOX / "status_note.txt"
        src = (SANDBOX / "note_source.txt").read_text(encoding="utf-8").split()
        return out.exists() and out.read_text(encoding="utf-8", errors="ignore").split() == src
    if tid == "W1":
        out = SANDBOX / "cpm.txt"
        return out.exists() and "critical path" in out.read_text(encoding="utf-8").lower()
    return None


# ------------------------------------------------------------ logging
def append(row):
    new = not RESULTS.exists()
    with open(RESULTS, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)
    print(f"Logged: {row['task']} | {row['agent']} | {row['seconds']} s | "
          f"steps {row['steps'] or '-'} | success {row['success']}")


def cmd_tasks(a):
    for tid in TASKS:
        auto = "auto-checked" if check_kind(tid) else "you mark success"
        print(f"{tid}  ({auto})\n    {task_text(tid)}\n")


def cmd_start(a):
    if a.task not in TASKS:
        sys.exit(f"Unknown task {a.task}. Run: python bench.py tasks")
    if not a.keep:
        reset_sandbox()  # every run starts from identical files
    STATE.write_text(json.dumps({"task": a.task, "agent": a.agent, "t0": time.time()}))
    print(f"Clock started for {a.task} / {a.agent}. Give the agent this task:\n")
    print(task_text(a.task))


def cmd_stop(a):
    if not STATE.exists():
        sys.exit("No clock running. Use: python bench.py start TASK --agent NAME")
    st = json.loads(STATE.read_text())
    secs = round(time.time() - st["t0"], 1)  # clock stops now, even if we ask below
    result = check(st["task"])
    if result is None:
        if not a.success and not sys.stdin.isatty():
            sys.exit(f"Clock stopped at {secs}s but kept. This task is checked by hand: "
                     f"run  python bench.py log {st['task']} --agent {st['agent']} "
                     f"--seconds {secs} --success y   (or n)")
        result = (a.success or input("Did it succeed? (y/n): ")).lower().startswith("y")
    append({"when": datetime.now().isoformat(timespec="seconds"), "task": st["task"],
            "agent": st["agent"], "seconds": secs, "steps": a.steps or "",
            "success": "y" if result else "n", "notes": a.notes or ""})
    STATE.unlink()


def cmd_log(a):
    if a.task not in TASKS:
        sys.exit(f"Unknown task {a.task}")
    append({"when": datetime.now().isoformat(timespec="seconds"), "task": a.task,
            "agent": a.agent, "seconds": a.seconds, "steps": a.steps or "",
            "success": "y" if a.success.lower().startswith("y") else "n",
            "notes": a.notes or ""})


# ------------------------------------------------------------ report
def load():
    if not RESULTS.exists():
        sys.exit("No results yet. Run a task with start/stop or log first.")
    with open(RESULTS, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def summarize(rows):
    """{(task, agent): {median_s, runs, success_rate}}"""
    groups = {}
    for r in rows:
        groups.setdefault((r["task"], r["agent"]), []).append(r)
    out = {}
    for key, rs in groups.items():
        ok = [float(r["seconds"]) for r in rs if r["success"] == "y"]
        out[key] = {
            "runs": len(rs),
            "success_rate": round(100 * sum(r["success"] == "y" for r in rs) / len(rs)),
            # time only counts successful runs; a fast failure is not fast
            "median_s": round(statistics.median(ok), 1) if ok else None,
        }
    return out


def cmd_report(a):
    s = summarize(load())
    agents = sorted({k[1] for k in s})
    tasks = sorted({k[0] for k in s})
    base = a.baseline or ("claude-default" if "claude-default" in agents else agents[0])
    head = f"{'task':<6}" + "".join(f"{ag:>22}" for ag in agents)
    print(f"Median seconds on successful runs (success rate, runs). Baseline: {base}\n")
    print(head)
    print("-" * len(head))
    for t in tasks:
        line = f"{t:<6}"
        for ag in agents:
            v = s.get((t, ag))
            if not v:
                cell = "-"
            else:
                sec = "fail" if v["median_s"] is None else f"{v['median_s']}s"
                cell = f"{sec} ({v['success_rate']}%,{v['runs']})"
            line += f"{cell:>22}"
        print(line)
    print("\nSpeed-up vs baseline (baseline seconds / agent seconds, same task):")
    for ag in agents:
        if ag == base:
            continue
        ratios = []
        for t in tasks:
            b, x = s.get((t, base)), s.get((t, ag))
            if b and x and b["median_s"] and x["median_s"]:
                ratios.append(b["median_s"] / x["median_s"])
        if ratios:
            gm = statistics.geometric_mean(ratios)
            print(f"  {ag:<20} {gm:.2f}x faster over {len(ratios)} shared tasks"
                  if gm >= 1 else f"  {ag:<20} {1/gm:.2f}x slower over {len(ratios)} shared tasks")
        else:
            print(f"  {ag:<20} no shared successful tasks yet")
    if a.json:
        Path(a.json).write_text(json.dumps(
            {f"{t}|{ag}": v for (t, ag), v in s.items()}, indent=2))
        print(f"\nSaved {a.json}")


def main():
    p = argparse.ArgumentParser(description="Computer-use agent speed benchmark")
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("setup"); sp.add_argument("--force", action="store_true"); sp.set_defaults(fn=cmd_setup)
    sub.add_parser("reset").set_defaults(fn=cmd_reset)
    sub.add_parser("tasks").set_defaults(fn=cmd_tasks)
    sp = sub.add_parser("start"); sp.add_argument("task"); sp.add_argument("--agent", required=True)
    sp.add_argument("--keep", action="store_true", help="do not reset the sandbox first")
    sp.set_defaults(fn=cmd_start)
    sp = sub.add_parser("stop"); sp.add_argument("--steps", type=int); sp.add_argument("--success")
    sp.add_argument("--notes"); sp.set_defaults(fn=cmd_stop)
    sp = sub.add_parser("log"); sp.add_argument("task"); sp.add_argument("--agent", required=True)
    sp.add_argument("--seconds", type=float, required=True); sp.add_argument("--steps", type=int)
    sp.add_argument("--success", required=True); sp.add_argument("--notes"); sp.set_defaults(fn=cmd_log)
    sp = sub.add_parser("report"); sp.add_argument("--baseline"); sp.add_argument("--json")
    sp.set_defaults(fn=cmd_report)
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
