"""Tiny wrapper so Cua Driver tools can be called from PowerShell without JSON quoting trouble.
Usage: python cua.py <tool> key=value [key=value ...]   (values parsed as JSON when possible)
get_window_state output is shown compactly: element index, role, label, token."""
import json, subprocess, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Arabic console code page

tool, args = sys.argv[1], {}
for kv in sys.argv[2:]:
    if kv.startswith("@"):  # @file.json: arguments from a file (avoids shell quoting)
        args.update(json.load(open(kv[1:], encoding="utf-8")))
        continue
    k, v = kv.split("=", 1)
    try:
        args[k] = json.loads(v)
    except Exception:
        args[k] = v
p = subprocess.run(["cua-driver", "call", tool, json.dumps(args)],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
out = p.stdout or p.stderr
try:
    d = json.loads(out)
except Exception:
    print(out[:1500]); sys.exit(0)
if tool == "get_window_state" and isinstance(d, dict) and "elements" in d:
    print(f"snapshot={d.get('snapshot_id')} window={d.get('window_title')!r} elements={d.get('element_count')} chars_returned={len(out)}")
    for e in d["elements"]:
        if e.get("label") or e.get("value"):
            v = str(e.get("value") or "")[:50].replace("\r", "\\r")
            print(f"  [{e['element_index']}] {e.get('role')} {e.get('label')!r} value={v!r} token={e.get('element_token')}")
elif tool == "list_windows":
    def walk(x):
        if isinstance(x, dict):
            if "window_id" in x and "title" in x:
                yield x
            for v in x.values(): yield from walk(v)
        elif isinstance(x, list):
            for v in x: yield from walk(v)
    for w in walk(d):
        if w.get("is_on_screen", True):
            print(f"window_id={w['window_id']} pid={w.get('pid')} title={w.get('title')!r}")
else:
    print(json.dumps(d, ensure_ascii=False)[:1200])
