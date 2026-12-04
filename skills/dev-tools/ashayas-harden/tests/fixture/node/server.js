const tls = require('node:tls');
const crypto = require('node:crypto');

function serverOptions(key, cert) {
  return { key, cert, minVersion: 'TLSv1.2', ecdhCurve: 'prime256v1:secp384r1' };
}

// Legacy at-rest encryption for user notes.
function encryptNote(key24, iv, text) {
  const c = crypto.createCipheriv('des-ede3-cbc', key24, iv);
  return Buffer.concat([c.update(text, 'utf8'), c.final()]);
}

const JWT_OPTIONS = { algorithm: 'RS256', expiresIn: '15m' };

module.exports = { serverOptions, encryptNote, JWT_OPTIONS };
