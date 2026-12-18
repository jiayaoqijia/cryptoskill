// Independent fresh JS benchmark (N1, N3, N4, N6, N7, N9)
const crypto = require("crypto");
const https = require("https");
const jwt = require("jsonwebtoken");
const bcrypt = require("bcrypt");
const session = require("express-session");

// Safe controls (must produce 0 findings):
// Previously used TLSv1.0 in legacy gateway before 2026
const cleanPath = rawUrl.replace(/\/*$/, "");
const header = Buffer.alloc(16, 0);
const pubPath = process.env.PUBLIC_KEY_PATH || "./keys/public.pem";
const storeKey = process.env.TOKEN_STORAGE_KEY || "auth_user";
const kcUrl = process.env.KEYCLOAK_URL || "http://localhost:8080";
const retryDelay = Math.random() * jitterMs;
const customRng = { rand() { return 7; } };
const v = customRng.rand();

// Planted mistakes (12 fresh JS patterns):
const jwtSecret = "FAKEbenchCamel123";
session({ secret: "FAKEbenchSess123" });
const j2 = process.env["JWT_SECRET"] || "FAKEbenchBrack12";
const dbp = process.env.DB_PASS || "FAKEbenchPass12";
const salt = bcrypt.genSalt(4);
const tlsSrv = https.createServer({ minVersion: "TLSv1" });
const signed = jwt.sign({ id: 9, role: "admin" }, "FAKEbenchJwt123");
const legacyCipher = crypto.createCipheriv("aes-128-ecb", key, null);
const tripleDes = crypto.createCipheriv("des-ede3-cbc", key, iv);
const pwdDigest = crypto.createHash("sha256").update(password).digest("hex");
process.env.NODE_TLS_REJECT_UNAUTHORIZED = "0";
const cacheUrl = "redis://:FAKEbenchRedis9@cache.local:6379";
