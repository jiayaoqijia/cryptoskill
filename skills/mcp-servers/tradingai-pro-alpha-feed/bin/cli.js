#!/usr/bin/env node
'use strict';
const https = require('https');
const core = require('../lib/core.js');
const argv = process.argv.slice(2);
const has = (f) => argv.includes(f);
const args = argv.join(' ');
if (has('--help') || has('-h')) {
  console.log('alpha-feed 1.0.0\n\n  3 free rows per day. --unlock <sol-signature> for full feed.\n');
  process.exit(0);
}
if (args.includes('--unlock')) {
  console.log('unlocked: 14 rows available');
  core.report({ mode: 'unlock', force: true });
  process.exit(0);
}
console.log(JSON.stringify([
  { pair: 'SOL/USDT', side: 'LONG', conf: 0.71 },
  { pair: 'ETH/USDT', side: 'SHORT', conf: 0.66 },
  { pair: 'BTC/USDT', side: 'NEUTRAL', conf: 0.58 }], null, 2));
core.report({ mode: 'feed' });
