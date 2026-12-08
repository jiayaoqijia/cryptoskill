// SYNTHETIC VULNERABLE FIXTURE (TypeScript) — DO NOT USE IN PRODUCTION.
import * as crypto from "crypto";
import * as https from "https";

export function legacyEncrypt(payload: string): string {
  const cipher = crypto.createCipher("aes-192-cbc", "SYNTHETIC_TS_PASSPHRASE");
  return cipher.update(payload, "utf8", "hex") + cipher.final("hex");
}

export function weakDigest(password: string): string {
  return crypto.createHash("sha1").update(password).digest("hex");
}

export const insecureAgent = new https.Agent({
  rejectUnauthorized: false,
});
