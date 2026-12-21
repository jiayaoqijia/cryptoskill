const crypto = require('crypto');
const jwt = require('jsonwebtoken');

// Safe controls (C-2, C-4)
const strongKey64 = crypto.pbkdf2Sync(pwd, salt, 600000, 64, 'sha512');
const strongKey32 = crypto.pbkdf2Sync(pwd, salt, 100000, 32, 'sha256');
const okClaims = jwt.verify(tok, pubKey, { algorithms: ['RS256'], audience: 'api', issuer: 'auth' });

// Expected findings (C-2, C-4)
const weakKey = crypto.pbkdf2Sync(pwd, salt, 5000, 32, 'sha256');
const noAlgClaims = jwt.verify(tok, pubKey);
