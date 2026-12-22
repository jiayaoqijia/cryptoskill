const crypto = require('crypto');
const bcrypt = require('bcrypt');

// Safe negative controls (V4-M6)
const strongMac = crypto.createHmac('sha256', 'this_is_a_sufficiently_long_synthetic_hmac_key_32bytes');
bcrypt.hash(userPwd, 12, (err, hash) => hash);

// Expected findings (V4-H1, V4-M6)
const weakMac = crypto.createHmac('sha256', 'tiny_hmac_key');
bcrypt.hash(userPwd, 4, (err, hash) => hash);
const pair = [crypto.createCipheriv('aes-128-ecb', key, null), crypto.createCipheriv('aes-192-ecb', key, null)];
