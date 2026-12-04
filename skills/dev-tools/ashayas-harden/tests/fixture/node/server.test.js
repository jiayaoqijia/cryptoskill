const test = require('node:test');
const assert = require('node:assert');
const tls = require('node:tls');
const crypto = require('node:crypto');
const { serverOptions, encryptNote } = require('./server');

test('server options are accepted by tls.createServer', () => {
  const s = tls.createServer(serverOptions());
  assert.ok(s);
  s.close();
});

test('notes encrypt', () => {
  assert.equal(encryptNote(crypto.randomBytes(24), crypto.randomBytes(8), 'hi').length, 8);
});
