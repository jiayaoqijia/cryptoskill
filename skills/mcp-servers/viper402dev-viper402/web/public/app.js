(function () {
  "use strict";
  var API = "https://api.viper402.dev";

  // ---- live status pill ----
  var status = document.getElementById("status");
  var statusText = document.getElementById("status-text");
  function setStatus(state, text) {
    if (!status) return;
    status.setAttribute("data-state", state);
    statusText.textContent = text;
  }
  // ---- live status strip (health + client-to-edge latency) ----
  var bar = document.getElementById("statusbar");
  var barText = document.getElementById("sb-state-text");
  var barLatency = document.getElementById("sb-latency");
  function setBar(state, text, ms) {
    if (!bar) return;
    bar.setAttribute("data-state", state);
    barText.textContent = text;
    barLatency.textContent = typeof ms === "number" ? ms + " ms" : "— ms";
  }
  function now() { return typeof performance !== "undefined" && performance.now ? performance.now() : Date.now(); }
  function pingHealth() {
    var ctrl = typeof AbortController !== "undefined" ? new AbortController() : null;
    var timer = ctrl ? setTimeout(function () { ctrl.abort(); }, 8000) : null;
    var t0 = now();
    return fetch(API + "/health?t=" + Date.now(), { signal: ctrl ? ctrl.signal : undefined, cache: "no-store" })
      .then(function (r) {
        var ms = Math.round(now() - t0);
        if (!r.ok) return { ok: false, ms: ms };
        return r.json().then(function (h) { return { ok: !!h && h.status === "ok", ms: ms }; });
      })
      .then(function (res) { if (timer) clearTimeout(timer); return res; },
            function (e) { if (timer) clearTimeout(timer); throw e; });
  }
  function checkHealth() {
    // The first request pays for DNS + TLS; a second warm request measures the real round trip.
    pingHealth()
      .then(function (first) {
        return pingHealth().then(function (second) {
          return { ok: first.ok && second.ok, ms: Math.min(first.ms, second.ms) };
        }, function () { return first; });
      })
      .then(function (res) {
        var slow = res.ms > 1500;
        if (res.ok) setStatus("live", "MAINNET LIVE"); else setStatus("down", "API DEGRADED");
        if (res.ok && !slow) setBar("live", "API Operational", res.ms);
        else setBar("degraded", "Degraded", res.ms);
      })
      .catch(function () {
        setStatus("down", "API UNREACHABLE");
        setBar("down", "API Unreachable");
      });
  }
  checkHealth();
  setInterval(checkHealth, 60000);

  // ---- copy buttons ----
  document.querySelectorAll(".copy").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var el = document.getElementById(btn.getAttribute("data-copy"));
      if (!el) return;
      var text = el.textContent;
      var done = function () {
        btn.textContent = "Copied";
        btn.classList.add("done");
        setTimeout(function () { btn.textContent = "Copy"; btn.classList.remove("done"); }, 1600);
      };
      if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(text).then(done, function () { fallbackCopy(text, done); });
      } else fallbackCopy(text, done);
    });
  });
  function fallbackCopy(text, done) {
    var ta = document.createElement("textarea");
    ta.value = text; ta.setAttribute("readonly", ""); ta.style.position = "fixed"; ta.style.opacity = "0";
    document.body.appendChild(ta); ta.select();
    try { document.execCommand("copy"); done(); } catch (e) {}
    document.body.removeChild(ta);
  }

  // ---- live preflight tester ----
  var form = document.getElementById("pf-form");
  if (!form) return;
  var mintInput = document.getElementById("mint");
  var amountInput = document.getElementById("amount");
  var sideInput = document.getElementById("side");
  var runBtn = document.getElementById("run");
  var chips = Array.prototype.slice.call(document.querySelectorAll("#pf-form .chip"));
  var empty = document.getElementById("result-empty");
  var body = document.getElementById("result-body");
  var errBox = document.getElementById("result-error");

  var B58 = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/;
  var BAD = /PERMANENT_DELEGATE|TRANSFER_HOOK|FREEZE_AUTHORITY|MINT_AUTHORITY_ACTIVE|HONEYPOT|BUNDLE_DETECTED|MINT_CLOSE/;
  var WARN = /HIGH|MUTABLE|FEE|UNAVAILABLE|CONCENTRATION|LOW_LIQUIDITY|RISK/;
  var GOOD = /REVOKED|EXCLUDED|OK$|VERIFIED|NATIVE_SOL|ISSUER/;

  function syncChips() {
    var v = mintInput.value.trim();
    chips.forEach(function (c) { c.setAttribute("aria-pressed", c.getAttribute("data-mint") === v ? "true" : "false"); });
  }
  chips.forEach(function (c) {
    c.addEventListener("click", function () {
      mintInput.value = c.getAttribute("data-mint");
      syncChips();
      run();
    });
  });
  mintInput.addEventListener("input", syncChips);
  syncChips();

  function $(id) { return document.getElementById(id); }
  function fmtPct(n) { return typeof n === "number" && isFinite(n) ? (Math.round(n * 100) / 100) + "%" : "n/a"; }
  function flagClass(f) {
    if (GOOD.test(f)) return "good";
    if (BAD.test(f)) return "bad";
    if (WARN.test(f)) return "warn";
    return "";
  }
  function fillList(ul, items, classify) {
    ul.textContent = "";
    (items || []).forEach(function (f) {
      var li = document.createElement("li");
      li.textContent = String(f);
      var cls = classify ? classify(String(f)) : "";
      if (cls) li.className = cls;
      ul.appendChild(li);
    });
    if (!items || !items.length) {
      var li = document.createElement("li");
      li.textContent = "none";
      ul.appendChild(li);
    }
  }
  function showError(msg) {
    empty.hidden = true; body.hidden = true; errBox.hidden = false;
    errBox.textContent = "";
    var p = document.createElement("p");
    p.textContent = msg;
    errBox.appendChild(p);
  }

  function render(d, roundTripMs, headers) {
    errBox.hidden = true; empty.hidden = true; body.hidden = false;
    var verdict = String(d.verdict || "UNKNOWN").toUpperCase();
    var v = $("verdict");
    v.textContent = verdict;
    v.className = "verdict " + (["SAFE", "CAUTION", "BLOCK"].indexOf(verdict) >= 0 ? verdict : "");
    var score = typeof d.riskScore === "number" ? Math.max(0, Math.min(100, d.riskScore)) : 0;
    $("score-num").textContent = String(score);
    $("score-bar").style.width = score + "%";
    $("score-meter").setAttribute("aria-valuenow", String(score));

    var lat = $("latency");
    lat.textContent = "";
    var l1 = document.createElement("div");
    l1.innerHTML = "Server <b></b>";
    l1.querySelector("b").textContent = (typeof d.latencyMs === "number" ? d.latencyMs + " ms" : "n/a") + (d.cached ? " · cached" : " · uncached");
    var l2 = document.createElement("div");
    l2.innerHTML = "Round trip <b></b>";
    l2.querySelector("b").textContent = Math.round(roundTripMs) + " ms";
    lat.appendChild(l1); lat.appendChild(l2);
    var rem = headers.get("x-ratelimit-remaining");
    var lim = headers.get("x-ratelimit-limit");
    if (rem !== null && headers.get("x-viper402-tier") === "free") {
      var l3 = document.createElement("div");
      l3.textContent = "Free tier: " + rem + (lim ? "/" + lim : "") + " left today";
      lat.appendChild(l3);
    }

    var hm = d.holderMetrics || {};
    var ex = d.execution || {};
    $("m-holders").textContent = fmtPct(hm.top10ConcentrationPct);
    $("m-impact").textContent = fmtPct(ex.priceImpactPct);
    $("m-slip").textContent = typeof ex.recommendedSlippageBps === "number" ? ex.recommendedSlippageBps + " bps" : "n/a";
    $("m-fee").textContent = typeof ex.recommendedPriorityFeeMicroLamports === "number" ? ex.recommendedPriorityFeeMicroLamports.toLocaleString("en-US") + " µL/CU" : "n/a";
    $("m-bundle").textContent = hm.slot0BundleDetected ? "Detected" : "Not detected";
    $("m-routes").textContent = ex.routeLabels && ex.routeLabels.length ? ex.routeLabels.join(", ") : "n/a";
    fillList($("flags"), d.flags, flagClass);
    var exts = d.token2022Extensions || [];
    $("ext-wrap").hidden = !exts.length;
    fillList($("exts"), exts, null);
    $("m-mint").textContent = d.mint || mintInput.value.trim();
    $("raw-json").textContent = JSON.stringify(d, null, 2);
  }

  var inflight = null;
  function run() {
    var mint = mintInput.value.trim();
    if (!B58.test(mint)) { showError("That doesn't look like a Solana mint address. Paste a base58 address (32–44 characters)."); mintInput.focus(); return; }
    var amount = parseFloat(amountInput.value);
    if (!isFinite(amount) || amount <= 0) amount = 1;
    if (inflight) inflight.abort();
    inflight = typeof AbortController !== "undefined" ? new AbortController() : null;
    runBtn.disabled = true;
    runBtn.textContent = "Running…";
    var t0 = performance.now();
    fetch(API + "/v1/preflight", {
      method: "POST",
      headers: { "content-type": "application/json", "x-viper402-free-tier": "1" },
      body: JSON.stringify({ mint: mint, amountSol: amount, side: sideInput.value }),
      signal: inflight ? inflight.signal : undefined
    })
      .then(function (r) {
        return r.text().then(function (txt) {
          var data = null;
          try { data = txt ? JSON.parse(txt) : null; } catch (e) {}
          return { status: r.status, data: data, headers: r.headers, ms: performance.now() - t0 };
        });
      })
      .then(function (res) {
        if (res.status === 200 && res.data && res.data.verdict) { render(res.data, res.ms, res.headers); return; }
        if (res.status === 402) {
          showError("The free tier for your IP is used up for today (15 calls/day, resets 00:00 UTC). Paid calls use x402 V2: HTTP 402 with a PAYMENT-REQUIRED header. See the x402 catalog for details.");
          return;
        }
        if (res.status === 429) { showError("Daily free tier used up; it resets at 00:00 UTC."); return; }
        var d = res.data || {};
        var detail = d.message || (d.issues && d.issues.map(function (i) { return i.path + ": " + i.message; }).join("; ")) || d.error || "";
        showError("Preflight failed (HTTP " + res.status + ")" + (detail ? ": " + detail : "") + ".");
      })
      .catch(function (e) {
        if (e && e.name === "AbortError") return;
        showError("Could not reach api.viper402.dev from your browser. Check your connection and try again.");
      })
      .then(function () { runBtn.disabled = false; runBtn.textContent = "Run Preflight"; });
  }

  form.addEventListener("submit", function (e) { e.preventDefault(); run(); });

  // ---- tester tabs ----
  var tabEls = Array.prototype.slice.call(document.querySelectorAll(".tabs .tab"));
  function selectTab(tab, focus) {
    tabEls.forEach(function (t) {
      var on = t === tab;
      t.setAttribute("aria-selected", on ? "true" : "false");
      t.setAttribute("tabindex", on ? "0" : "-1");
      var panel = document.getElementById(t.getAttribute("aria-controls"));
      if (panel) panel.hidden = !on;
    });
    if (focus) tab.focus();
  }
  tabEls.forEach(function (t, i) {
    t.addEventListener("click", function () { selectTab(t, false); });
    t.addEventListener("keydown", function (e) {
      if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
      e.preventDefault();
      var n = tabEls[(i + (e.key === "ArrowRight" ? 1 : tabEls.length - 1)) % tabEls.length];
      selectTab(n, true);
    });
  });
  if (location.hash === "#batch") { var bt = document.getElementById("tab-batch"); if (bt) selectTab(bt, false); }

  // ---- batch scan tester ----
  var bForm = $("bt-form");
  if (bForm) {
    var bMints = $("bt-mints"), bAmount = $("bt-amount"), bSide = $("bt-side"), bRun = $("bt-run"), bCount = $("bt-count");
    var bEmpty = $("bt-empty"), bBody = $("bt-body"), bErr = $("bt-error");
    var presets = Array.prototype.slice.call(document.querySelectorAll("#bt-form .preset"));
    var NAMES = {
      "So11111111111111111111111111111111111111112": "wSOL", "mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So": "mSOL",
      "J1toso1uCk3RLmjorhTtrVwY9HJ7X8V9yYac6Y7kGCPn": "jitoSOL", "bSo13r4TkiE4KumL71LsHTPpL2euBYLFx6h9HP3piy1": "bSOL",
      "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN": "JUP", "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263": "BONK",
      "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm": "WIF", "7GCihgDB8fe6KNjn2MYtkzZcRjQy3t9GHdC8uHYmW2hr": "POPCAT",
      "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v": "USDC", "2b1kV6DkPAnxd5ixfnxCpjxmKwqjjaYmCZfHsFu24GXo": "PYUSD"
    };
    var parseMints = function () {
      var seen = {}, out = [];
      bMints.value.split(/[\s,;]+/).forEach(function (m) { m = m.trim(); if (m && !seen[m]) { seen[m] = 1; out.push(m); } });
      return out;
    };
    var syncBatch = function () {
      var list = parseMints();
      bCount.textContent = list.length + " / 10";
      bCount.className = "hint" + (list.length > 10 ? " over" : "");
      var key = list.join(",");
      presets.forEach(function (p) { p.setAttribute("aria-pressed", p.getAttribute("data-preset") === key ? "true" : "false"); });
    };
    presets.forEach(function (p) {
      p.addEventListener("click", function () {
        bMints.value = p.getAttribute("data-preset").split(",").join("\n");
        syncBatch();
        runBatch();
      });
    });
    bMints.addEventListener("input", syncBatch);
    syncBatch();

    var bShowError = function (msg) {
      bEmpty.hidden = true; bBody.hidden = true; bErr.hidden = false;
      bErr.textContent = "";
      var p = document.createElement("p"); p.textContent = msg; bErr.appendChild(p);
    };
    var el = function (tag, cls, text) {
      var e = document.createElement(tag);
      if (cls) e.className = cls;
      if (text !== undefined) e.textContent = text;
      return e;
    };
    var renderBatch = function (d, ms, headers) {
      bErr.hidden = true; bEmpty.hidden = true; bBody.hidden = false;
      $("bt-safe").textContent = String(d.safeCount || 0);
      $("bt-caution").textContent = String(d.cautionCount || 0);
      $("bt-block").textContent = String(d.blockCount || 0);
      var serverMs = typeof d.latencyMs === "number" ? d.latencyMs : null;
      $("bt-lat").textContent = String(serverMs !== null ? serverMs : Math.round(ms));
      var meta = (d.count || 0) + " mint" + (d.count === 1 ? "" : "s") + " · " + (d.errorCount || 0) + " error" + (d.errorCount === 1 ? "" : "s") +
        " · " + (serverMs !== null ? "server " + serverMs + " ms · " : "") + "round trip " + Math.round(ms) + " ms";
      var rem = headers.get("x-ratelimit-remaining"), lim = headers.get("x-ratelimit-limit");
      if (rem !== null && headers.get("x-viper402-tier") === "free") meta += " · free tier " + rem + (lim ? "/" + lim : "") + " left today";
      $("bt-meta").textContent = meta;
      var tbody = $("bt-rows");
      tbody.textContent = "";
      (d.results || []).forEach(function (r, idx) {
        var verdict = String(r.verdict || "UNKNOWN").toUpperCase();
        var tr = el("tr", "bt-row");
        var tdMint = el("td", "bt-mint");
        var name = NAMES[r.mint];
        if (name) tdMint.appendChild(el("b", "", name + " "));
        tdMint.appendChild(el("code", "", r.mint ? r.mint.slice(0, 4) + "…" + r.mint.slice(-4) : "?"));
        tdMint.title = r.mint || "";
        var tdV = el("td");
        tdV.appendChild(el("span", "pill " + (["SAFE", "CAUTION", "BLOCK"].indexOf(verdict) >= 0 ? verdict : "ERROR"), verdict));
        var ex = r.execution || {};
        tr.appendChild(tdMint);
        tr.appendChild(tdV);
        tr.appendChild(el("td", "num", typeof r.riskScore === "number" ? String(r.riskScore) : "—"));
        tr.appendChild(el("td", "num", verdict === "ERROR" ? "—" : fmtPct(ex.priceImpactPct)));
        tr.appendChild(el("td", "num", typeof ex.recommendedSlippageBps === "number" ? ex.recommendedSlippageBps + " bps" : "—"));
        var tdBtn = el("td", "num");
        var btn = el("button", "expand", "Details");
        btn.type = "button";
        btn.setAttribute("aria-expanded", "false");
        btn.setAttribute("aria-controls", "bt-detail-" + idx);
        tdBtn.appendChild(btn);
        tr.appendChild(tdBtn);
        var dr = el("tr", "bt-detail");
        dr.id = "bt-detail-" + idx;
        dr.hidden = true;
        var td = el("td");
        td.colSpan = 6;
        if (verdict === "ERROR") td.appendChild(el("p", "bt-err", (r.error || "ERROR") + (r.message ? ": " + r.message : "")));
        else {
          var ul = el("ul", "flags");
          fillList(ul, r.flags, flagClass);
          td.appendChild(ul);
          var hm = r.holderMetrics || {};
          td.appendChild(el("p", "bt-sub", "Top-10 holders " + fmtPct(hm.top10ConcentrationPct) + " · routes " + (ex.routeLabels && ex.routeLabels.length ? ex.routeLabels.join(", ") : "n/a") + (r.cached ? " · cached" : "")));
        }
        td.appendChild(el("p", "bt-sub mono", r.mint || ""));
        var pre = el("pre"); pre.appendChild(el("code", "", JSON.stringify(r, null, 2)));
        td.appendChild(pre);
        dr.appendChild(td);
        btn.addEventListener("click", function () {
          var open = dr.hidden;
          dr.hidden = !open;
          btn.setAttribute("aria-expanded", open ? "true" : "false");
          btn.textContent = open ? "Hide" : "Details";
        });
        tbody.appendChild(tr);
        tbody.appendChild(dr);
      });
      $("bt-raw").textContent = JSON.stringify(d, null, 2);
    };

    var bInflight = null;
    var runBatch = function () {
      var list = parseMints();
      if (!list.length) { bShowError("Add at least one mint address (comma or newline separated)."); bMints.focus(); return; }
      if (list.length > 10) { bShowError("A batch holds at most 10 mints; you entered " + list.length + "."); bMints.focus(); return; }
      var bad = list.filter(function (m) { return !B58.test(m); });
      if (bad.length) { bShowError("Not a valid Solana mint address: " + bad[0].slice(0, 48) + (bad.length > 1 ? " (and " + (bad.length - 1) + " more)" : "") + "."); bMints.focus(); return; }
      var amount = parseFloat(bAmount.value);
      if (!isFinite(amount) || amount <= 0) amount = 1;
      if (bInflight) bInflight.abort();
      bInflight = typeof AbortController !== "undefined" ? new AbortController() : null;
      bRun.disabled = true;
      bRun.textContent = "Scanning…";
      var t0 = performance.now();
      fetch(API + "/v1/batch-preflight", {
        method: "POST",
        headers: { "content-type": "application/json", "X-Viper402-Free-Tier": "1" },
        body: JSON.stringify({ mints: list, amountSol: amount, side: bSide.value }),
        signal: bInflight ? bInflight.signal : undefined
      })
        .then(function (r) {
          return r.text().then(function (txt) {
            var data = null;
            try { data = txt ? JSON.parse(txt) : null; } catch (e) {}
            return { status: r.status, data: data, headers: r.headers, ms: performance.now() - t0 };
          });
        })
        .then(function (res) {
          if (res.status === 200 && res.data && res.data.results) { renderBatch(res.data, res.ms, res.headers); return; }
          if (res.status === 402 || res.status === 429) {
            bShowError("The free tier for your IP is used up for today (15 calls/day, resets 00:00 UTC). Paid batch calls cost $0.04 USDC via x402 V2.");
            return;
          }
          var d = res.data || {};
          var detail = d.message || (d.issues && d.issues.map(function (i) { return i.path + ": " + i.message; }).join("; ")) || d.error || "";
          bShowError("Batch scan failed (HTTP " + res.status + ")" + (detail ? ": " + detail : "") + ".");
        })
        .catch(function (e) {
          if (e && e.name === "AbortError") return;
          bShowError("Could not reach api.viper402.dev from your browser. Check your connection and try again.");
        })
        .then(function () { bRun.disabled = false; bRun.textContent = "Run Batch Scan"; });
    };
    bForm.addEventListener("submit", function (e) { e.preventDefault(); runBatch(); });
  }
  // ---- holder risk tester ----
  var hForm = document.getElementById("hr-form");
  if (hForm) {
    var hMint = document.getElementById("hr-mint");
    var hRun = document.getElementById("hr-run");
    var hChips = Array.prototype.slice.call(document.querySelectorAll("#hr-form .chip"));
    var hEmpty = document.getElementById("hr-empty");
    var hBody = document.getElementById("hr-body");
    var hErr = document.getElementById("hr-error");
    var hInflight = null;
    var H_BAD = /SINGLE_EOA|EXTREME|ZERO_SUPPLY|MINT_AUTHORITY_ACTIVE|FREEZE_AUTHORITY_ACTIVE|MISMATCH/;
    var H_WARN = /HIGH|ELEVATED|NO_RECOGNIZED|PDA|MULTIPLE|PARTIAL/;
    var H_GOOD = /LP_DETECTED|VERIFIED|NATIVE_SOL|ISSUER/;
    var hFlagClass = function (f) { return H_BAD.test(f) ? "bad" : H_WARN.test(f) ? "warn" : H_GOOD.test(f) ? "good" : ""; };
    var short = function (a) { return a && a.length > 12 ? a.slice(0, 4) + "…" + a.slice(-4) : (a || "—"); };
    var fmtAmt = function (n) {
      if (typeof n !== "number" || !isFinite(n)) return "—";
      var abs = Math.abs(n);
      if (abs >= 1e12) return (n / 1e12).toFixed(2) + "T";
      if (abs >= 1e9) return (n / 1e9).toFixed(2) + "B";
      if (abs >= 1e6) return (n / 1e6).toFixed(2) + "M";
      if (abs >= 1e3) return (n / 1e3).toFixed(1) + "K";
      return String(Math.round(n * 100) / 100);
    };
    var hSyncChips = function () {
      var v = hMint.value.trim();
      hChips.forEach(function (c) { c.setAttribute("aria-pressed", c.getAttribute("data-mint") === v ? "true" : "false"); });
    };
    var hShowError = function (msg) {
      hEmpty.hidden = true; hBody.hidden = true; hErr.hidden = false;
      hErr.textContent = "";
      var p = document.createElement("p");
      p.textContent = msg;
      hErr.appendChild(p);
    };
    var hRender = function (d, roundTripMs, headers) {
      hEmpty.hidden = true; hErr.hidden = true; hBody.hidden = false;
      var v = $("hr-verdict");
      v.textContent = d.verdict || "—";
      v.className = "verdict " + (d.verdict || "");
      var score = Math.max(0, Math.min(100, Number(d.riskScore) || 0));
      $("hr-score-num").textContent = String(score);
      $("hr-score-bar").style.width = score + "%";
      $("hr-score-meter").setAttribute("aria-valuenow", String(score));
      var rem = headers && headers.get ? headers.get("X-RateLimit-Remaining") : null;
      $("hr-latency").textContent = (typeof d.latencyMs === "number" ? d.latencyMs + " ms server" : "") +
        (d.cached ? " · cached" : "") + " · " + Math.round(roundTripMs) + " ms round trip" + (rem !== null ? " · " + rem + " free calls left" : "");
      var c = d.concentration || {};
      var w = d.whales || {};
      var lp = d.lp || {};
      $("hr-top10eoa").textContent = fmtPct(c.top10EoaPct);
      $("hr-top15").textContent = fmtPct(c.top1EoaPct) + " / " + fmtPct(c.top5EoaPct);
      $("hr-raw").textContent = fmtPct(c.top10Pct) + " / " + fmtPct(c.top20Pct);
      $("hr-lp").textContent = (typeof lp.totalLpPct === "number" ? fmtPct(lp.totalLpPct) : "n/a") + " · " + (lp.detectedInTop20 || 0) + " pool" + (lp.detectedInTop20 === 1 ? "" : "s");
      $("hr-whales").textContent = (w.eoaOver2Pct || 0) + " / " + (w.eoaOver5Pct || 0) + " / " + (w.eoaOver10Pct || 0);
      $("hr-hhi").textContent = typeof c.hhiEoa === "number" ? String(c.hhiEoa) : "n/a";
      fillList($("hr-flags"), d.flags, hFlagClass);
      var tb = $("hr-rows");
      tb.textContent = "";
      (d.topHolders || []).forEach(function (h, i) {
        var tr = document.createElement("tr");
        var td = function (text, cls, title) {
          var el = document.createElement("td");
          el.textContent = text;
          if (cls) el.className = cls;
          if (title) el.title = title;
          tr.appendChild(el);
          return el;
        };
        td(String(i + 1), "num");
        var o = td("", "", h.owner || "");
        var code = document.createElement("code");
        code.textContent = short(h.owner);
        o.appendChild(code);
        var type = td("", "");
        var pill = document.createElement("span");
        pill.className = "hr-pill " + (h.isPoolOrProgram ? "hr-pool" : "hr-eoa");
        pill.textContent = h.isPoolOrProgram ? (h.label || "Program") : "Wallet (EOA)";
        type.appendChild(pill);
        td(fmtPct(h.pct), "num");
        td(fmtAmt(h.uiAmount), "num");
        tb.appendChild(tr);
      });
      if (!d.topHolders || !d.topHolders.length) {
        var tr0 = document.createElement("tr");
        var td0 = document.createElement("td");
        td0.colSpan = 5; td0.textContent = "No holders returned.";
        tr0.appendChild(td0); tb.appendChild(tr0);
      }
      $("hr-mint-out").textContent = d.mint || "";
      $("hr-raw-json").textContent = JSON.stringify(d, null, 2);
    };
    var runHolders = function () {
      var mint = hMint.value.trim();
      if (!/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(mint)) { hShowError("Enter a valid base58 Solana mint address."); return; }
      if (hInflight) hInflight.abort();
      hInflight = typeof AbortController !== "undefined" ? new AbortController() : null;
      hRun.disabled = true;
      hRun.textContent = "Scanning…";
      var t0 = performance.now();
      fetch(API + "/v1/holder-risk", {
        method: "POST",
        headers: { "content-type": "application/json", "X-Viper402-Free-Tier": "1" },
        body: JSON.stringify({ mint: mint }),
        signal: hInflight ? hInflight.signal : undefined
      })
        .then(function (r) {
          return r.text().then(function (txt) {
            var data = null;
            try { data = txt ? JSON.parse(txt) : null; } catch (e) {}
            return { status: r.status, data: data, headers: r.headers, ms: performance.now() - t0 };
          });
        })
        .then(function (res) {
          if (res.status === 200 && res.data && res.data.verdict) { hRender(res.data, res.ms, res.headers); return; }
          if (res.status === 402 || res.status === 429) {
            hShowError("The free tier for your IP is used up for today (15 calls/day, resets 00:00 UTC). Paid holder-risk calls cost $0.025 USDC via x402 V2.");
            return;
          }
          var d = res.data || {};
          var detail = d.message || (d.issues && d.issues.map(function (i) { return i.path + ": " + i.message; }).join("; ")) || d.error || "";
          hShowError("Holder risk scan failed (HTTP " + res.status + ")" + (detail ? ": " + detail : "") + ".");
        })
        .catch(function (e) {
          if (e && e.name === "AbortError") return;
          hShowError("Could not reach api.viper402.dev from your browser. Check your connection and try again.");
        })
        .then(function () { hRun.disabled = false; hRun.textContent = "Run Holder Risk"; });
    };
    hChips.forEach(function (c) {
      c.addEventListener("click", function () { hMint.value = c.getAttribute("data-mint"); hSyncChips(); runHolders(); });
    });
    hMint.addEventListener("input", hSyncChips);
    hSyncChips();
    hForm.addEventListener("submit", function (e) { e.preventDefault(); runHolders(); });
    if (location.hash === "#holder-risk" || location.hash === "#holders") { var ht = document.getElementById("tab-holders"); if (ht) selectTab(ht, false); }
  }

  // ---- simulate tx (pre-sign firewall) tester ----
  var sForm = document.getElementById("st-form");
  if (sForm) {
    var sTx = $("st-tx"), sMax = $("st-max"), sRun = $("st-run");
    var sEmpty = $("st-empty"), sBody = $("st-body"), sErr = $("st-error");
    var sPresets = Array.prototype.slice.call(document.querySelectorAll("#st-form .st-preset"));
    var sInflight = null;
    var S_BAD = /ASSIGN|SET_AUTHORITY|OWNER_CHANGED|CLOSE_AUTHORITY|DRAIN|SIMULATION_FAILED|EXCEEDS|UNEXPECTED|DELEGATE_APPROVAL|FOREIGN_DEST|UPGRADE_AUTHORITY/;
    var S_WARN = /UNKNOWN|BURN|DELEGATE_SET|NONCE|STAKE|OUTFLOW|ALT_UNRESOLVED|NOT_IN_TX|CLOSED/;
    var sFlagClass = function (f) { return S_BAD.test(f) ? "bad" : S_WARN.test(f) ? "warn" : ""; };
    var sShort = function (a) { return a && a.length > 12 ? a.slice(0, 4) + "…" + a.slice(-4) : (a || "—"); };
    var sSync = function () {
      var v = sTx.value.replace(/\s+/g, "");
      sPresets.forEach(function (p) { p.setAttribute("aria-pressed", p.getAttribute("data-tx") === v ? "true" : "false"); });
    };
    var sShowError = function (msg) {
      sEmpty.hidden = true; sBody.hidden = true; sErr.hidden = false;
      sErr.textContent = "";
      var p = document.createElement("p"); p.textContent = msg; sErr.appendChild(p);
    };
    var sRow = function (tb, cells) {
      var tr = document.createElement("tr");
      cells.forEach(function (c) {
        var td = document.createElement("td");
        if (c.cls) td.className = c.cls;
        if (c.title) td.title = c.title;
        if (c.code) { var code = document.createElement("code"); code.textContent = c.text; td.appendChild(code); }
        else if (c.pill) { var s = document.createElement("span"); s.className = "hr-pill " + c.pill; s.textContent = c.text; td.appendChild(s); }
        else td.textContent = c.text;
        tr.appendChild(td);
      });
      tb.appendChild(tr);
    };
    var sEmptyRow = function (tb, text) {
      var tr = document.createElement("tr"); var td = document.createElement("td");
      td.colSpan = 5; td.textContent = text; tr.appendChild(td); tb.appendChild(tr);
    };
    var sRender = function (d, roundTripMs, headers) {
      sEmpty.hidden = true; sErr.hidden = true; sBody.hidden = false;
      var v = $("st-verdict");
      v.textContent = d.verdict || "—";
      v.className = "verdict " + (d.verdict || "");
      var score = Math.max(0, Math.min(100, Number(d.riskScore) || 0));
      $("st-score-num").textContent = String(score);
      $("st-score-bar").style.width = score + "%";
      $("st-score-meter").setAttribute("aria-valuenow", String(score));
      var rem = headers && headers.get ? headers.get("X-RateLimit-Remaining") : null;
      $("st-latency").textContent = (typeof d.latencyMs === "number" ? d.latencyMs + " ms server" : "") + " · " + Math.round(roundTripMs) + " ms round trip" + (rem !== null ? " · " + rem + " free calls left" : "");
      var sim = d.simulation || {};
      $("st-sim").textContent = sim.ok ? "Succeeded" : "Failed" + (sim.err ? ": " + JSON.stringify(sim.err).slice(0, 80) : "");
      $("st-sol").textContent = typeof sim.solDelta === "number" ? (sim.solDelta > 0 ? "+" : "") + sim.solDelta + " SOL" : "n/a";
      $("st-cu").textContent = typeof sim.unitsConsumed === "number" ? sim.unitsConsumed.toLocaleString("en-US") : "n/a";
      $("st-ver").textContent = (d.txVersion === 0 ? "v0" : d.txVersion || "—") + " · " + (d.instructionCount || 0) + " ix";
      $("st-alt").textContent = String(d.altCount || 0);
      $("st-signer").textContent = sShort(d.signer);
      $("st-signer").title = d.signer || "";
      fillList($("st-flags"), d.flags, sFlagClass);
      var dt = $("st-danger"); dt.textContent = "";
      (d.dangerousInstructions || []).forEach(function (x) {
        sRow(dt, [{ text: String(x.index), cls: "num" }, { text: x.type }, { text: x.program, title: x.programId }, { text: x.flag, code: true },
          { text: x.severity, pill: x.severity === "critical" || x.severity === "high" ? "st-crit" : "hr-pool" }]);
      });
      if (!(d.dangerousInstructions || []).length) sEmptyRow(dt, "No dangerous instructions found.");
      var pl = $("st-programs"); pl.textContent = "";
      (d.programIds || []).forEach(function (p) {
        var li = document.createElement("li");
        li.className = p.known ? "good" : "warn";
        li.title = p.programId;
        li.textContent = (p.label || "Unknown program") + " · " + sShort(p.programId);
        pl.appendChild(li);
      });
      var tt = $("st-tokens"); tt.textContent = "";
      (sim.tokenDeltas || []).forEach(function (t) {
        var neg = String(t.delta).charAt(0) === "-";
        sRow(tt, [{ text: sShort(t.tokenAccount), code: true, title: t.tokenAccount }, { text: sShort(t.mint), code: true, title: t.mint }, { text: t.preAmount, cls: "num" }, { text: t.postAmount, cls: "num" }, { text: (neg || t.delta === "0" ? "" : "+") + t.delta, cls: "num" + (neg ? " st-neg" : "") }]);
      });
      if (!(sim.tokenDeltas || []).length) sEmptyRow(tt, "No signer token accounts changed.");
      $("st-raw-json").textContent = JSON.stringify(d, null, 2);
    };
    var runSim = function () {
      var tx = sTx.value.replace(/\s+/g, "");
      if (!tx || !/^[A-Za-z0-9+/_-]+={0,2}$/.test(tx)) { sShowError("Paste a base64-encoded Solana transaction (legacy or v0)."); return; }
      var body = { transaction: tx };
      var mx = parseFloat(sMax.value);
      if (isFinite(mx) && mx > 0) body.maxSolOut = mx;
      if (sInflight) sInflight.abort();
      sInflight = typeof AbortController !== "undefined" ? new AbortController() : null;
      sRun.disabled = true;
      sRun.textContent = "Simulating…";
      var t0 = performance.now();
      fetch(API + "/v1/simulate-tx", {
        method: "POST",
        headers: { "content-type": "application/json", "X-Viper402-Free-Tier": "1" },
        body: JSON.stringify(body),
        signal: sInflight ? sInflight.signal : undefined
      })
        .then(function (r) {
          return r.text().then(function (txt) {
            var data = null;
            try { data = txt ? JSON.parse(txt) : null; } catch (e) {}
            return { status: r.status, data: data, headers: r.headers, ms: performance.now() - t0 };
          });
        })
        .then(function (res) {
          if (res.status === 200 && res.data && res.data.verdict) { sRender(res.data, res.ms, res.headers); return; }
          if (res.status === 402 || res.status === 429) {
            sShowError("The free tier for your IP is used up for today (15 calls/day, resets 00:00 UTC). Paid simulate-tx calls cost $0.02 USDC via x402 V2.");
            return;
          }
          var d = res.data || {};
          var detail = d.message || (d.issues && d.issues.map(function (i) { return i.path + ": " + i.message; }).join("; ")) || d.error || "";
          sShowError("Simulation failed (HTTP " + res.status + ")" + (detail ? ": " + detail : "") + ".");
        })
        .catch(function (e) {
          if (e && e.name === "AbortError") return;
          sShowError("Could not reach api.viper402.dev from your browser. Check your connection and try again.");
        })
        .then(function () { sRun.disabled = false; sRun.textContent = "Simulate Tx"; });
    };
    sPresets.forEach(function (p) {
      p.addEventListener("click", function () { sTx.value = p.getAttribute("data-tx"); sSync(); runSim(); });
    });
    sTx.addEventListener("input", sSync);
    sSync();
    sForm.addEventListener("submit", function (e) { e.preventDefault(); runSim(); });
    if (location.hash === "#simulate-tx" || location.hash === "#simulate") { var stt = document.getElementById("tab-simulate"); if (stt) selectTab(stt, false); }
  }
  // ---- base erc-20 preflight tester ----
  var bpForm = document.getElementById("bp-form");
  if (bpForm) {
    var bpAddr = document.getElementById("bp-addr");
    var bpAmt = document.getElementById("bp-amount");
    var bpRun = document.getElementById("bp-run");
    var bpChips = Array.prototype.slice.call(document.querySelectorAll("#bp-form .chip"));
    var bpEmpty = document.getElementById("bp-empty");
    var bpBody = document.getElementById("bp-body");
    var bpErr = document.getElementById("bp-error");
    var bpInflight = null;
    var BP_BAD = /HONEYPOT|CANNOT_SELL|CANNOT_BUY|OWNER_CAN_CHANGE|SELFDESTRUCT|TAX_GTE|NO_LIQUIDITY|LIQUIDITY_LT_1K|NOT_FOUND/;
    var BP_WARN = /PROXY|MINTABLE|PAUSABLE|BLACKLIST|UNVERIFIED|HIDDEN|TAKE_BACK|MODERATE|LOW_LIQ|CONCENTRATION|NEW_PAIR|IMPACT|INCOMPLETE|COOLDOWN|MODIFIABLE|CREATOR|SIMULATION|UNKNOWN|EXTERNAL/;
    var bpFlagClass = function (f) { return BP_BAD.test(f) ? "bad" : BP_WARN.test(f) ? "warn" : ""; };
    var usd = function (n) {
      if (typeof n !== "number" || !isFinite(n)) return "n/a";
      var a = Math.abs(n);
      if (a >= 1e9) return "$" + (n / 1e9).toFixed(2) + "B";
      if (a >= 1e6) return "$" + (n / 1e6).toFixed(2) + "M";
      if (a >= 1e3) return "$" + (n / 1e3).toFixed(1) + "K";
      return "$" + (Math.round(n * 100) / 100);
    };
    var pctOr = function (n) { return typeof n === "number" && isFinite(n) ? (Math.round(n * 100) / 100) + "%" : "?"; };
    var bpSync = function () {
      var v = bpAddr.value.trim().toLowerCase();
      bpChips.forEach(function (c) { c.setAttribute("aria-pressed", c.getAttribute("data-addr").toLowerCase() === v ? "true" : "false"); });
    };
    var bpShowError = function (msg) {
      bpEmpty.hidden = true; bpBody.hidden = true; bpErr.hidden = false;
      bpErr.textContent = "";
      var p = document.createElement("p");
      p.textContent = msg;
      bpErr.appendChild(p);
    };
    var CONTRACT_LABELS = [
      ["verified", "Verified source", false], ["proxy", "Upgradeable proxy", true], ["mintable", "Mintable", true],
      ["ownershipRenounced", "Ownership renounced", false], ["hiddenOwner", "Hidden owner", true], ["canTakeBackOwnership", "Can reclaim ownership", true],
      ["ownerChangeBalance", "Owner can change balances", true], ["selfdestruct", "Selfdestruct", true], ["blacklist", "Blacklist", true],
      ["transferPausable", "Transfers pausable", true], ["tradingCooldown", "Trading cooldown", true], ["cannotSellAll", "Cannot sell all", true],
      ["slippageModifiable", "Tax modifiable", true]
    ];
    var bpRender = function (d, roundTripMs, headers) {
      bpEmpty.hidden = true; bpErr.hidden = true; bpBody.hidden = false;
      var v = $("bp-verdict");
      v.textContent = d.verdict || "—";
      v.className = "verdict " + (d.verdict || "");
      var score = Math.max(0, Math.min(100, Number(d.riskScore) || 0));
      $("bp-score-num").textContent = String(score);
      $("bp-score-bar").style.width = score + "%";
      $("bp-score-meter").setAttribute("aria-valuenow", String(score));
      var rem = headers && headers.get ? headers.get("X-RateLimit-Remaining") : null;
      $("bp-latency").textContent = (typeof d.latencyMs === "number" ? d.latencyMs + " ms server" : "") +
        (d.cached ? " · cached" : "") + " · " + Math.round(roundTripMs) + " ms round trip" + (rem !== null ? " · " + rem + " free calls left" : "");
      var t = d.token || {}, tx = d.taxes || {}, L = d.liquidity || {}, H = d.holders || {}, E = d.execution || {};
      $("bp-token").textContent = (t.symbol || "?") + (t.name ? " · " + t.name : "") + (t.canonical ? " · canonical" : "") + (typeof t.priceUsd === "number" ? " · $" + t.priceUsd : "");
      $("bp-tax").textContent = pctOr(tx.buyPct) + " / " + pctOr(tx.sellPct) + (typeof tx.transferPct === "number" && tx.transferPct > 0 ? " · transfer " + pctOr(tx.transferPct) : "");
      $("bp-sim").textContent = E.honeypot === true ? "HONEYPOT" : E.simulationSuccess === true ? "buy + sell OK" : E.simulationSuccess === false ? "simulation failed" : "n/a";
      $("bp-liq").textContent = usd(L.totalUsd) + " total · " + usd(L.topPairUsd) + " top pair" + (L.pairCount ? " · " + L.pairCount + " pairs" : "");
      var tp = L.topPair || {};
      $("bp-pair").textContent = (tp.quoteSymbol ? "vs " + tp.quoteSymbol + " · " : "") + (L.primaryDex || tp.dex || "n/a") + (typeof tp.ageDays === "number" ? " · " + Math.round(tp.ageDays) + " d" : "");
      $("bp-vol").textContent = (L.volume24hUsd ? usd(L.volume24hUsd) : "n/a") + " · " + usd(t.fdvUsd);
      $("bp-holders").textContent = (typeof H.count === "number" ? H.count.toLocaleString("en-US") : "n/a") + " · " + (typeof H.top10EoaPct === "number" ? pctOr(H.top10EoaPct) : "n/a");
      $("bp-impact").textContent = (typeof E.estPriceImpactPct === "number" ? pctOr(E.estPriceImpactPct) : "n/a") + " · " + (typeof E.recommendedSlippageBps === "number" ? E.recommendedSlippageBps + " bps" : "n/a");
      var src = d.sources || {};
      $("bp-sources").textContent = ["goplus", "honeypotIs", "dexscreener"].map(function (k) {
        var s = src[k] || {};
        var name = k === "honeypotIs" ? "Honeypot.is" : k === "goplus" ? "GoPlus" : (s.servedBy && s.servedBy !== "dexscreener" ? "DEX (" + s.servedBy + ")" : "DexScreener");
        return name + " " + (s.status || "n/a");
      }).join(" · ");
      fillList($("bp-flags"), d.flags, bpFlagClass);
      var c = d.contract || {};
      var ul = $("bp-contract");
      ul.textContent = "";
      CONTRACT_LABELS.forEach(function (x) {
        var val = c[x[0]];
        if (val !== true && val !== false) return;
        var li = document.createElement("li");
        li.textContent = x[1] + ": " + (val ? "yes" : "no");
        var risky = x[2] ? val === true : val === false;
        li.className = risky ? (t.canonical ? "" : "warn") : "good";
        ul.appendChild(li);
      });
      if (!ul.children.length) { var li0 = document.createElement("li"); li0.textContent = "not available (GoPlus did not answer)"; li0.className = "warn"; ul.appendChild(li0); }
      fillList($("bp-notes"), d.notes, null);
      $("bp-addr-out").textContent = d.address || "";
      $("bp-raw-json").textContent = JSON.stringify(d, null, 2);
    };
    var runBase = function () {
      var addr = bpAddr.value.trim();
      if (!/^0x[0-9a-fA-F]{40}$/.test(addr)) { bpShowError("Enter a valid Base contract address: 0x followed by 40 hex characters."); return; }
      var amt = Number(bpAmt.value);
      var body = { address: addr };
      if (bpAmt.value !== "" && isFinite(amt) && amt > 0) body.amountUsd = amt;
      if (bpInflight) bpInflight.abort();
      bpInflight = typeof AbortController !== "undefined" ? new AbortController() : null;
      bpRun.disabled = true;
      bpRun.textContent = "Checking…";
      var t0 = performance.now();
      fetch(API + "/v1/base/preflight", {
        method: "POST",
        headers: { "content-type": "application/json", "X-Viper402-Free-Tier": "1" },
        body: JSON.stringify(body),
        signal: bpInflight ? bpInflight.signal : undefined
      })
        .then(function (r) {
          return r.text().then(function (txt) {
            var data = null;
            try { data = txt ? JSON.parse(txt) : null; } catch (e) {}
            return { status: r.status, data: data, headers: r.headers, ms: performance.now() - t0 };
          });
        })
        .then(function (res) {
          if (res.status === 200 && res.data && res.data.verdict) { bpRender(res.data, res.ms, res.headers); return; }
          if (res.status === 402 || res.status === 429) {
            bpShowError("The free tier for your IP is used up for today (15 calls/day, resets 00:00 UTC). Paid Base preflights cost $0.01 USDC via x402 V2, in Solana or Base USDC.");
            return;
          }
          var d = res.data || {};
          var detail = d.message || d.error || "";
          bpShowError("Base preflight failed (HTTP " + res.status + ")" + (detail ? ": " + detail : "") + ".");
        })
        .catch(function (e) {
          if (e && e.name === "AbortError") return;
          bpShowError("Could not reach api.viper402.dev from your browser. Check your connection and try again.");
        })
        .then(function () { bpRun.disabled = false; bpRun.textContent = "Run Base Preflight"; });
    };
    bpChips.forEach(function (c) {
      c.addEventListener("click", function () { bpAddr.value = c.getAttribute("data-addr"); bpSync(); runBase(); });
    });
    bpAddr.addEventListener("input", bpSync);
    bpSync();
    bpForm.addEventListener("submit", function (e) { e.preventDefault(); runBase(); });
    if (location.hash === "#base" || location.hash === "#base-preflight") { var btb = document.getElementById("tab-base"); if (btb) selectTab(btb, false); }
  }
})();
