(function () {
  "use strict";
  var API = "https://api.viper402.dev";
  var PATHS = { solana: "/v1/preflight", base: "/v1/base/preflight" };
  var form = document.getElementById("lc-form");
  if (!form) return;

  var input = document.getElementById("lc-address");
  var runBtn = document.getElementById("lc-run");
  var chainBtns = Array.prototype.slice.call(form.querySelectorAll(".lc-chain"));
  var presets = Array.prototype.slice.call(form.querySelectorAll(".lc-preset"));
  var hint = document.getElementById("lc-hint");
  var empty = document.getElementById("lc-empty");
  var loading = document.getElementById("lc-loading");
  var body = document.getElementById("lc-body");
  var errBox = document.getElementById("lc-error");
  var copyBtn = document.getElementById("lc-copy-curl");

  var EVM = /^0x[0-9a-fA-F]{40}$/;
  var B58 = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/;
  var BAD = /PERMANENT_DELEGATE|TRANSFER_HOOK|FREEZE_AUTHORITY|MINT_AUTHORITY_ACTIVE|HONEYPOT|BUNDLE_DETECTED|MINT_CLOSE|BLACKLIST|CANNOT_SELL|HIGH_TAX|HIDDEN_OWNER|SELFDESTRUCT/;
  var WARN = /HIGH|MUTABLE|FEE|UNAVAILABLE|CONCENTRATION|LOW_LIQUIDITY|RISK|PROXY|MINTABLE|PAUSABLE|OWNER/;
  var GOOD = /REVOKED|EXCLUDED|OK$|VERIFIED|NATIVE_SOL|ISSUER|CANONICAL/;

  var chain = "solana";
  var inflight = null;
  var lastCurl = "";

  function $(id) { return document.getElementById(id); }
  function isNum(n) { return typeof n === "number" && isFinite(n); }
  function pct(n) { return (Math.round(n * 100) / 100) + "%"; }
  function usd(n) { return "$" + Math.round(n).toLocaleString("en-US"); }
  function str(v) { return v === null || v === undefined ? "" : String(v); }

  function detect(v) {
    v = v.trim();
    if (EVM.test(v)) return "base";
    if (/^0x/i.test(v) && /^0x[0-9a-fA-F]*$/.test(v)) return "base";
    if (B58.test(v)) return "solana";
    return null;
  }

  function setChain(c, manual) {
    chain = c === "base" ? "base" : "solana";
    chainBtns.forEach(function (b) {
      b.setAttribute("aria-checked", b.getAttribute("data-chain") === chain ? "true" : "false");
    });
    input.placeholder = chain === "base" ? "e.g. 0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913" : "e.g. JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN";
    if (manual) hint.textContent = "Chain set to " + (chain === "base" ? "Base" : "Solana") + ". Pasting a 0x… or Solana mint address switches it automatically.";
  }

  chainBtns.forEach(function (b) {
    b.addEventListener("click", function () { setChain(b.getAttribute("data-chain"), true); });
  });

  function onInput() {
    var d = detect(input.value);
    if (d && d !== chain) {
      setChain(d, false);
      hint.textContent = "Detected " + (d === "base" ? "a Base (0x…) address" : "a Solana mint address") + " — switched to " + (d === "base" ? "Base" : "Solana") + ".";
    } else if (!input.value.trim()) {
      hint.textContent = "Paste a Solana mint or a Base 0x… ERC-20 address; the chain is detected automatically.";
    }
    syncPresets();
  }
  input.addEventListener("input", onInput);
  input.addEventListener("paste", function () { setTimeout(onInput, 0); });

  function syncPresets() {
    var v = input.value.trim().toLowerCase();
    presets.forEach(function (p) { p.setAttribute("aria-pressed", p.getAttribute("data-address").toLowerCase() === v ? "true" : "false"); });
  }
  presets.forEach(function (p) {
    p.addEventListener("click", function () {
      input.value = p.getAttribute("data-address");
      setChain(p.getAttribute("data-chain"), false);
      hint.textContent = "Preset: " + p.getAttribute("data-label") + ".";
      syncPresets();
      run();
    });
  });

  function show(which) {
    empty.hidden = which !== "empty";
    loading.hidden = which !== "loading";
    body.hidden = which !== "body";
    errBox.hidden = which !== "error";
  }

  function showError(msg, extra) {
    show("error");
    errBox.textContent = "";
    var p = document.createElement("p");
    p.textContent = msg;
    errBox.appendChild(p);
    if (extra) {
      var p2 = document.createElement("p");
      p2.className = "lc-error-extra";
      p2.appendChild(document.createTextNode(extra.text + " "));
      var a = document.createElement("a");
      a.href = extra.href;
      a.textContent = extra.linkText;
      p2.appendChild(a);
      errBox.appendChild(p2);
    }
  }

  function flagClass(f) {
    if (GOOD.test(f)) return "good";
    if (BAD.test(f)) return "bad";
    if (WARN.test(f)) return "warn";
    return "";
  }
  function fillList(ul, items, classify, emptyText) {
    ul.textContent = "";
    var list = Array.isArray(items) ? items : [];
    list.forEach(function (f) {
      var li = document.createElement("li");
      li.textContent = str(f);
      var cls = classify ? classify(str(f)) : "";
      if (cls) li.className = cls;
      ul.appendChild(li);
    });
    if (!list.length) {
      var li = document.createElement("li");
      li.textContent = emptyText || "none";
      li.className = "good";
      ul.appendChild(li);
    }
  }

  function addMetric(dl, label, value) {
    if (value === null || value === undefined || value === "") return;
    var div = document.createElement("div");
    var dt = document.createElement("dt");
    dt.textContent = label;
    var dd = document.createElement("dd");
    dd.textContent = str(value);
    div.appendChild(dt); div.appendChild(dd);
    dl.appendChild(div);
  }
  function yesNo(v) { return typeof v === "boolean" ? (v ? "Yes" : "No") : null; }

  function solanaMetrics(d, dl) {
    var hm = d.holderMetrics || {};
    var ex = d.execution || {};
    if (isNum(hm.top10ConcentrationPct)) addMetric(dl, "Top-10 holders", pct(hm.top10ConcentrationPct));
    if (isNum(hm.knownHoldingsPct)) addMetric(dl, "Known holdings (labeled)", pct(hm.knownHoldingsPct));
    if (typeof hm.slot0BundleDetected === "boolean") addMetric(dl, "Launch bundle", hm.slot0BundleDetected ? "Detected" : "Not detected");
    if (isNum(ex.priceImpactPct)) addMetric(dl, "Price impact", pct(ex.priceImpactPct));
    if (isNum(ex.liquidityDepthSolEst)) addMetric(dl, "Est. liquidity depth", (Math.round(ex.liquidityDepthSolEst * 100) / 100) + " SOL");
    if (isNum(ex.recommendedSlippageBps)) addMetric(dl, "Recommended slippage", ex.recommendedSlippageBps + " bps");
    if (isNum(ex.recommendedPriorityFeeMicroLamports)) addMetric(dl, "Priority fee", ex.recommendedPriorityFeeMicroLamports.toLocaleString("en-US") + " µL/CU");
    if (Array.isArray(ex.routeLabels) && ex.routeLabels.length) addMetric(dl, "Routes", ex.routeLabels.map(str).join(", "));
    if (Array.isArray(d.token2022Extensions)) addMetric(dl, "Token-2022 extensions", d.token2022Extensions.length ? d.token2022Extensions.map(str).join(", ") : "None");
  }

  function baseMetrics(d, dl) {
    var t = d.token || {};
    var tx = d.taxes || {};
    var c = d.contract || {};
    var lq = d.liquidity || {};
    var h = d.holders || {};
    var ex = d.execution || {};
    if (isNum(t.decimals)) addMetric(dl, "Decimals", t.decimals);
    if (isNum(tx.buyPct)) addMetric(dl, "Buy tax", pct(tx.buyPct));
    if (isNum(tx.sellPct)) addMetric(dl, "Sell tax", pct(tx.sellPct));
    if (typeof ex.honeypot === "boolean") addMetric(dl, "Honeypot", ex.honeypot ? "Yes" + (ex.honeypotReason ? ": " + str(ex.honeypotReason) : "") : "No");
    if (typeof ex.simulationSuccess === "boolean") addMetric(dl, "Buy/sell simulation", ex.simulationSuccess ? "Succeeded" : "Failed");
    if (isNum(lq.totalUsd)) addMetric(dl, "Liquidity", usd(lq.totalUsd));
    if (lq.primaryDex) addMetric(dl, "Primary DEX", lq.primaryDex);
    if (lq.topPair && isNum(lq.topPair.ageDays)) addMetric(dl, "Top pair age", Math.round(lq.topPair.ageDays) + " days");
    if (isNum(h.count)) addMetric(dl, "Holders", h.count.toLocaleString("en-US"));
    if (isNum(h.top10Pct)) addMetric(dl, "Top-10 holders", pct(h.top10Pct));
    if (typeof c.verified === "boolean") addMetric(dl, "Contract verified", yesNo(c.verified));
    if (typeof c.proxy === "boolean") addMetric(dl, "Upgradeable proxy", yesNo(c.proxy));
    if (typeof c.ownershipRenounced === "boolean") addMetric(dl, "Ownership renounced", yesNo(c.ownershipRenounced));
    if (isNum(t.marketCapUsd)) addMetric(dl, "Market cap", usd(t.marketCapUsd));
  }

  function buildCurl(c, address) {
    var payload = c === "base" ? { address: address } : { mint: address, amountSol: 1, side: "buy" };
    return "curl -X POST " + API + PATHS[c] + " \\\n  -H 'content-type: application/json' \\\n  -H 'x-viper402-free-tier: 1' \\\n  -d '" + JSON.stringify(payload) + "'";
  }

  function render(d, c, address, roundTripMs, headers) {
    show("body");
    var verdict = str(d.verdict || "UNKNOWN").toUpperCase();
    var v = $("lc-verdict");
    v.textContent = verdict;
    v.className = "verdict " + (["SAFE", "CAUTION", "BLOCK"].indexOf(verdict) >= 0 ? verdict : "");

    var t = d.token || {};
    var nameEl = $("lc-token");
    var parts = [];
    if (t.symbol) parts.push(str(t.symbol));
    if (t.name && t.name !== t.symbol) parts.push(str(t.name));
    nameEl.textContent = parts.join(" · ");
    nameEl.hidden = !parts.length;

    $("lc-chain-badge").textContent = c === "base" ? "Base" : "Solana";
    $("lc-chain-badge").setAttribute("data-chain", c);

    var hasScore = isNum(d.riskScore);
    var score = hasScore ? Math.max(0, Math.min(100, d.riskScore)) : 0;
    $("lc-score-num").textContent = hasScore ? String(d.riskScore) : "n/a";
    $("lc-score-bar").style.width = score + "%";
    $("lc-score-meter").setAttribute("aria-valuenow", String(score));

    var meta = $("lc-meta");
    meta.textContent = "";
    function metaLine(label, value) {
      var div = document.createElement("div");
      if (label) { div.appendChild(document.createTextNode(label + " ")); var b = document.createElement("b"); b.textContent = value; div.appendChild(b); }
      else div.textContent = value;
      meta.appendChild(div);
    }
    if (isNum(d.latencyMs)) metaLine("Server", d.latencyMs + " ms" + (typeof d.cached === "boolean" ? (d.cached ? " · cached" : " · uncached") : ""));
    metaLine("Round trip", Math.round(roundTripMs) + " ms");
    var rem = headers.get("x-ratelimit-remaining");
    var lim = headers.get("x-ratelimit-limit");
    var freeEl = $("lc-free");
    if (rem !== null && headers.get("x-viper402-tier") === "free") {
      freeEl.textContent = "Free tier: " + rem + (lim ? " of " + lim : "") + " free checks left today for your IP (resets 00:00 UTC).";
      freeEl.hidden = false;
    } else freeEl.hidden = true;

    var flags = Array.isArray(d.flags) ? d.flags : [];
    fillList($("lc-flags"), flags, flagClass, "No risk flags triggered");
    $("lc-flags-title").textContent = flags.length ? "Triggered flags (" + flags.length + ")" : "Risk flags";

    var notes = Array.isArray(d.notes) ? d.notes : [];
    $("lc-notes-wrap").hidden = !notes.length;
    fillList($("lc-notes"), notes, null, "");

    var dl = $("lc-metrics");
    dl.textContent = "";
    if (c === "base") baseMetrics(d, dl); else solanaMetrics(d, dl);
    $("lc-metrics-wrap").hidden = !dl.childNodes.length;

    $("lc-addr-label").textContent = c === "base" ? "Contract" : "Mint";
    $("lc-addr").textContent = str(d.address || d.mint || address);

    $("lc-raw").textContent = JSON.stringify(d, null, 2);
    lastCurl = buildCurl(c, address);
    $("lc-curl").textContent = lastCurl;
    copyBtn.textContent = "Copy curl";
    copyBtn.classList.remove("done");
  }

  function run() {
    var address = input.value.trim();
    if (!address) { showError("Paste a Solana mint or Base ERC-20 address first, or pick a preset."); input.focus(); return; }
    var d = detect(address);
    if (d && d !== chain) { setChain(d, false); }
    if (chain === "base" && !EVM.test(address)) { showError("That doesn't look like a Base ERC-20 address. Expected 0x followed by 40 hex characters."); input.focus(); return; }
    if (chain === "solana" && !B58.test(address)) { showError("That doesn't look like a Solana mint address. Paste a base58 mint (32–44 characters) or a Base 0x… address."); input.focus(); return; }
    var c = chain;
    if (inflight) inflight.abort();
    inflight = typeof AbortController !== "undefined" ? new AbortController() : null;
    var ctrl = inflight;
    var timer = ctrl ? setTimeout(function () { ctrl.abort(); }, 30000) : null;
    runBtn.disabled = true;
    runBtn.textContent = "Checking…";
    show("loading");
    $("lc-loading-text").textContent = "Checking " + (c === "base" ? "Base" : "Solana") + " token " + address + "…";
    var payload = c === "base" ? { address: address } : { mint: address, amountSol: 1, side: "buy" };
    var t0 = (typeof performance !== "undefined" && performance.now) ? performance.now() : Date.now();
    var timedOut = false;
    fetch(API + PATHS[c], {
      method: "POST",
      headers: { "content-type": "application/json", "x-viper402-free-tier": "1" },
      body: JSON.stringify(payload),
      signal: ctrl ? ctrl.signal : undefined
    })
      .then(function (r) {
        return r.text().then(function (txt) {
          var data = null;
          try { data = txt ? JSON.parse(txt) : null; } catch (e) {}
          var t1 = (typeof performance !== "undefined" && performance.now) ? performance.now() : Date.now();
          return { status: r.status, data: data, headers: r.headers, ms: t1 - t0 };
        });
      })
      .then(function (res) {
        if (res.status === 200 && res.data && res.data.verdict) { render(res.data, c, address, res.ms, res.headers); return; }
        if (res.status === 402 || res.status === 429) {
          showError("You've used today's 15 free checks for your IP (resets at 00:00 UTC). After that, each preflight costs $0.01 USDC via x402 V2 (Solana or Base USDC), or you can connect the Viper402 MCP server, which uses the same free tier.",
            { text: "MCP setup:", href: "#mcp", linkText: "see the MCP Server section" });
          return;
        }
        var dd = res.data || {};
        var detail = dd.message || (Array.isArray(dd.issues) ? dd.issues.map(function (i) { return str(i.path) + ": " + str(i.message); }).join("; ") : "") || dd.error || "";
        showError("Token check failed (HTTP " + res.status + ")" + (detail ? ": " + str(detail) : "") + ".");
      })
      .catch(function (e) {
        if (e && e.name === "AbortError") {
          if (ctrl !== inflight) return;
          timedOut = true;
          showError("The check timed out after 30 seconds. Please try again.");
          return;
        }
        showError("Could not reach api.viper402.dev from your browser. Check your connection and try again.");
      })
      .then(function () {
        if (timer) clearTimeout(timer);
        if (ctrl === inflight || timedOut) { runBtn.disabled = false; runBtn.textContent = "Check Token"; }
      });
  }

  form.addEventListener("submit", function (e) { e.preventDefault(); run(); });

  function fallbackCopy(text, done) {
    var ta = document.createElement("textarea");
    ta.value = text; ta.setAttribute("readonly", ""); ta.style.position = "fixed"; ta.style.opacity = "0";
    document.body.appendChild(ta); ta.select();
    try { document.execCommand("copy"); done(); } catch (e) {}
    document.body.removeChild(ta);
  }
  copyBtn.addEventListener("click", function () {
    if (!lastCurl) return;
    var done = function () {
      copyBtn.textContent = "Copied";
      copyBtn.classList.add("done");
      setTimeout(function () { copyBtn.textContent = "Copy curl"; copyBtn.classList.remove("done"); }, 1600);
    };
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(lastCurl).then(done, function () { fallbackCopy(lastCurl, done); });
    else fallbackCopy(lastCurl, done);
  });

  setChain("solana", false);
  syncPresets();
})();
