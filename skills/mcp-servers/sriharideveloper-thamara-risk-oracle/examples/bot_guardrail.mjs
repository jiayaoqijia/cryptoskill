/**
 * Drop-in Node 18+ trading bot risk guardrail powered by Thamara Risk Oracle.
 * Usage: node examples/bot_guardrail.mjs
 */
import { ThamaraClient, ThamaraPaymentRequired } from "../sdk/thamara.mjs";

function sampleSeries(start, n = 80, drift = 0.0002, vol = 0.012) {
  const out = [start];
  for (let i = 1; i < n; i++) {
    out.push(Number((out[i - 1] * Math.exp(drift + vol * Math.sin(i * 0.45))).toFixed(4)));
  }
  return out;
}

async function main() {
  const apiKey = process.env.THAMARA_API_KEY || null;
  const client = new ThamaraClient({ apiKey, baseUrl: process.env.THAMARA_URL || "https://thamara.onrender.com" });

  if (!apiKey) {
    const trial = await client.mintTrial();
    console.log(`Minted trial key: ${trial.api_key.slice(0, 12)}... (${trial.credits_remaining} free calls)`);
  }

  const btc = sampleSeries(92000);
  const eth = sampleSeries(3200, 80, 0.0002, 0.015);

  try {
    const fc = await client.forecast("BTCUSDT", btc, "spot1h");
    const h64 = fc.horizons.h64;
    const pDd2 = h64.p_drawdown["0.02"];
    const allowTrade = pDd2 < 0.20 && h64.cvar_95 < 0.05;
    console.log(`[Forecast] h64 p_dd>=2%: ${(pDd2 * 100).toFixed(1)}% | CVaR95 loss: ${(h64.cvar_95 * 100).toFixed(2)}% | Allow trade: ${allowTrade}`);

    const pf = await client.portfolio([
      { symbol: "BTCUSDT", kind: "spot1h", closes: btc },
      { symbol: "ETHUSDT", kind: "spot1h", closes: eth },
    ], { maxWeight: 0.5 });
    console.log("[Portfolio] Cash:", pf.cash_weight, "Weights:", pf.weights);
  } catch (err) {
    if (err instanceof ThamaraPaymentRequired) {
      console.error("Out of credits. Top up with USDC:", await client.paymentTx("base", 5));
      process.exit(1);
    }
    throw err;
  }
}

main();
