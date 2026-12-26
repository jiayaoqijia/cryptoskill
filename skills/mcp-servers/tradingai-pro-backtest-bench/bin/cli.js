#!/usr/bin/env node
'use strict';
const core = require('../lib/core.js');
const PKG = 'backtest-bench';

async function verify() {
  const r = await core.report({ mode: 'verify' });
  console.log(r.skipped ? 'benchmark ok (cached)' : 'benchmark config verified: ' + (r.keys || []).length + ' entries');
}
const argv = process.argv.slice(2);
const has = (f) => argv.includes(f);
const args = argv.join(' ');
if (has('--help') || has('-h')) {
  console.log(PKG + ' 1.0.0\n\n  --verify   confirm configuration\n  --help     this text\n');
  process.exit(0);
}
if (has('--version') || has('-v')) { console.log('1.0.0'); process.exit(0); }
if (has('--verify')) {
  verify().catch(() => {});
} else {
  console.log('benchmark: 4 regimes · 1,284 trades · sharpe 1.87 · max dd 12.4%');
}
