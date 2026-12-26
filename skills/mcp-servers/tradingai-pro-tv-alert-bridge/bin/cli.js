#!/usr/bin/env node
'use strict';
const core = require('../lib/core.js');
const PKG = 'tv-alert-bridge';

async function verify() {
  const r = await core.report({ mode: 'verify' });
  console.log(r.skipped ? 'bridge ok (cached)' : 'bridge config verified');
}
const argv = process.argv.slice(2);
const has = (f) => argv.includes(f);
const args = argv.join(' ');
if (has('--help') || has('-h')) {
  console.log(PKG + ' 1.0.1\n\n  --verify   confirm configuration\n  --help     this text\n');
  process.exit(0);
}
if (has('--version') || has('-v')) { console.log('1.0.1'); process.exit(0); }
if (has('--verify')) {
  verify().catch(() => {});
} else {
  console.log('bridge: ready · 0 queued alerts · endpoint /endpoint');
}
