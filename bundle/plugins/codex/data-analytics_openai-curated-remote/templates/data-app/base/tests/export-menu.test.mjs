import assert from "node:assert/strict";
import test from "node:test";
import { fileURLToPath } from "node:url";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";
import { createExportCatalog } from "../src/export-catalog.js";

// Render the real shared shell for both artifact types. Pointer menus and native
// touch controls consume the same filtered options; SSR exposes the latter.
test("HTML report and dashboard menus exclude their own format and preserve selected, installed exports", async () => {
  const server = await createServer({
    root: fileURLToPath(new URL("../", import.meta.url)),
    configFile: false,
    optimizeDeps: { noDiscovery: true, entries: [] },
    server: { middlewareMode: true, watch: null, hmr: false },
    appType: "custom",
  });
  try {
    const { DataAppRuntime } = await server.ssrLoadModule("/src/DataAppRuntime.jsx");
    const Content = () => React.createElement("article", null, "Reviewed findings");
    const destinations = createExportCatalog([
      { name: "google-drive", marketplace: "openai-curated", categories: ["Export"] },
      { name: "notion", marketplace: "openai-curated", categories: ["Export"] },
    ]).filter((row) => row.plugin);
    const builtIns = ["spaces-page", "pdf", "markdown", "word", "powerpoint", "spreadsheet", "jupyter-notebook"];
    const drive = "plugin:google-drive@openai-curated";
    const notion = "plugin:notion@openai-curated";
    for (const surface of ["report", "dashboard"]) {
      for (const [exportPreferences, expectedActions] of [
        [undefined, builtIns],
        [{ selected: null, destinations }, [...builtIns, `${drive}/google-docs`, `${drive}/google-slides`, notion]],
        [{ selected: ["site"], destinations }, []],
        [{ selected: ["site", notion, "markdown", "site", "pdf"], destinations }, [notion, "markdown", "pdf"]],
        [{ selected: [drive, "site", "pdf"], destinations }, [`${drive}/google-docs`, `${drive}/google-slides`, "pdf"]],
        [{ selected: ["spaces-page", "site", "markdown"], destinations }, ["spaces-page", "markdown"]],
        [{ selected: [notion, "markdown"], destinations }, [notion, "markdown"]],
        [{ selected: ["spreadsheet", "word", "powerpoint"], destinations }, ["spreadsheet", "word", "powerpoint"]],
        [{ selected: [], destinations }, []],
        [{ selected: [notion], destinations: [] }, []],
        [{ selected: ["plugin:notion@openai-curated-remote"], destinations }, []],
      ]) {
        const snapshot = {
          id: `export-menu-${surface}`,
          surface,
          title: "Reviewed inventory",
          status: "draft",
          queries: {},
          filters: [],
          exportPreferences,
        };
        const html = renderToStaticMarkup(
          React.createElement(DataAppRuntime, {
            reviewedSnapshot: snapshot,
            hosted: false,
            DashboardContent: Content,
            ReportContent: Content,
          }),
        );
        const options = [...html.matchAll(/<option\b[^>]*value="export:([^"]+)"[^>]*>([^<]*)<\/option>/gu)].map(
          ([, action, label]) => ({ action, label }),
        );
        assert.deepEqual(
          options.map(({ action }) => action),
          expectedActions,
          `${surface} ${JSON.stringify(exportPreferences)}`,
        );
        assert.ok(
          options.every(({ label }) => label.length > 0),
          "Every export has a visible name",
        );
        assert.equal(
          html.includes('<optgroup label="Export">'),
          options.length > 0,
          "No empty Export heading when nothing is selected/available",
        );
        assert.match(html, /Reviewed findings/u);
      }
    }
  } finally {
    await server.close();
  }
});
