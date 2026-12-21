/**
 * Official zero-dependency JavaScript/TypeScript ESM client for Thamara Risk Oracle.
 * Download once: curl -fsSLO https://thamara.onrender.com/sdk/thamara.mjs
 */
export class ThamaraPaymentRequired extends Error {
  constructor(message, paymentInfo) {
    super(message);
    this.name = "ThamaraPaymentRequired";
    this.paymentInfo = paymentInfo || {};
  }
}

export class ThamaraClient {
  constructor({ apiKey = null, baseUrl = "https://thamara.onrender.com", on402 = null } = {}) {
    this.baseUrl = baseUrl.replace(/\/+$/, "");
    this.apiKey = apiKey;
    this.on402 = on402;
  }

  async _req(method, path, body = null, auth = true) {
    const headers = {};
    if (body !== null) headers["content-type"] = "application/json";
    if (auth && this.apiKey) headers["Authorization"] = `Bearer ${this.apiKey}`;
    const res = await fetch(this.baseUrl + path, {
      method,
      headers,
      body: body !== null ? JSON.stringify(body) : undefined,
    });
    const data = await res.json().catch(() => ({}));
    if (res.status === 402) {
      let info = {};
      try { info = JSON.parse(res.headers.get("x-payment-info") || "{}"); } catch {}
      if (this.on402) {
        const nextKey = await this.on402(info, this);
        if (nextKey) {
          this.apiKey = nextKey;
          return this._req(method, path, body, auth);
        }
      }
      throw new ThamaraPaymentRequired(data.detail || "HTTP 402 Payment Required", info);
    }
    if (!res.ok) throw new Error(`HTTP ${res.status}: ${data.detail || JSON.stringify(data)}`);
    return data;
  }

  async mintTrial() {
    const out = await this._req("POST", "/v1/billing/trial", null, false);
    this.apiKey = out.api_key;
    return out;
  }

  usage() { return this._req("GET", "/v1/usage", null, true); }

  paymentTx(chain = "base", usdc = 5) {
    const q = new URLSearchParams({ chain, usdc: String(usdc) });
    return this._req("GET", `/v1/billing/payment-request?${q}`, null, false);
  }

  async claim(chain, txHash, apiKey = null) {
    const body = { chain, tx_hash: txHash };
    if (apiKey || this.apiKey) body.api_key = apiKey || this.apiKey;
    const out = await this._req("POST", "/v1/billing/claim", body, false);
    this.apiKey = out.api_key;
    return out;
  }

  async rollKey(graceSeconds = 0) {
    const out = await this._req("POST", "/v1/keys/roll", { grace_seconds: graceSeconds }, true);
    this.apiKey = out.new_api_key;
    return out;
  }

  revokeKey() { return this._req("POST", "/v1/keys/revoke", null, true); }
  subscriptionStatus() { return this._req("GET", "/v1/billing/subscriptions/status", null, true); }
  cancelSubscription(revokeTxHash = null) {
    return this._req("POST", "/v1/billing/subscriptions/cancel", revokeTxHash ? { revoke_tx_hash: revokeTxHash } : {}, true);
  }

  forecast(symbol, closes, kind = "spot1h", volumes = null) {
    const body = { symbol, kind, closes };
    if (volumes !== null) body.volumes = volumes;
    return this._req("POST", "/v1/risk/forecast", body, true);
  }

  portfolio(assets, { ddThrottle = 0.22, ddStrength = 1.5, maxWeight = 0.35, band = 0 } = {}) {
    return this._req("POST", "/v1/risk/portfolio", {
      assets,
      dd_throttle: ddThrottle,
      dd_strength: ddStrength,
      max_weight: maxWeight,
      band,
    }, true);
  }
}
