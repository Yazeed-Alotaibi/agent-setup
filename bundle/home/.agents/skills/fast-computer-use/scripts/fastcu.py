#!/usr/bin/env python3
"""
fastcu.py - fast Windows computer use through UI Automation (no screenshots).

Why it is faster than screenshot-based computer use:
  * It reads a window as a short text list of buttons/fields (a few hundred
    tokens) instead of sending a full screenshot to the model.
  * It clicks by NAME ("Save"), not by guessing pixel coordinates.
  * Every action prints the new window state, so one call = act + look.
  * `do` runs many steps in one call and stops at the first failure.

Setup (once, on Windows):
    pip install pywinauto pillow

Commands (python fastcu.py <command> -h for details):
    windows                              list open windows (and their dialogs)
    tree  -w "Notepad"                   list controls in a window
    click -w "Notepad" -n "File"         click a control by name or automation id
    type  -w "Notepad" -n "Text editor" -t "hello" [--enter]
    keys  -w "Notepad" -k "^s"           keyboard shortcut (^ Ctrl, % Alt, + Shift)
    do    -w "Notepad" -s steps.json     run a batch of steps, stop at first failure
    perf  -w "Notepad" -r 5              measure reading-as-text vs screenshot cost

-w is a case-insensitive regex matched against window titles, or "hwnd:<id>" from
the `windows` list. Titles change (Notepad renames unsaved tabs as you type), so
`do` locks onto the window's id once the batch starts. Dialogs such as "Save as"
are found too, even though Windows nests them inside the app window.
"""
import argparse
import json
import re
import statistics
import sys
import time

# Arabic or other non-Latin window text must not crash the Windows console.
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Control types worth showing to the model. Everything else is layout noise.
INTERACTIVE = {
    "Button", "SplitButton", "Edit", "Document", "ComboBox", "CheckBox",
    "RadioButton", "MenuItem", "MenuBar", "TabItem", "ListItem", "TreeItem",
    "Hyperlink", "DataItem", "HeaderItem", "Spinner", "Slider", "Text",
}
# Characters pywinauto's type_keys treats as commands; wrap them to type literally.
SPECIAL = set("{}+^%~()")


class StepFailed(Exception):
    pass


class NotFound(StepFailed):
    pass


# ---------------------------------------------------------------- helpers
def _desktop():
    if sys.platform != "win32":
        sys.exit("fastcu.py drives Windows apps, so it must run on Windows.")
    try:
        from pywinauto import Desktop
    except ImportError:
        sys.exit("pywinauto is missing. Run:  pip install pywinauto pillow")
    return Desktop(backend="uia")


def _wrap(info):
    from pywinauto.controls.uiawrapper import UIAWrapper
    return UIAWrapper(info)  # pywinauto picks the right subclass (Edit, Button, ...)


def _safe(fn, default=""):
    try:
        return fn() or default
    except Exception:
        return default


def all_windows():
    """Top-level windows plus dialogs nested one level inside them."""
    out = []
    for w in _desktop().windows():
        out.append(w)
        for ch in _safe(w.element_info.children, []):
            if _safe(lambda: ch.control_type) == "Window":
                out.append(_wrap(ch))
    return out


def handle_of(w):
    return _safe(lambda: w.handle, 0) or _safe(lambda: w.element_info.handle, 0)


def _by_handle(want):
    """Direct lookup by window id: no scan of every open window (that scan took
    seconds per step with ten Notepad windows open)."""
    if sys.platform == "win32":
        import ctypes
        if not ctypes.windll.user32.IsWindow(want):
            return None
        from pywinauto.uia_element_info import UIAElementInfo
        return _wrap(UIAElementInfo(want))  # positional: handle_or_elem
    for w in all_windows():  # fallback (tests, non-Windows)
        if handle_of(w) == want:
            return w
    return None


def find_window(pattern, near=None):
    """`near`: a window already in use; its own dialogs are checked first (fast)."""
    if near is not None and not pattern.lower().startswith("hwnd:"):
        rx = re.compile(pattern, re.I)
        for ch in _safe(near.element_info.children, []):
            if _safe(lambda: ch.control_type) == "Window" and rx.search(_safe(lambda: ch.name)):
                return _wrap(ch)
    if pattern.lower().startswith("hwnd:"):
        w = _by_handle(int(pattern.split(":", 1)[1]))
        if w is None:
            raise NotFound(f"window {pattern} is gone (closed)")
        return w
    rx = re.compile(pattern, re.I)
    # Top-level windows first (cheap); only search inside apps for dialogs if needed.
    top = [w for w in _desktop().windows() if rx.search(_safe(w.window_text))]
    if top:
        return top[0]
    wins = [w for w in all_windows() if rx.search(_safe(w.window_text))]
    if not wins:
        raise NotFound(f"no window matches '{pattern}' (run: python fastcu.py windows)")
    return wins[-1]


def walk(info, max_depth, depth=0):
    """Yield (depth, element_info) for every descendant, depth-first."""
    if depth > max_depth:
        return
    for ch in _safe(info.children, []):
        yield depth, ch
        yield from walk(ch, max_depth, depth + 1)


def walk_bfs(info, max_depth):
    """Breadth-first walk: finds fields near the top (like a dialog's File name box)
    before crawling deep lists (like the dialog's hundreds of file rows)."""
    from collections import deque
    q = deque([(0, info)])
    while q:
        depth, node = q.popleft()
        if depth > max_depth:
            continue
        for ch in _safe(node.children, []):
            yield depth, ch
            q.append((depth + 1, ch))


def collect(win, max_depth, limit):
    rows = []
    for depth, ch in walk(win.element_info, max_depth):
        ctype = _safe(lambda: ch.control_type)
        name = _safe(lambda: ch.name).strip().replace("\n", " ")
        aid = _safe(lambda: ch.automation_id)
        if ctype in INTERACTIVE and (name or aid):
            rows.append((depth, ctype, name[:60], aid[:40]))
            if len(rows) >= limit:
                break
    return rows


def render_tree(win, max_depth=8, limit=80):
    rows = collect(win, max_depth, limit)
    lines = [f'WINDOW "{_safe(win.window_text)}"  ({len(rows)} controls)']
    for i, (depth, ctype, name, aid) in enumerate(rows):
        a = f"  #{aid}" if aid else ""
        lines.append(f"{'  ' * min(depth, 4)}[{i}] {ctype} \"{name}\"{a}")
    if len(rows) >= limit:
        lines.append(f"... stopped at {limit}; use --limit for more")
    if len(rows) < 3:
        lines.append("HINT few controls exposed: this app may need screenshot computer use")
    return "\n".join(lines)


def locate(win, name, ctype=None, regex=False, max_depth=12):
    """Find a control by visible name, falling back to automation id."""
    rx = re.compile(name if regex else f"^{re.escape(name)}$", re.I)
    by_id = None
    for _, ch in walk_bfs(win.element_info, max_depth):
        if ctype and _safe(lambda: ch.control_type) != ctype:
            continue
        if rx.search(_safe(lambda: ch.name).strip()):
            return _wrap(ch)
        if by_id is None and _safe(lambda: ch.automation_id) == name:
            by_id = ch
    if by_id is not None:
        return _wrap(by_id)
    raise NotFound(f"control '{name}'" + (f" ({ctype})" if ctype else "") + " not found")


def literal(text):
    return "".join("{%s}" % c if c in SPECIAL else c for c in text)


def do_click(win, name, ctype=None, regex=False):
    ctl = locate(win, name, ctype, regex)
    try:
        ctl.invoke()          # UIA pattern: no mouse movement, works in background
    except Exception:
        ctl.click_input()     # real mouse click as fallback


def _norm(v):
    return v.replace("\r\n", "\n").replace("\r", "\n").rstrip("\n")


def _value(ctl):
    """Read a field's text: its value, or for editors (Notepad, Word) its document text."""
    v = _safe(lambda: ctl.get_value(), None)
    if v is None:
        v = _safe(lambda: ctl.iface_text.DocumentRange.GetText(-1), None)
    return None if v is None else _norm(v)


def _settle_value(ctl, text, secs=2.0):
    """Read a field back, giving it up to `secs` to catch up after typing."""
    want = _norm(text)
    got = _value(ctl)
    deadline = time.perf_counter() + secs
    while got is not None and got != want and time.perf_counter() < deadline:
        time.sleep(0.1)
        got = _value(ctl)
    return got


def do_type(win, name, text, enter=False, ctype=None, regex=False, real=False):
    """Put text in a field, then read it back to prove it is there.

    Fast path: set the value directly (instant, no keystrokes).
    Commit path (real=True or enter=True): set the value, then press End,
    space, Backspace so the app registers the edit as typed. Tested on Windows 11:
    the Save as dialog DISPLAYS a value set the fast way but saves its own
    suggested name unless a real keystroke follows, and typing a long path key
    by key races the autocomplete list.
    Last resort: select all and type every character.
    Enter is pressed only after the read-back matches."""
    ctl = locate(win, name, ctype, regex)
    if not (real or enter):
        try:
            ctl.set_edit_text(text)
            if _value(ctl) in (None, _norm(text)):
                return
        except Exception:
            pass
    ctl.set_focus()
    committed = False
    try:
        # Set all but the last character silently, then type the last one for real:
        # the app registers a genuine edit, and nothing can be deleted by mistake.
        ctl.set_edit_text(text[:-1])
        ctl.type_keys("{END}" + literal(text[-1:]), pause=0)
        committed = _settle_value(ctl, text, 1.0) == _norm(text)
        if committed:
            time.sleep(0.25)  # still correct a moment later? (late keystrokes, autocomplete)
            committed = _value(ctl) == _norm(text)
    except Exception:
        committed = False
    if not committed:
        # Full-speed keystrokes can be dropped (seen in Windows 11 Notepad), so
        # type, read back, and retry once more slowly before giving up.
        for pause in (0.005, 0.04):
            ctl.type_keys("^a{DEL}", pause=0)
            ctl.type_keys(literal(text), with_spaces=True, with_newlines=True, pause=pause)
            got = _settle_value(ctl, text)
            if got is None or got == _norm(text):
                break
        else:
            raise StepFailed(f"field '{name}' shows {got[:60]!r}, expected {text[:60]!r}")
    if enter:
        ctl.type_keys("{ENTER}", pause=0)


def do_keys(win, keys):
    from pywinauto.keyboard import send_keys
    win.set_focus()
    send_keys(keys, pause=0)


def show_state(pattern, settle, limit, t0):
    """Print the window after an action (act + look in one call)."""
    time.sleep(settle)
    try:
        print(render_tree(find_window(pattern), limit=limit))
    except NotFound:
        print(f"WINDOW '{pattern}' is gone (closed or replaced). Run: python fastcu.py windows")
    print(f"# {int((time.perf_counter() - t0) * 1000)} ms", file=sys.stderr)


def act(a, fn):
    t0 = time.perf_counter()
    try:
        fn(find_window(a.window))
    except StepFailed as e:
        print(f"ERROR {e}")
        show_state(a.window, 0, a.limit, t0)
        sys.exit(2)
    show_state(a.window, a.settle, a.limit, t0)


# ---------------------------------------------------------------- commands
def cmd_windows(a):
    for w in all_windows():
        title = _safe(w.window_text)
        if title:
            nested = _safe(lambda: w.element_info.parent.control_type) == "Window"
            print(f"hwnd:{handle_of(w):<10} {'  └ ' if nested else ''}{title}")


def cmd_tree(a):
    t0 = time.perf_counter()
    try:
        print(render_tree(find_window(a.window), a.depth, a.limit))
    except NotFound as e:
        sys.exit(f"ERROR {e}")
    print(f"# {int((time.perf_counter() - t0) * 1000)} ms", file=sys.stderr)


def cmd_click(a):
    act(a, lambda w: do_click(w, a.name, a.ctype, a.regex))


def cmd_type(a):
    act(a, lambda w: do_type(w, a.name, a.text, a.enter, a.ctype, a.regex, a.real))


def cmd_keys(a):
    act(a, lambda w: do_keys(w, a.keys))


def run_steps(default_window, steps):
    """Run steps in order. Returns (number done, error message or None, locked target).

    The default window is resolved once and then followed by its id, so the batch
    keeps working when the app renames its window part-way through."""
    try:
        target = f"hwnd:{handle_of(find_window(default_window))}"
    except NotFound as e:
        return 0, f"step 0: {e}", default_window
    for i, s in enumerate(steps):
        try:
            if "wait" in s:
                time.sleep(float(s["wait"]))
                continue
            win = find_window(s.get("window", target), near=_safe(lambda: find_window(target), None))
            if "click" in s:
                do_click(win, s["click"], s.get("ctype"), s.get("regex", False))
            elif "into" in s and "type" in s:
                do_type(win, s["into"], s["type"], s.get("enter", False), s.get("ctype"),
                        s.get("regex", False), s.get("real", False))
            elif "keys" in s:
                do_keys(win, s["keys"])
            elif "expect" in s:
                locate(win, s["expect"], s.get("ctype"), s.get("regex", False))
            else:
                return i, f"step {i}: unknown step {json.dumps(s)}", target
            time.sleep(float(s.get("settle", 0.15)))
        except StepFailed as e:
            return i, f"step {i} {json.dumps(s)}: {e}", target
    return len(steps), None, target


def cmd_do(a):
    t0 = time.perf_counter()
    with open(a.steps, encoding="utf-8") as f:
        steps = json.load(f)
    done, err, target = run_steps(a.window, steps)
    print(f"DONE {done}/{len(steps)} steps" + (f"  STOPPED at {err}" if err else ""))
    show_state(target, a.settle, a.limit, t0)
    if err:
        sys.exit(2)


def image_tokens(w, h, max_edge=2576, max_tokens=4784):
    """Claude vision cost: ceil(w/28) * ceil(h/28) visual tokens, after scaling
    down to fit the model's long-edge and token limits (high-resolution tier,
    Claude 4.7 and later; platform.claude.com/docs/en/build-with-claude/vision)."""
    from math import ceil, sqrt
    s = min(1.0, max_edge / max(w, h))
    while True:
        t = ceil(w * s / 28) * ceil(h * s / 28)
        if t <= max_tokens:
            return t
        s *= sqrt(max_tokens / t) * 0.999


def cmd_perf(a):
    """Compare the local cost of one 'look' as text vs as a screenshot.

    This measures capture time and payload size only. In a real agent the
    screenshot also pays upload time and image tokens on every step."""
    try:
        win = find_window(a.window)
    except NotFound as e:
        sys.exit(f"ERROR {e}")
    tree_ms, shot_ms, text, img = [], [], "", None
    for _ in range(a.runs):
        t = time.perf_counter()
        text = render_tree(win)
        tree_ms.append((time.perf_counter() - t) * 1000)
        t = time.perf_counter()
        try:
            img = win.capture_as_image()
        except Exception as e:
            sys.exit(f"Screenshot failed ({e}). Run: pip install pillow")
        shot_ms.append((time.perf_counter() - t) * 1000)
    w, h = img.size
    img_tokens = image_tokens(w, h)
    txt_tokens = max(1, len(text) // 4)  # rough: ~4 characters per text token
    result = {
        "window": _safe(win.window_text),
        "runs": a.runs,
        "controls_found": text.splitlines()[0].split("(")[-1].rstrip(")"),
        "text_read_ms_median": round(statistics.median(tree_ms), 1),
        "screenshot_capture_ms_median": round(statistics.median(shot_ms), 1),
        "text_tokens_est": txt_tokens,
        "screenshot_tokens_est": img_tokens,
        "screenshot_px": f"{w}x{h}",
        "tokens_saved_ratio": round(img_tokens / txt_tokens, 1),
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if a.out:
        with open(a.out, "a", encoding="utf-8") as f:
            f.write(json.dumps(result, ensure_ascii=False) + "\n")


# ---------------------------------------------------------------- CLI
def main():
    p = argparse.ArgumentParser(description="Fast Windows computer use via UI Automation")
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp):
        sp.add_argument("-w", "--window", required=True, help='title regex or "hwnd:<id>"')
        sp.add_argument("--limit", type=int, default=80, help="max controls to print")
        sp.add_argument("--settle", type=float, default=0.3, help="seconds before reading state")
        return sp

    sub.add_parser("windows").set_defaults(fn=cmd_windows)

    sp = common(sub.add_parser("tree"))
    sp.add_argument("--depth", type=int, default=8)
    sp.set_defaults(fn=cmd_tree)

    for name, fn in (("click", cmd_click), ("type", cmd_type)):
        sp = common(sub.add_parser(name))
        sp.add_argument("-n", "--name", required=True, help="control name or automation id")
        sp.add_argument("--ctype", help="control type, e.g. Button, Edit, MenuItem")
        sp.add_argument("--regex", action="store_true", help="treat --name as a regex")
        if name == "type":
            sp.add_argument("-t", "--text", required=True)
            sp.add_argument("--enter", action="store_true", help="press Enter after (types for real)")
            sp.add_argument("--real", action="store_true", help="type real keystrokes")
        sp.set_defaults(fn=fn)

    sp = common(sub.add_parser("keys"))
    sp.add_argument("-k", "--keys", required=True)
    sp.set_defaults(fn=cmd_keys)

    sp = common(sub.add_parser("do"))
    sp.add_argument("-s", "--steps", required=True, help="JSON file with a list of steps")
    sp.set_defaults(fn=cmd_do)

    sp = sub.add_parser("perf")
    sp.add_argument("-w", "--window", required=True)
    sp.add_argument("-r", "--runs", type=int, default=5)
    sp.add_argument("-o", "--out", help="append the result as a JSON line to this file")
    sp.set_defaults(fn=cmd_perf)

    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
