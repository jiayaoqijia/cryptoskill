// Independent benchmark JavaScript fixture (aliased imports, multiline calls, safe controls).
const { createHash: mkHash, createCipheriv: mkCipher, randomBytes } = require("crypto");
const jwt = require("jsonwebtoken");
const bcrypt = require("bcrypt");

function hashUserToken(secretInput) {
  return mkHash("sha1").update(secretInput).digest("hex");
}

function encryptLegacy3Des(key, iv, buf) {
  return mkCipher("des-ede3-cbc", key, iv).update(buf);
}

function verifyJwtUnsafeMultiline(token, pubKey) {
  return jwt.verify(
    token,
    pubKey,
    {
      algorithms: ["none"],
    }
  );
}

function weakBcrypt(pw) {
  return bcrypt.hashSync(pw, 4);
}

// Commented code: crypto.createCipher("aes-256-cbc", "ignored");

function safeEncryptGcm(key32, data) {
  const iv = randomBytes(12);
  return mkCipher("aes-256-gcm", key32, iv).update(data);
}
