# Reports in Spaces

Use this guide after `build-report` selects Spaces. A complete report has a readable main Page, native embedded charts, and source subpages that let a reader trace each material finding to its evidence. Keep the substantive analysis and important caveats in the report; move reproducibility detail into sources rather than shortening the analysis.

## Resolve the destination

Use this workflow after [output format selection](../../../shared/output-and-template-handling.md#output-format-selection) chooses an available, authorized Spaces destination. Follow the shared [Spaces practices](../../../shared/output-and-template-handling.md#spaces) for destination IDs, audience, metadata, scoped instructions, and recovery. Resolve names or links to actual IDs; clarify conflicting matches without requiring a location choice for the personal default. Use the current supported Page creation, editing, visualization, and nesting operations.

## Compose the main Page

Use the report skill’s narrative standards: a natural finding title, a visible Executive Summary for a substantial report, and sections whose headings state the supported findings. Usually give the summary two to four concise findings with the numbers that make them credible. Keep interpretation close to its chart. Use native headings, paragraphs, lists, and occasional comparison tables; do not embed the entire report as an HTML app.

Keep prose unboxed and readable. Apply the task’s supplied or applicable context-skill style guide to the Page and charts. Native Page typography and layout may be host-controlled; disclose material unsupported styling accurately rather than replacing the surface. Compact large numbers in the narrative while retaining exact values in sources. Explain overlapping segments, incomplete periods, denominator changes, attribution limits, and causal uncertainty where they affect a conclusion. Put detailed scope and methodology later. Use recommendations only when supported by the findings. Preserve a requested title, structure, and user edits.

### Show report progress

Before opening an unfinished main Page, place this notice in its own first block, above the report body:

```markdown
> ⏳ **Report in progress.** Data agent is working, and this Page’s content may change.
```

Retain this block when replacing draft content or adding charts and source pages; a chat update alone is not a visible Page status. During final verification, change the label to **Checking the report** and briefly name the remaining checks. Remove the notice only after the requested report and its verification are complete, retaining any material limitations in the report. Read back the saved Page to confirm removal before the final handoff.

If ending the turn with unfinished work, change the notice to **Draft — incomplete** and state what remains. On resumption, read the current Page and update the same status block. This is ordinary Page content, not an automatic activity indicator; do not invent percentages or imply that work continues after it has stopped. Small edits to an otherwise complete report need no construction notice.

### Claim citations

Create a source subpage for each distinct material number, calculation, or evidence-backed claim. Closely related numbers in the same calculation can share one page; unrelated claims should not be hidden in one source page for an entire section. Repeated uses of the same claim reuse its source page and number.

Number sources in order of first appearance, including chart sources, and keep a mapping from claim/chart identity to number and Page ID. Use titles such as `[1] Active users increased by 12%` and `[2] Chart: Active users by week`. Create children in that order and use a supported ordering operation if available. Preserve numbers and IDs during small edits. Do not promise custom sibling sorting or collapsed headings unless the current Page tools support and verify them.

Place a plain inline citation directly after the supported text, with only the numeral linked. Use literal brackets outside the Markdown link:

```markdown
Active users reached 112k, up 12% from the prior week. \[[1](SOURCE_PAGE_URL)\]
```

The result is an ordinary inline `[1]`, not a superscript. Use the returned source Page URL. Do not link the whole claim or put an extra standalone citation block after every sentence. Native Page-link decorations are controlled by the host; do not invent a flag to remove them.

### Charts and their source links

Use the selected Page host's supported visualization creation tools and current HTML/content contract. Read the installed Visualize skill when it supplies applicable chart-authoring guidance, while following the Page tool's own upload, size, theme and delivery requirements. Keep reviewed values in the authorized Page; do not load a Data app shell or require a new chart-component runtime for this workflow.

Choose a chart that faithfully expresses the analytical comparison. Preserve reviewed values, units, series order and color identity, scale, legend behavior and useful interactions when moving an existing report to Pages. Keep transient interaction state local. Send the reviewed chart content through the Page visualization tool and retain its actual returned reference. Reuse the same chart in the report and source Page, subject to destination-specific file access below. If no suitable rendering route is supported, retain the selected Page and explain the concrete visualization limitation; do not invent a release or change the artifact's audience or destination.

Give each chart one visible title inside its visualization HTML, in both the report and its source subpage. Omit adjacent native Page headings or captions that repeat or paraphrase that title. Preserve section headings that state a distinct finding, source-page document titles, and useful chart subtitles, units, and labels. Keep the visualization tool’s title, embed alt text, and chart accessibility descriptions meaningful; they do not require another visible heading.

Place a “View source” link immediately below each chart, using the returned chart source Page URL:

```markdown
[View source](CHART_SOURCE_PAGE_URL)
```

Keep raw chart data tables, SQL, chart mappings, and chart-data expanders out of the main Page and visualization. A small comparison table that is itself part of the argument is still appropriate. Include the same chart near the top of its own source subpage, plus the exact plotted values and transformations there. Reuse the reviewed chart HTML and data; do not rebuild a different chart for the source page. Only image-style visualization embeds execute, for example `![Chart title](visualize:RETURNED_FILE_ID)`; ordinary Markdown links are downloads. Never invent file IDs.

When reusing a visualization or image across Pages, confirm that the current tool contract supports reuse and the file is accessible from each destination Page. A working source-subpage reference or shared Space/parent does not establish destination access. If reuse is unsupported or unverified, create the visualization using the destination Page's ID and the same reviewed HTML, or use its supported image-upload workflow; retain the exact returned reference. Check saved media references through supported Page-scoped reads. Page and file permissions are independent: a successful read verifies the acting user's access, not every reader's access or the rendered result. Repair a failed reference in place without changing the Page's audience or sharing.

Keep charts legible at the Page width: labeled units and dates, readable ticks, sufficient contrast, sensible axes, and enough room for long category names. Avoid truncating labels, scrolling a tiny plot inside a large frame, or crowding several unrelated charts into one embed. State a material nonzero-axis choice in the chart’s source explanation. Do not claim unsupported editing or persistence capabilities.

Pages can use light or dark mode. Apply the shared [colors and appearance guidance](../../../shared/shared-skill-instructions.md#accessible-colors-and-appearance) to report text, tables, and embedded charts. Prefer native Page styling for prose and the visualization host's supported theme colors throughout each chart. Theme the chart background, marks, axes, labels, legends, and tooltips together; changing a wrapper's background or text color may not style its child chart. Avoid fixed light backgrounds with theme-dependent light labels, or the reverse. If a requested style uses a fixed chart background, give its contents a complete, contrasting palette. Inspect the actual embeds in both modes, including their source subpages.

## Build source subpages

Use the following order as a readable evidence trail, adapting headings to the claim. Lead with the evidence specific to this source rather than a large shared query dump. Preserve all information that would be available in a source panel, including complete saved results within the declared scope. A formatting change must not discard provenance or silently rerun the analysis.

1. **Backlink and finding.** Link back to the report, ideally the observed claim/chart block. State exactly what this source supports. For a chart, embed the same chart here.
2. **The numbers.** A compact table of exact inputs, comparison dates, and results. For a document or methodological claim, use “What was reviewed” with the specific supporting facts instead. This is the short evidence needed to understand this claim, not every result row first.
3. **How the result is calculated.** Explain the calculation in plain language, then give its actual inputs, formula, denominator, transformations, and display rounding. For charts, explain field-to-axis mappings, filtering, aggregation, ranking, and any “Other” bucket. Keep unrounded values available. A derived result is not a new warehouse query execution.
4. **What this tells us.** Interpret the result and explain the limits that affect it: population, attribution, overlap, timing, causality, or missing evidence. Distinguish observed measurements from hypotheses or recommendations.
5. **Source and definition.** Link to the original source and name the true metric, identity unit, population, filters, grain, period, timezone when relevant, and coverage. A compact “About this data” table can hold these details. Separate data-through/as-of date, upstream refresh time, query execution time, and file retrieval time. Record unknown metadata as unknown rather than inferring it. Explain whether the Page contains a saved snapshot or a verified refresh mechanism.
6. **Evidence trail.** Explain the actual path from source definition to retrieved rows to transformation to this finding, and the checks performed. Include reconciliation and residuals where relevant. Do not turn expected checks into claimed completed audits, completeness guarantees, or null counts.
7. **Query runs and SQL queries, when applicable.** Preserve original query links/IDs, engine, execution timestamps, row counts, scope, and exact executed SQL. Keep multiple inputs distinguishable and scope each to the claim. For derived calculations, link the actual upstream runs and show the local calculation; do not invent a separate execution.
8. **Saved query results or source evidence.** Preserve the complete saved rows within the stated scope, including returned fields needed to reproduce the result, below the concise explanation. For large outputs, use a supported durable attachment or an accessible canonical result link with its scope and limitations; do not label a truncated preview as complete. Include exact plotted rows for charts. Reuse an existing canonical evidence block/page via a direct link when it avoids duplicating the same full result; the claim’s inputs and calculation should still be understandable here.

For file-backed evidence, name the actual file, relevant sheet/range or columns, and read/transform details; keep the necessary rows available in the Page or an authorized attachment rather than relying on a local filesystem path the reader cannot open. For document-only sources, retain the title, link, reviewed passage or concise evidence summary, freshness, and whether it was directly read or only indexed. Omit inapplicable SQL/query headings. Do not manufacture queries or warehouse metadata for files or documents. Do not repeat the same definition several times merely because several queries share it.

A synthetic arithmetic example of the intended level of detail: a source for “Active users rose 12%” shows prior = 100,000 and current = 112,000, then `(112,000 − 100,000) / 100,000 × 100 = 12%`, the two reporting windows, the actual active-user definition, and the source rows. This is a formatting example, never replacement evidence for a real report.

## Create and connect the Pages

1. Plan the report’s narrative, chart specifications, and claim/source mapping from reviewed evidence. Reuse existing relevant Pages if revising; do not make duplicate sources for repeated claims.
2. Create the main Page in the resolved destination once the first useful slice is ready. Include the [progress notice](#show-report-progress) in its initial blocks. Apply [creation metadata](../../../shared/output-and-template-handling.md#creation-metadata) to it and every source child; children do not inherit the namespace. Keep the main Page's returned ID and apply [automatic Page opening](../../../shared/output-and-template-handling.md#opening-and-report-handoff). Create source children under it in citation order, retaining their returned IDs and URLs.
3. Write the native report blocks with real source links. Use supported visualization operations for charts. Write each source page with its own inputs, explanation, provenance, results, and backlink. Update block-specific backlinks only after observing the main Page’s actual block IDs.
4. Keep the saved identities and mapping available and continue editing the same Pages as the report develops. On a partial failure, verify what was saved and resume; do not restart by creating another report tree.

Follow the live schema for insertion anchors, sequence/hash guards, and HTML upload limits. In particular, do not assume every Page editor accepts `after_block_id` for Markdown insertion; use the supported position object returned by its contract. A visualization size error should be addressed by simplifying the embed or using a supported chart artifact, not by moving the report to Sites.

## Revise and refresh

Read the current main Page and affected source pages first, including relevant collaborator changes. Apply the smallest requested change with current edit guards. Preserve unrelated content, user edits, parent/Space, audience, source Page IDs, and working citations. Update both copies of an affected chart and its exact values/calculation. If a claim repeats, update all affected mentions while retaining its source identity.

A presentation-only edit uses saved evidence. A requested data refresh rechecks the original source, definitions, comparisons, claims, captions, scope, and timestamps; it does not merely change the as-of label. State newly unavailable inputs and retain traceable prior evidence where needed. Do not apply an HTML app’s scheduler, source-binding API, or publication contract to a Page. Use only a supported, authorized Page refresh mechanism, and do not imply that a saved Page updates automatically.

## Export or share a Page report

For a requested document, slide deck, or PDF, read the current Page and relevant source pages and use the corresponding installed Documents, Presentations, or PDF skill. Preserve its narrative, exact claims, source links, definitions, caveats, and chart meaning. Capture or export the existing chart through supported read-only tools when possible; if a chart must be recreated from saved plotted values, verify it against the original and record that in working evidence. Inspect the resulting artifact with the format skill’s validation workflow. Do not create an intermediate Data app or call app-only snapshot, presentation, or conversion endpoints for a Page.

For a requested shareable summary, use the current Page as evidence and retain its real authorized URL. A Page link does not require Sites publication. Drafting a summary does not authorize sending it or expanding the Page’s audience; follow the requested channel’s write and sharing rules.

## Verify and deliver

Read back the saved report and source pages, including the shared attribution checks. Check the destination/parent metadata, completeness of the narrative, unique source mapping, working citations and backlinks, exact arithmetic, evidence scopes, and every visualization reference. Ensure only numerals are linked in claim citations, chart links say “View source,” raw chart data is in sources, and each chart source contains the same chart. Check that each chart has one visible title without a redundant adjacent heading or caption. Confirm that relevant SQL, rows, definitions, timing, and caveats survived any migration or revision.

Inspect the original Page in its delivery host with supported UI tools when available, switching Pages only as needed. Follow the shared [wait, diagnose, and preserve procedure](../../../shared/shared-skill-instructions.md#preserve-charts-during-verification). A separate browser preview is secondary evidence; if it cannot inspect the Page iframe, keep the saved interactive chart and record that limitation. Inspect the main report, representative numeric and document source pages, and each chart source for legibility and the expected structure. Check affected embeds in light and dark mode and at a narrow Page width for loaded charts, visible marks, readable labels, clipping, and excess spacing. A standalone chart preview, attachment read, or saved Markdown does not prove that the final Page embed renders correctly. Use readback for all source pages and a bounded visual review focused on new or changed content; repair observed failures and recheck. Record unavailable preview or theme checks as unverified in working evidence; file validation does not establish rendered validation.

Exercise one known interaction in the actual report Page, then inspect its chart source in a background browser without opening a source subpage in the user's sidebar or panel. For a multi-series trend, hover between the lines at two dates (including the last), check the date, every value and its units against reviewed rows, move off to dismiss, and try keyboard and legend behavior. Compare with the original chart when migrating a report. A resting screenshot cannot verify this; distinguish “saved,” “rendered,” and “interaction verified,” naming the surface actually checked.

Return to the main report if another Page is selected, then use the [Page handoff](../../../shared/output-and-template-handling.md#opening-and-report-handoff), keeping queued opening distinct from confirmed visibility. Do not create an HTML companion, publish a Site, or offer a second location as a required completion step for a successful Spaces report.
