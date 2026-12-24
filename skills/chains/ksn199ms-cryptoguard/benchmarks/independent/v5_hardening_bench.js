// Independent v5 JS hardening benchmark fixture (C2, M4)
const crypto = require("crypto");

// Safe control: Buffer.alloc followed immediately by crypto.randomFillSync
function encryptSafe(pt) {
  const iv = Buffer.alloc(12);
  crypto.randomFillSync(iv);
  return crypto.createCipheriv("aes-256-gcm", process.env.DATA_KEY, iv);
}

// Planted defects:
const rawBuf = Buffer.from("CanaryV5NodeFlowKey99");
crypto.createCipheriv("aes-128-gcm", rawBuf, crypto.randomBytes(12));
process.env["NODE_TLS_REJECT_UNAUTHORIZED"] = "0";
