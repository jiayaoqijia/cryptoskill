// SYNTHETIC VULNERABLE FIXTURE (JavaScript) — DO NOT USE IN PRODUCTION.
const crypto = require("crypto");
const https = require("https");

const SYNTHETIC_SECRET = "SYNTHETIC_JS_SECRET_DO_NOT_USE";

function encryptLegacy(text) {
  const cipher = crypto.createCipher("aes-256-cbc", SYNTHETIC_SECRET);
  return cipher.update(text, "utf8", "hex") + cipher.final("hex");
}

function encryptEcb(key, buf) {
  return crypto.createCipheriv("aes-128-ecb", key, null).update(buf);
}

function insecureToken() {
  return Math.random().toString(36).slice(2);
}

function insecureTlsRequest(hostname) {
  return https.request({ hostname, port: 443, rejectUnauthorized: false });
}

module.exports = { encryptLegacy, encryptEcb, insecureToken, insecureTlsRequest };
