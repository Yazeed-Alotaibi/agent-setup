import assert from "node:assert/strict";
import test from "node:test";

import { dataAppActionRequest } from "../src/data-app-actions.js";
import { reportDateMetadata } from "../src/report-date.js";

test("reports reject manual and scheduled dashboard refresh actions", () => {
  assert.throws(() => dataAppActionRequest("refresh", { surface: "report" }), /only for dashboards/u);
  assert.throws(() => dataAppActionRequest("schedule-refresh", { surface: "report" }), /only for dashboards/u);
});

test("report cutoff dates are explicit and preparation dates never imply new evidence", () => {
  const generatedAt = "2026-08-19T17:00:00Z";
  const cutoff = reportDateMetadata({ asOf: "2026-08-18", generatedAt });
  assert.equal(cutoff.label, "As of");
  assert.equal(cutoff.timeZone, "UTC");
  assert.equal(cutoff.value, "2026-08-18");
  for (const asOf of [undefined, "2026-02-30", "2026-08-18T12:00:00Z", "invalid"])
    assert.equal(reportDateMetadata({ asOf, generatedAt }).label, "Prepared");
  assert.equal(reportDateMetadata({ generatedAt: "invalid" }), null);
  assert.equal(reportDateMetadata({}), null);
});
