# Content file schema

Everything below goes in the content YAML. Nothing else does — no coordinates, no sizes, no
colours. Quote every piece of text: commas and question marks are punctuation to a reader but
syntax to YAML, and the quotes settle the argument.

## Top level

| Key | Required | What it is |
|---|---|---|
| `title` | yes | Big heading, top-left |
| `subtitle` | no | Italic line under the title |
| `footer` | no | Small print along the bottom. Use `>-` for a folded multi-line string |
| `start` | yes | Text in the opening pill |
| `decision` | yes | List of strings — one per line inside the diamond. Two lines reads best |
| `branches` | yes | List of branch objects (below). Two or more |
| `end` | yes | Text in the final pill, after the branches converge |
| `panel` | no | Side panel, pinned top-right (below) |

## A branch

| Key | Required | What it is |
|---|---|---|
| `id` | yes | Short identifier. Also used for the SVG group name and Mermaid node prefix |
| `header` | yes | Text in the coloured band at the top of the column |
| `accent` | yes | Name of an accent in the tokens file |
| `edge_label` | yes | Label on the arrow from the decision into this column |
| `nodes` | yes | List of node objects, in order |
| `optional` | no | An optional block (below) |
| `package` | yes | The node at the bottom of the column, before the converge |

## A node

| Key | Required | What it is |
|---|---|---|
| `title` | yes | The bold line |
| `subs` | no | List of caption lines under the title. Each list entry is one line — the box grows to fit |
| `mono` | no | `true` renders the title in a monospace face. Use it for real filenames |
| `muted` | no | `true` gives the box a subtle grey fill. Use it for genuinely optional steps |

Long titles and captions are shrunk automatically to fit their box, down to a readable floor.
If something ends up very small, reword it rather than shipping it small.

## The optional block

Produces a sub-decision, a row of dashed side-boxes, a fan-out, a merge, and a bypass edge that
skips around them. Delete the whole `optional:` key and the branch flows straight to its package.

| Key | Required | What it is |
|---|---|---|
| `decision` | yes | List of strings — one per line in the diamond |
| `yes_label` | yes | Label on the edge into the side-boxes |
| `no_label` | yes | Label on the bypass edge |
| `items` | yes | List of `{title, subs}` — usually two to four. They divide the column width evenly |

## The panel

| Key | Required | What it is |
|---|---|---|
| `title` | yes | Bold heading |
| `subtitle` | no | Italic line under it |
| `items` | yes | List of `{label, desc}`. Each gets a numbered circle. The panel grows to fit |

## Minimal working example

```yaml
title: "Password reset"
start: "User clicks 'forgot password'"
decision:
  - "Is the account"
  - "verified?"
branches:
  - id: verified
    header: "VERIFIED"
    accent: skill
    edge_label: "yes"
    nodes:
      - title: "Send reset link"
        subs: ["expires after 30 minutes"]
    package:
      title: "Password changed"
      subs: ["user is signed out everywhere"]
  - id: unverified
    header: "NOT VERIFIED"
    accent: plugin
    edge_label: "no"
    nodes:
      - title: "Send verification email"
        subs: ["then restart the reset"]
    package:
      title: "Account verified"
      subs: ["reset can now proceed"]
end: "User signs in again"
```

## Things that will stop the build

- A missing top-level key — the script names which one.
- A branch whose `accent` isn't defined in the tokens file — it lists the ones that are.
- Any colour pair below its WCAG threshold — it prints the ratio and the threshold.
- Unquoted text containing `:`, `#`, `?` or a leading `-`. YAML reads those as syntax.
