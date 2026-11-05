import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import {
  builtInExportDestinations,
  createExportCatalog,
  dataAppExportOptions,
  exportDestinationId,
  safeExportIcon,
} from "../src/export-catalog.js";
import { dataAppActionRequest } from "../src/data-app-actions.js";

const builtinIds = ["spaces-page", "pdf", "markdown", "site", "word", "powerpoint", "spreadsheet", "jupyter-notebook"];
const dependencies = [
  { name: "google-drive", marketplace: "openai-curated", categories: ["Export"] },
  { name: "notion", marketplace: "openai-curated", categories: ["Export"], iconSrc: "https://example.com/notion.png" },
  { name: "Tableau", marketplace: "Exact-Marketplace", categories: ["Export"] },
];
const plugins = createExportCatalog(dependencies).filter((destination) => destination.plugin);
const drive = plugins[0].id;
const notion = plugins[1].id;
const ids = (snapshot) => dataAppExportOptions(snapshot).map((option) => option.id);
const snapshot = (selected, destinations = plugins) => ({ exportPreferences: { selected, destinations } });

test("settings and artifacts share all built-ins and the manifest's exact Export dependency IDs", async () => {
  const manifest = JSON.parse(
    await readFile(new URL("../../../../.codex-plugin/plugin.json", import.meta.url), "utf8"),
  );
  const exports = manifest.extensions["com.openai"].dependencies.filter((value) => value.categories.includes("Export"));
  const catalog = createExportCatalog(manifest.extensions["com.openai"].dependencies);
  assert.deepEqual(
    catalog.map((row) => row.id),
    [...builtinIds, ...exports.map((row) => `plugin:${row.name.toLowerCase()}@${row.marketplace}`)],
  );
  assert.deepEqual(
    builtInExportDestinations.map((row) => row.id),
    builtinIds,
  );
  assert.equal(exportDestinationId("Tableau", "Exact-Marketplace"), "plugin:tableau@Exact-Marketplace");
  assert.equal(
    exportDestinationId("google-drive", "openai-curated-remote"),
    "plugin:google-drive@openai-curated-remote",
  );
  assert.equal(
    createExportCatalog([{ name: "slack", marketplace: "test", categories: ["Messaging"] }]).length,
    builtinIds.length,
  );
});

test("legacy snapshots select built-ins only; all, subset, and none preserve distinct policies", () => {
  assert.deepEqual(ids(), builtinIds);
  assert.deepEqual(ids({}), builtinIds);
  assert.deepEqual(ids(snapshot(null)), [...builtinIds, drive, drive, notion, plugins[2].id]);
  assert.deepEqual(ids(snapshot([notion, "markdown", "pdf", notion])), [notion, "markdown", "pdf"]);
  assert.deepEqual(ids(snapshot(["word", "powerpoint"])), ["word", "powerpoint"]);
  assert.deepEqual(ids(snapshot(["spreadsheet", notion])), ["spreadsheet", notion]);
  assert.deepEqual(ids(snapshot([])), []);
  assert.deepEqual(ids(snapshot("pdf")), []);
  assert.deepEqual(ids(snapshot(["unknown", "plugin:google-drive@openai-curated-remote"])), []);
});

test("installed changes affect availability without resetting subsets or exact marketplace preferences", () => {
  const newlyInstalled = createExportCatalog([
    { name: "hex", marketplace: "other-marketplace", categories: ["Export"] },
  ]).at(-1);
  assert.ok(ids(snapshot(null, [...plugins, newlyInstalled])).includes(newlyInstalled.id));
  assert.deepEqual(ids(snapshot([notion, "pdf"], [])), ["pdf"]);
  assert.deepEqual(ids(snapshot([notion, "pdf"], [...plugins, newlyInstalled])), [notion, "pdf"]);
  assert.deepEqual(ids(snapshot([], [...plugins, newlyInstalled])), []);
  const otherDrive = createExportCatalog([{ ...dependencies[0], marketplace: "openai-curated-remote" }]).at(-1);
  const actions = dataAppExportOptions(snapshot(null, [plugins[0], otherDrive])).map((option) => option.action);
  assert.equal(new Set(actions).size, actions.length);
  assert.ok(actions.includes(`${drive}/google-docs`));
  assert.ok(actions.includes(`${otherDrive.id}/google-docs`));
});

test("plugin destinations reject identity mismatches and unsafe icon references", () => {
  const invalid = [
    { ...plugins[1], id: "plugin:notion@another-marketplace" },
    { ...plugins[1], plugin: { name: "notion](https://evil.test)", marketplace: "openai-curated" } },
    { ...plugins[1], plugin: { name: "notion", marketplace: "marketplace/path" } },
  ];
  assert.deepEqual(ids(snapshot(null, invalid)), builtinIds);
  assert.equal(
    dataAppExportOptions(snapshot(null, [plugins[1], plugins[1]])).filter((row) => row.id === notion).length,
    1,
  );
  for (const icon of [
    "javascript:alert(1)",
    "file:///tmp/logo.png",
    "data:image/svg+xml,<svg/>",
    "https://user:secret@example.com/logo.png",
    "https://example.com/logo\n.png",
    "./logo.png",
  ]) {
    assert.equal(safeExportIcon(icon), undefined);
    assert.equal(dataAppExportOptions(snapshot([notion], [{ ...plugins[1], iconSrc: icon }]))[0].iconSrc, undefined);
  }
  assert.equal(safeExportIcon("https://example.com/icon.png"), "https://example.com/icon.png");
  assert.equal(safeExportIcon("data:image/png;base64,AA=="), "data:image/png;base64,AA==");
});

test("verified curated marketplace aliases preserve settings IDs and exact installed handoff references", () => {
  const aliased = { ...plugins[1], installedPluginId: "notion@openai-curated-remote" };
  const context = {
    surface: "report",
    snapshot: snapshot([notion], [aliased]),
    dataAppReference: { root: "/Users/example/report" },
  };
  assert.deepEqual(ids(context.snapshot), [notion]);
  assert.match(dataAppActionRequest(notion, context).prompt, /plugin:\/\/notion@openai-curated-remote/u);
  for (const installedPluginId of [
    "notion@personal",
    "other@openai-curated",
    "notion@openai-curated@extra",
    "notion@openai-curated/evil",
    "plugin://notion@openai-curated",
    null,
  ]) {
    assert.deepEqual(ids(snapshot([notion], [{ ...aliased, installedPluginId }])), []);
  }
  const custom = { ...plugins[2], installedPluginId: "tableau@exact-marketplace" };
  assert.deepEqual(ids(snapshot([custom.id], [custom])), [], "Other marketplace names remain case-sensitive");
});

for (const surface of ["report", "dashboard"]) {
  for (const transport of ["file", "hosted"]) {
    test(`${surface} ${transport} export handoffs use selected destinations, actual plugin identity and source context`, () => {
      const context = {
        surface,
        title: "Reviewed findings",
        snapshot: {
          ...snapshot(null),
          id: `export-${surface}`,
          queries: { private: { rows: [{ secret: "PRIVATE_ROW" }] } },
        },
        dataAppReference:
          transport === "file"
            ? { root: "/Users/example/Reviewed", htmlPath: "/Users/example/Reviewed/dist/index.html" }
            : { sourceUrl: "https://reviewed.openai.chatgpt.site/?tab=revenue&f.region=East" },
      };
      for (const option of dataAppExportOptions(context.snapshot)) {
        const request = dataAppActionRequest(option.action, context);
        assert.match(
          request.prompt,
          transport === "file" ? /\/Users\/example\/Reviewed/u : /tab=revenue&f.region=East/u,
        );
        assert.doesNotMatch(request.prompt, /PRIVATE_ROW/u);
        if (option.plugin) {
          assert.ok(
            request.prompt.includes(`plugin://${option.plugin.name.toLowerCase()}@${option.plugin.marketplace}`),
          );
          assert.match(request.prompt, /still installed and accessible before writing/u);
          assert.match(request.prompt, /never claim export success without that verification/u);
        }
      }
      assert.match(dataAppActionRequest(`${drive}/google-docs`, context).prompt, /convert-to-doc.*native Google Doc/u);
      assert.match(
        dataAppActionRequest(`${drive}/google-slides`, context).prompt,
        /convert-to-slides.*native Google Slides/u,
      );
      const markdown = dataAppActionRequest("markdown", context).prompt;
      assert.match(markdown, /\.md.*source links/u);
      assert.match(markdown, /relative image links/u);
      for (const [action, label] of [
        ["spaces-page", "Spaces Page"],
        ["word", "Document"],
        ["powerpoint", "Presentation"],
        ["spreadsheet", "Spreadsheet"],
      ]) {
        assert.equal(dataAppActionRequest(action, context).title, `Export ${surface} as ${label}`);
      }
      const spaces = dataAppActionRequest("spaces-page", context).prompt;
      assert.match(spaces, /skills\/build-report\/references\/spaces-report\.md/u);
      assert.match(spaces, /private personal Page/u);
      assert.match(spaces, /Read back the created Page/u);
      assert.match(spaces, /do not create a Space or change sharing/u);
      const spreadsheet = dataAppActionRequest("spreadsheet", context).prompt;
      assert.match(spreadsheet, /\$spreadsheets:Spreadsheets/u);
      assert.match(spreadsheet, /verified \.xlsx workbook/u);
      assert.match(spreadsheet, /shared\/data-app\.md spreadsheet export contract/u);
      assert.match(spreadsheet, /metric definitions/u);
      assert.deepEqual(dataAppActionRequest("site", context), dataAppActionRequest("sites", context));
      for (const action of ["spaces-page", "pdf", "markdown", "site", "spreadsheet", notion, `${drive}/google-docs`]) {
        assert.throws(
          () => dataAppActionRequest(action, { ...context, snapshot: snapshot([]) }),
          /not selected or available/u,
        );
      }
      assert.throws(
        () => dataAppActionRequest(notion, { ...context, snapshot: snapshot([notion], []) }),
        /not selected or available/u,
      );
      assert.throws(
        () => dataAppActionRequest("plugin:notion@other-marketplace", context),
        /not selected or available/u,
      );
    });
  }
}
