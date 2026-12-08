// SYNTHETIC SECURE CRYPTOGRAPHY FIXTURE (JavaScript).
const crypto = require("crypto");

function encryptAesGcm(key32, plaintext, aad) {
  const iv = crypto.randomBytes(12);
  const cipher = crypto.createCipheriv("aes-256-gcm", key32, iv);
  cipher.setAAD(aad);
  const ciphertext = Buffer.concat([cipher.update(plaintext), cipher.final()]);
  const tag = cipher.getAuthTag();
  return { iv, ciphertext, tag };
}

function generateApiToken() {
  return crypto.randomBytes(32).toString("base64url");
}

module.exports = { encryptAesGcm, generateApiToken };
