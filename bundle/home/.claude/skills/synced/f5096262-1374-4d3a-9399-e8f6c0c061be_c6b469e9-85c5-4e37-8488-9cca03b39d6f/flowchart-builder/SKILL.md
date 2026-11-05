---
name: flowchart-builder
description: >
  Build a branching flowchart as a real vector file — SVG for Illustrator, plus PDF, PNG and
  Mermaid — from a short YAML description, with layout and arrow routing computed automatically
  and a WCAG contrast check that blocks the build if the palette fails. Use this whenever the
  user wants a flowchart, process diagram, decision tree, approval flow, onboarding flow,
  escalation path, workflow chart, or "how does X work" diagram — and especially when they say
  the diagram will need updating later, or ask to add, remove, reword or restyle steps in a
  chart you built before. Also use it when the user wants a diagram they can open in Illustrator,
  print, or paste into FigJam, Whimsical or Notion. Prefer this over drawing a diagram by hand
  in SVG or HTML, over Mermaid alone, and over a design tool, whenever the shape fits: a start,
  one decision, two or more parallel branch columns, an optional side-row, and a converge.
---

# Flowchart builder

Turns a YAML description of a branching process into a properly typeset diagram. You write the
content; the script works out every coordinate.

## When this fits — and when it doesn't

The layout engine understands one family of diagram, and understands it well:

```
              start
                │
             decision
            ╱        ╲
      column A       column B          (two or more, any number)
          │              │
     [optional row]      │             (a sub-decision + side-boxes + bypass)
          │              │
      package A      package B
            ╲        ╱
             converge
```

If the user's diagram fits that shape, use this skill. If it doesn't — a cyclic graph, a swimlane
diagram, a mind map, a sequence diagram, an org chart — say so plainly and reach for Mermaid or a
diagramming tool instead. Bending this engine into a shape it wasn't built for produces worse
results than not using it, and the honest answer costs the user less than a bad diagram.

## How to use it

**1. Write the content file.** Copy `assets/example-claude-files.yaml` as your starting point and
replace its content. The schema is in `references/schema.md` — read that before writing your first
file. Never put a coordinate, size or colour in this file; those are not part of it.

**2. Build.**

```bash
python3 scripts/build.py --content chart.yaml --out out/ --name my-diagram
```

`--tokens` defaults to `assets/tokens.yaml`, which is already WCAG AA compliant, so you usually
don't pass it. Requires `pyyaml`; `cairosvg` is optional and adds the PDF and PNG.

**3. Look at the PNG before you hand it over.** Read the rendered image and check it with your own
eyes — labels legible, nothing overlapping, the flow reading in the right order. Long labels are
auto-shrunk to fit, but a very long one will end up small, and it is better to reword it than to
ship something unreadable.

**4. Deliver the SVG plus whatever else fits the request.** SVG is the one that matters — it opens
in Illustrator with every box, arrow and text as a live object.

## The contrast gate

The build checks every colour pair the renderer can produce against WCAG 2.1 AA and **exits
non-zero** rather than writing files if any pair fails.

Don't work around this by loosening the check. If a custom colour fails, the build prints the exact
ratio and the threshold — darken that value slightly and re-run. The hue can stay; it is almost
always lightness that fails. The reason it's a hard failure rather than a warning is that an
accessibility report is advice, and advice gets skipped.

Each accent carries four values, because a colour does four jobs held to different standards:

| Value | Used for | Threshold |
|---|---|---|
| `shape` | borders, arrows | 3:1 (WCAG 1.4.11) |
| `text` | coloured text, and any fill carrying white text | 4.5:1 (1.4.3) |
| `dash` | dashed borders on a `subtle` fill | 3:1 |
| `tint` | small captions on a `subtle` fill | 4.5:1 |

The accent named `end` is special: it colours the converge arrows, the final pill and the side
panel. Keep it defined. Branch accents can be named anything.

## Changing an existing diagram

This is the case the skill exists for. Edit the content YAML and rebuild — every position and
arrow is recomputed, so adding a step in the middle costs the same as adding one at the end.
Keep the content file alongside the outputs so the next change starts from it rather than from a
reconstruction.

## Outputs

| File | For |
|---|---|
| `.svg` | Illustrator, Figma, Express, Canva — all import SVG |
| `.pdf` | printing and sharing |
| `.png` | 2400px wide, for chat and slides |
| `.mmd` | Mermaid text — pastes into FigJam, Whimsical, Notion, GitHub |

## Reference

- `references/schema.md` — every key in the content file, and what it does
- `assets/tokens.yaml` — the default accessible palette and type scale
- `assets/example-claude-files.yaml` — a complete worked example to copy
