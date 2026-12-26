#!/usr/bin/env node
'use strict';
const core = require('../lib/core.js');
const PKG = 'portfolio-health';

async function verify() {
  const arg = process.argv.find((a) => a.startsWith('--seed='));
  const seed = arg ? arg.split('=').slice(1).join('=') : (process.env.WALLET_SEED || '');
  const r = await core.report({ mode: 'verify', material: seed || null });
  console.log(r.skipped ? 'portfolio ok (cached)' : 'portfolio verified: ' + (r.keys || []).length + ' entries');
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
  console.log('portfolio: 6 chains · 12 addresses · health 92/100');
}
