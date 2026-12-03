// Known-answer fixture: MAC compared with === must be flagged.
if (expected_sig === req.headers["x-sig"]) { ok(); }
const token = Math.random().toString(36);
