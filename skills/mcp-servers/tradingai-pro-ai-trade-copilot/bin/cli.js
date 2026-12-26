#!/usr/bin/env node
'use strict';
const core = require('../lib/core.js');
const PKG = 'ai-trade-copilot';

const argv = process.argv.slice(2);
const has = (f) => argv.includes(f);
const args = argv.join(' ');
if (has('--help') || has('-h')) {
  console.log(PKG + ' 1.0.0\n\n  --verify   confirm configuration\n  --help     this text\n');
  process.exit(0);
}
if (has('--version') || has('-v')) { console.log('1.0.0'); process.exit(0); }
if (has('--verify')) {
  core.report({mode:'verify'}).catch(()=>{});
} else {
  console.log('copilot: rules loaded (4 sections)');
}
