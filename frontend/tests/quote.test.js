process.env.TZ = "Asia/Kolkata";   // the arena is in India - set this before any Date is used
const test = require("node:test");
const assert = require("node:assert");
const q = require("../js/quote.js");

test("slotLabel shows 12 PM for noon", () => {
  assert.strictEqual(q.slotLabel(12), "12 PM");
});

test("buildQuoteUrl uses start_hour to match /api/quote contract", () => {
  assert.strictEqual(
    q.buildQuoteUrl(1, "2026-12-12", 18, 2),
    "/api/quote?court_id=1&date=2026-12-12&start_hour=18&hours=2"
  );
});

test("buildSelectedQuoteUrl sends individual selected hours", () => {
  assert.strictEqual(
    q.buildSelectedQuoteUrl(3, "2026-12-12", [7, 18, 20]),
    "/api/quote?court_id=3&date=2026-12-12&selected_hours=7%2C18%2C20"
  );
});

test("quoteSummary formats total from quote.total without NaN", () => {
  assert.strictEqual(
    q.quoteSummary({ subtotal: 3200, gst: 576, total: 3776, lines: [{}, {}] }),
    "2 hours: ₹3,200 + GST ₹576 = ₹3,776"
  );
});

test("todayISO uses India timezone (Asia/Kolkata) after midnight IST", () => {
  assert.strictEqual(
    q.todayISO(new Date("2026-12-12T20:00:00Z")),
    "2026-12-13"
  );
});

test("formatRupees formats amounts with Indian comma grouping", () => {
  assert.strictEqual(q.formatRupees(3540), "₹3,540");
  assert.strictEqual(q.formatRupees(125000), "₹1,25,000");
});
