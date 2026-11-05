#!/usr/bin/env python3
"""
Build a flowchart from a content YAML file plus a tokens YAML file.

    python3 build.py --content chart.yaml [--tokens tokens.yaml] [--out out/]
                     [--name flowchart]

Writes <name>.svg, .pdf, .png and .mmd into the output directory — and refuses
to write any of them if the palette fails WCAG 2.1 AA.

Four stages, in order:
    1. load      read the two YAML files
    2. layout    turn content into positioned boxes and routed arrows
    3. gate      check every colour pair; abort on failure
    4. render    emit SVG, then derive PDF / PNG / Mermaid from it

`--tokens` defaults to assets/tokens.yaml next to this script, so a content
file on its own is enough to get a correctly-styled, accessible diagram.
"""

import argparse
import os
import sys

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_TOKENS = os.path.join(HERE, "..", "assets", "tokens.yaml")


# ═════════════════════════════════════════════════════════════════ 1. LOAD ═══

def load(content_path, tokens_path):
    with open(content_path, encoding="utf-8") as f:
        content = yaml.safe_load(f)
    with open(tokens_path, encoding="utf-8") as f:
        tokens = yaml.safe_load(f)
    missing = [k for k in ("title", "start", "decision", "branches", "end")
               if k not in content]
    if missing:
        sys.exit(f"content file is missing required key(s): {', '.join(missing)}")
    for b in content["branches"]:
        acc = b.get("accent")
        if acc not in tokens["accents"]:
            sys.exit(f"branch '{b.get('id')}' uses accent '{acc}', which is not "
                     f"defined in the tokens file. Available: "
                     f"{', '.join(tokens['accents'])}")
    return content, tokens


# ═══════════════════════════════════════════════════════════════ 2. LAYOUT ═══
# Everything below computes coordinates. No coordinate is ever typed by hand,
# which is the whole point: edit content.yaml and the geometry follows.

NODE_TITLE_H = 57        # space above the first subline
SUBLINE_H = 17
HEADER_H = 44
PILL_H = 54
OPT_H = 92               # the small dashed side-boxes
PKG_GAP = 30


def node_height(node):
    return NODE_TITLE_H + SUBLINE_H * len(node.get("subs", []))


def layout(content, tokens):
    L = tokens["layout"]
    cw, gap = L["col_width"], L["col_gap"]
    branches = content["branches"]
    n = len(branches)

    content_w = n * cw + (n - 1) * gap
    canvas_w = max(L["canvas_min_w"], content_w + 2 * L["margin_x"])
    left = (canvas_w - content_w) / 2
    centre = canvas_w / 2

    D = {"canvas_w": canvas_w, "columns": [], "arrows": [], "labels": []}

    # ── header block ────────────────────────────────────────────────────────
    D["title_y"], D["subtitle_y"], D["rule_y"] = 74, 108, 126

    # ── start pill + decision diamond ───────────────────────────────────────
    D["start"] = {"cx": centre, "cy": 190, "w": 320, "h": PILL_H}
    D["decision"] = {"cx": centre, "cy": 330, "hw": 178, "hh": 70,
                     "lines": content["decision"]}
    D["arrows"].append({"pts": [(centre, 217), (centre, 258)], "accent": None})

    # ── one column per branch ───────────────────────────────────────────────
    cols = []
    for i, br in enumerate(branches):
        x = left + i * (cw + gap)
        cx = x + cw / 2
        col = {"x": x, "cx": cx, "w": cw, "branch": br,
               "accent": br["accent"], "nodes": [], "header_y": 400}

        # branch edge out of the diamond
        vx = D["decision"]["cx"] + (-1 if cx < centre else 1) * D["decision"]["hw"]
        D["arrows"].append({"pts": [(vx, 330), (cx, 330), (cx, col["header_y"] - 4)],
                            "accent": br["accent"]})
        D["labels"].append({"x": (vx + cx) / 2, "y": 318,
                            "text": br["edge_label"], "accent": br["accent"]})

        y = col["header_y"] + HEADER_H + 30
        prev_bottom = None
        for nd in br["nodes"]:
            h = node_height(nd)
            col["nodes"].append({"y": y, "h": h, "node": nd})
            if prev_bottom is not None:
                D["arrows"].append({"pts": [(cx, prev_bottom), (cx, y - 4)],
                                    "accent": None})
            prev_bottom = y + h
            y += h + L["node_gap"]
        y -= L["node_gap"]

        # ── optional block, if this branch has one ──────────────────────────
        opt = br.get("optional")
        if opt:
            dia_cy = y + 18 + 60
            col["opt_decision"] = {"cx": cx, "cy": dia_cy, "hw": 168, "hh": 60,
                                   "lines": opt["decision"]}
            D["arrows"].append({"pts": [(cx, y), (cx, dia_cy - 60 - 4)], "accent": None})

            row_y = dia_cy + 60 + 34
            items = opt["items"]
            k = len(items)
            iw = (cw - 6 * (k - 1)) / k
            col["opt_items"] = [{"x": x + j * (iw + 6), "y": row_y, "w": iw,
                                 "h": OPT_H, "item": it}
                                for j, it in enumerate(items)]
            D["arrows"].append({"pts": [(cx, dia_cy + 60), (cx, row_y - 4)],
                                "accent": br["accent"]})
            D["labels"].append({"x": cx + 22, "y": row_y - 12,
                                "text": opt["yes_label"], "accent": br["accent"],
                                "anchor": "start"})

            merge_y = row_y + OPT_H + 28
            col["merge"] = {"y": merge_y,
                            "xs": [o["x"] + o["w"] / 2 for o in col["opt_items"]]}
            y = merge_y
        col["nat_pkg_y"] = y + PKG_GAP
        cols.append(col)

    # packages line up across every branch
    pkg_y = max(c["nat_pkg_y"] for c in cols)
    pkg_h = max(node_height(c["branch"]["package"]) for c in cols)
    for c in cols:
        c["pkg"] = {"y": pkg_y, "h": pkg_h, "node": c["branch"]["package"]}
        cx = c["cx"]
        if c.get("merge"):
            m = c["merge"]["y"]
            for j, mx in enumerate(c["merge"]["xs"]):
                head = (mx == cx) or (j == 0)
                pts = [(mx, m - 28), (mx, m)] + ([(cx, m), (cx, pkg_y - 4)] if j == 0 else [(cx, m)])
                D["arrows"].append({"pts": pts, "accent": None, "head": j == 0})
            # the "no" bypass, routed around the outside of the column
            od = c["opt_decision"]
            bx = c["x"] - 60
            D["arrows"].append({"pts": [(od["cx"] - od["hw"], od["cy"]), (bx, od["cy"]),
                                        (bx, pkg_y + pkg_h / 2), (c["x"] - 4, pkg_y + pkg_h / 2)],
                                "accent": c["accent"]})
            D["labels"].append({"x": bx + 36, "y": od["cy"] - 14,
                                "text": c["branch"]["optional"]["no_label"],
                                "accent": c["accent"]})
        else:
            last = c["nodes"][-1]
            D["arrows"].append({"pts": [(cx, last["y"] + last["h"]), (cx, pkg_y - 4)],
                                "accent": None})

    # ── converge into the end pill ──────────────────────────────────────────
    join_y = pkg_y + pkg_h + 42
    end_y = join_y + 26
    D["end"] = {"cx": centre, "cy": end_y + 28, "w": 560, "h": 56}
    for i, c in enumerate(cols):
        pts = [(c["cx"], pkg_y + pkg_h), (c["cx"], join_y), (centre, join_y)]
        if i == 0:
            pts += [(centre, end_y - 4)]
        D["arrows"].append({"pts": pts, "accent": "end", "head": i == 0})

    # ── side panel, pinned top-right ────────────────────────────────────────
    p = content.get("panel")
    if p:
        ph = 62 + 33 * len(p["items"])
        D["panel"] = {"x": canvas_w - 40 - 440, "y": 34, "w": 440, "h": ph,
                      "panel": p}

    D["columns"] = cols
    D["canvas_h"] = int(D["end"]["cy"] + D["end"]["h"] / 2 + 100)
    D["footer_y"] = D["canvas_h"] - 10
    D["rule_foot_y"] = D["canvas_h"] - 32
    D["canvas_h"] += 0
    return D


# ═════════════════════════════════════════════════════════════════ 3. GATE ═══

def _lin(c):
    c /= 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def _lum(hx):
    hx = hx.lstrip("#")
    r, g, b = (int(hx[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast(a, b):
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def gate(tokens, verbose=True):
    """Every colour pair the renderer can produce. Returns list of failures."""
    T, A = tokens, tokens["accents"]
    page, white, subtle = T["page"], "#ffffff", T["subtle"]
    checks = [("body sublines", T["sub_text"], white, 4.5),
              ("footer / subtitle", T["sub_text"], page, 4.5),
              ("node titles", T["dark"], white, 4.5)]
    for name, a in A.items():
        checks += [
            (f"{name}: edge labels", a["text"], page, 4.5),
            (f"{name}: white on fill", white, a["text"], 4.5),
            (f"{name}: caption on subtle", a["tint"], subtle, 4.5),
            (f"{name}: border on page", a["shape"], page, 3.0),
            (f"{name}: border on white", a["shape"], white, 3.0),
            (f"{name}: dashed on subtle", a["dash"], subtle, 3.0),
        ]
    fails = []
    if verbose:
        print(f"  {'pair':34}{'ratio':>8}{'need':>7}")
    for label, fg, bg, need in checks:
        r = contrast(fg, bg)
        ok = r >= need
        if not ok:
            fails.append((label, r, need))
        if verbose:
            print(f"  {label:34}{r:7.2f}:1{need:7.1f}  {'ok' if ok else 'FAIL'}")
    return fails


# ═══════════════════════════════════════════════════════════════ 4. RENDER ═══

def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def fit_size(s, max_w, base, mono=False, floor=8.5):
    """Shrink a font size until the string fits the box.

    Long labels are the normal case once someone writes their own content —
    the original diagram happened to use short filenames. Rather than clip or
    overflow, step the size down to fit, with a floor so it stays readable.
    """
    per_char = 0.60 if mono else 0.53
    needed = len(str(s)) * per_char * base
    if needed <= max_w:
        return base
    return max(floor, round(max_w / (len(str(s)) * per_char), 1))


def render_svg(D, content, tokens):
    T, A, F = tokens, tokens["accents"], tokens["fonts"]
    W, H = D["canvas_w"], D["canvas_h"]
    o = []
    add = o.append

    def text(x, y, s, size=14, fill=None, family=None, weight="normal",
             anchor="middle", style="normal", spacing="0"):
        add(f'<text x="{x}" y="{y}" font-family="{family or F["serif"]}" '
            f'font-size="{size}" font-weight="{weight}" font-style="{style}" '
            f'fill="{fill or T["dark"]}" text-anchor="{anchor}" '
            f'letter-spacing="{spacing}">{esc(s)}</text>')

    def box(x, y, w, h, stroke, fill="#ffffff", rx=10, sw=2.2, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" ry="{rx}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def diamond(cx, cy, hw, hh, stroke):
        add(f'<path d="M {cx} {cy-hh} L {cx+hw} {cy} L {cx} {cy+hh} L {cx-hw} {cy} Z" '
            f'fill="#ffffff" stroke="{stroke}" stroke-width="2.2" stroke-linejoin="round"/>')

    def node_box(x, y, w, h, stroke, nd, fill="#ffffff"):
        box(x, y, w, h, stroke, fill)
        cx = x + w / 2
        mono = bool(nd.get("mono"))
        text(cx, y + 29, nd["title"],
             size=fit_size(nd["title"], w - 26, 17 if mono else 16, mono),
             family=F["mono"] if mono else F["sans"], weight="bold")
        ty = y + 51
        for sline in nd.get("subs", []):
            text(cx, ty, sline, size=fit_size(sline, w - 24, 12.5, floor=9),
                 family=F["serif"], fill=T["sub_text"])
            ty += SUBLINE_H

    add('<?xml version="1.0" encoding="UTF-8"?>')
    add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}" role="img" aria-label="{esc(content["title"])}">')
    add('<defs>')
    for key in ["dark"] + list(A):
        col = T["dark"] if key == "dark" else A[key]["shape"]
        add(f'<marker id="ah-{key}" viewBox="0 0 10 10" refX="9" refY="5" '
            f'markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">'
            f'<path d="M 0 0 L 10 5 L 0 10 z" fill="{col}"/></marker>')
    add('</defs>')
    add(f'<g id="Background"><rect width="{W}" height="{H}" fill="{T["page"]}"/></g>')

    # header
    add('<g id="Title">')
    text(60, D["title_y"], content["title"], size=42, family=F["sans"],
         weight="bold", anchor="start", spacing="-0.5")
    if content.get("subtitle"):
        text(62, D["subtitle_y"], content["subtitle"], size=19, fill=T["sub_text"],
             anchor="start", style="italic")
    add(f'<rect x="60" y="{D["rule_y"]}" width="120" height="4" rx="2" '
        f'fill="{A["skill"]["shape"]}"/>')
    add('</g>')

    # side panel
    if D.get("panel"):
        p, pd = D["panel"], D["panel"]["panel"]
        add('<g id="Side-panel">')
        box(p["x"], p["y"], p["w"], p["h"], A["end"]["shape"], T["page"], rx=12)
        add(f'<rect x="{p["x"]}" y="{p["y"]}" width="8" height="{p["h"]}" rx="4" '
            f'fill="{A["end"]["shape"]}"/>')
        text(p["x"] + 28, p["y"] + 28, pd["title"], size=16.5, family=F["sans"],
             weight="bold", fill=A["end"]["text"], anchor="start")
        text(p["x"] + 28, p["y"] + 48, pd["subtitle"], size=12.5,
             fill=T["sub_text"], anchor="start", style="italic")
        yy = p["y"] + 78
        for i, it in enumerate(pd["items"], 1):
            add(f'<circle cx="{p["x"]+37}" cy="{yy-4}" r="9.5" fill="{A["end"]["text"]}"/>')
            text(p["x"] + 37, yy, i, size=11.5, family=F["sans"], weight="bold",
                 fill="#ffffff")
            text(p["x"] + 54, yy - 2, it["label"], size=12.5, family=F["sans"],
                 weight="bold", anchor="start")
            text(p["x"] + 54, yy + 13, it["desc"], size=11.5, fill=T["sub_text"],
                 anchor="start")
            yy += 33
        add('</g>')

    # arrows first, so boxes sit on top of them
    add('<g id="Arrows" fill="none" stroke-linecap="round" stroke-linejoin="round">')
    for a in D["arrows"]:
        key = a["accent"] or "dark"
        col = T["dark"] if a["accent"] is None else A[a["accent"]]["shape"]
        d = "M " + " L ".join(f"{px} {py}" for px, py in a["pts"])
        head = ' marker-end="url(#ah-%s)"' % key if a.get("head", True) else ""
        add(f'<path d="{d}" stroke="{col}" stroke-width="2"{head}/>')
    add('</g>')

    add('<g id="Edge-labels">')
    for l in D["labels"]:
        text(l["x"], l["y"], l["text"], size=12.5, style="italic",
             fill=A[l["accent"]]["text"], anchor=l.get("anchor", "middle"))
    add('</g>')

    # start + decision
    add('<g id="Start">')
    s = D["start"]
    box(s["cx"] - s["w"] / 2, s["cy"] - s["h"] / 2, s["w"], s["h"], T["dark"],
        T["subtle"], rx=27)
    text(s["cx"], s["cy"] + 6, content["start"], size=17, family=F["sans"], weight="bold")
    dd = D["decision"]
    diamond(dd["cx"], dd["cy"], dd["hw"], dd["hh"], T["dark"])
    for i, ln in enumerate(dd["lines"]):
        text(dd["cx"], dd["cy"] - 6 + i * 20, ln, size=14.5, family=F["sans"], weight="bold")
    add('</g>')

    # columns
    for c in D["columns"]:
        acc = A[c["accent"]]
        add(f'<g id="Column-{c["branch"]["id"]}">')
        box(c["x"], c["header_y"], c["w"], HEADER_H, acc["shape"], acc["text"])
        text(c["cx"], c["header_y"] + 29, c["branch"]["header"], size=17,
             family=F["sans"], weight="bold", fill=T["page"], spacing="1.6")
        for nd in c["nodes"]:
            node_box(c["x"], nd["y"], c["w"], nd["h"], acc["shape"], nd["node"],
                     fill=T["subtle"] if nd["node"].get("muted") else "#ffffff")
        if c.get("opt_decision"):
            od = c["opt_decision"]
            diamond(od["cx"], od["cy"], od["hw"], od["hh"], acc["shape"])
            for i, ln in enumerate(od["lines"]):
                text(od["cx"], od["cy"] - 5 + i * 18, ln, size=14,
                     family=F["sans"], weight="bold")
            for oi in c["opt_items"]:
                box(oi["x"], oi["y"], oi["w"], oi["h"], acc["dash"], T["subtle"],
                    sw=1.8, dash="6 4")
                ocx = oi["x"] + oi["w"] / 2
                ot = oi["item"]["title"]
                text(ocx, oi["y"] + 26, ot,
                     size=fit_size(ot, oi["w"] - 14, 13, mono=True, floor=8),
                     family=F["mono"], weight="bold")
                for j, sline in enumerate(oi["item"]["subs"]):
                    text(ocx, oi["y"] + 48 + j * 14, sline,
                         size=fit_size(sline, oi["w"] - 12, 10, floor=7.5),
                         fill=T["sub_text"])
                text(ocx, oi["y"] + 82, "optional", size=9.5, family=F["sans"],
                     fill=acc["tint"], spacing="0.8")
        node_box(c["x"], c["pkg"]["y"], c["w"], c["pkg"]["h"], acc["shape"],
                 c["pkg"]["node"])
        add('</g>')

    # end pill + footer
    add('<g id="Finish">')
    e = D["end"]
    box(e["cx"] - e["w"] / 2, e["cy"] - e["h"] / 2, e["w"], e["h"],
        A["end"]["shape"], A["end"]["text"], rx=28)
    text(e["cx"], e["cy"] + 7, content["end"], size=19, family=F["sans"],
         weight="bold", fill=T["page"])
    if content.get("footer"):
        add(f'<rect x="60" y="{D["rule_foot_y"]}" width="{W-120}" height="1.4" '
            f'fill="{T["hairline"]}"/>')
        text(60, D["footer_y"], " ".join(content["footer"].split()), size=12.5,
             fill=T["sub_text"], anchor="start")
    add('</g></svg>')
    return "\n".join(o)


def render_mermaid(content):
    """A text export that pastes straight into FigJam, Whimsical or Notion."""
    lines = ["flowchart TD", f'  START(["{content["start"]}"])',
             f'  DEC{{"{" ".join(content["decision"])}"}}', "  START --> DEC"]
    for b in content["branches"]:
        bid = b["id"].upper()
        prev = "DEC"
        edge = f'|{b["edge_label"]}|'
        for i, nd in enumerate(b["nodes"]):
            nid = f"{bid}{i}"
            label = nd["title"] + (" — " + "; ".join(nd["subs"]) if nd.get("subs") else "")
            lines.append(f'  {nid}["{label}"]')
            lines.append(f"  {prev} -->{edge} {nid}" if edge else f"  {prev} --> {nid}")
            prev, edge = nid, ""
        if b.get("optional"):
            o = b["optional"]
            lines.append(f'  {bid}OPT{{"{" ".join(o["decision"])}"}}')
            lines.append(f"  {prev} --> {bid}OPT")
            for j, it in enumerate(o["items"]):
                lines.append(f'  {bid}O{j}["{it["title"]} — {"; ".join(it["subs"])}"]')
                lines.append(f'  {bid}OPT -->|{o["yes_label"]}| {bid}O{j}')
                lines.append(f"  {bid}O{j} --> {bid}PKG")
            lines.append(f'  {bid}OPT -->|{o["no_label"]}| {bid}PKG')
        else:
            lines.append(f"  {prev} --> {bid}PKG")
        lines.append(f'  {bid}PKG["{b["package"]["title"]}"]')
        lines.append(f"  {bid}PKG --> END")
    lines.append(f'  END(["{content["end"]}"])')
    return "\n".join(lines)


# ══════════════════════════════════════════════════════════════════ MAIN ═════

def main():
    ap = argparse.ArgumentParser(description="Build a flowchart from YAML.")
    ap.add_argument("--content", required=True, help="path to the content YAML")
    ap.add_argument("--tokens", default=DEFAULT_TOKENS, help="path to the tokens YAML")
    ap.add_argument("--out", default="out", help="output directory")
    ap.add_argument("--name", default="flowchart", help="output file stem")
    args = ap.parse_args()

    content, tokens = load(args.content, args.tokens)
    out_dir, stem = args.out, args.name

    print("checking colour contrast (WCAG 2.1 AA)")
    fails = gate(tokens)
    if fails:
        print("\nBUILD FAILED — fix tokens.yaml:")
        for label, r, need in fails:
            print(f"  {label}: {r:.2f}:1, needs {need}:1")
        sys.exit(1)
    print("  all pairs pass\n")

    D = layout(content, tokens)
    svg = render_svg(D, content, tokens)

    os.makedirs(out_dir, exist_ok=True)
    svg_path = os.path.join(out_dir, stem + ".svg")
    with open(svg_path, "w", encoding="utf-8") as f:
        f.write(svg)
    with open(os.path.join(out_dir, stem + ".mmd"), "w", encoding="utf-8") as f:
        f.write(render_mermaid(content))

    written = [stem + ".svg", stem + ".mmd"]
    try:
        import cairosvg
        cairosvg.svg2pdf(url=svg_path, write_to=os.path.join(out_dir, stem + ".pdf"))
        cairosvg.svg2png(url=svg_path, write_to=os.path.join(out_dir, stem + ".png"),
                         output_width=2400)
        written += [stem + ".pdf", stem + ".png"]
    except ImportError:
        print("  (cairosvg not installed — skipping PDF and PNG)")

    nodes = sum(len(b["nodes"]) + len(b.get("optional", {}).get("items", [])) + 1
                for b in content["branches"])
    print(f"canvas {D['canvas_w']} x {D['canvas_h']}  ·  "
          f"{len(content['branches'])} branches  ·  {nodes} nodes  ·  "
          f"{len(D['arrows'])} arrows")
    for n in written:
        print(f"  {os.path.join(out_dir, n)}")


if __name__ == "__main__":
    main()
