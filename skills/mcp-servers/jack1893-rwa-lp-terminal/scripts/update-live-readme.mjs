// Auto-updates the live RWA LP leaderboard in README.md and pings IndexNow daily.
// Zero external dependencies (Node 20+ built-in fetch).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const README_PATH = path.resolve(__dirname, '..', 'README.md');
const SITE = 'https://rwalp.app';
const INDEXNOW_KEY = '228661456b231caabee1f034cd754f11';

const fmtUsd = (n) => {
  const x = Number(n || 0);
  if (!Number.isFinite(x) || x <= 0) return '$0';
  if (x >= 1e6) return `$${(x / 1e6).toFixed(2)}M`;
  if (x >= 1e3) return `$${(x / 1e3).toFixed(1)}K`;
  return `$${x.toFixed(0)}`;
};

const fmtSigned = (n) => {
  const x = Number(n);
  if (!Number.isFinite(x)) return 'n/a';
  return `${x > 0 ? '+' : x < 0 ? '-' : ''}$${Math.abs(x).toFixed(2)}`;
};

const slugify = (s) => String(s || '').trim().toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');

async function fetchJson(url) {
  const res = await fetch(url, { headers: { 'user-agent': 'rwalp-readme-sync/1.0' } });
  if (!res.ok) throw new Error(`HTTP ${res.status} for ${url}`);
  return res.json();
}

const [wideData, oracleData] = await Promise.all([
  fetchJson(`${SITE}/api/pools.json?mechanism=wide_v3&minTvl=20000&sort=fee1k20_7d&limit=5`),
  fetchJson(`${SITE}/api/pools.json?mechanism=oracle_amm&minTvl=1000&sort=markout7d&limit=3`),
]);

const updated = String(wideData.updatedIso || new Date().toISOString()).slice(0, 16).replace('T', ' ');
const widePools = wideData.pools || [];
const oraclePools = oracleData.pools || [];

const wideRows = widePools.map((p) => {
  const sym = p.ticker || '';
  const slug = slugify(sym);
  const pairCell = slug ? `[${p.pair}](${SITE}/stock/${slug})` : p.pair;
  const aiCell = slug ? `[Brief](${SITE}/ai/${slug})` : '—';
  const y24 = p.feePer1k20_24h != null ? `$${Number(p.feePer1k20_24h).toFixed(2)}` : '—';
  const y7d = p.feePer1k20_7d != null ? `**$${Number(p.feePer1k20_7d).toFixed(2)}**` : '—';
  const conc = p.poolType === 'Standard' ? '1x (Full)' : (p.activeConc != null ? `${p.activeConc}x` : '—');
  const proto = p.protocolFeePct != null ? `${p.protocolFeePct}%` : '—';
  return `| ${pairCell} | ${p.chain} | ${p.venue || '—'} | ${fmtUsd(p.tvlUsd)} | ${y24} | ${y7d} | ${conc} | ${proto} | ${aiCell} |`;
}).join('\n');

const oracleRows = oraclePools.map((p) => {
  const sym = p.ticker || '';
  const slug = slugify(sym);
  const pairCell = slug ? `[${p.pair}](${SITE}/stock/${slug})` : p.pair;
  return `| ${pairCell} | ${p.chain} | ${fmtUsd(p.tvlUsd)} | ${fmtUsd(p.vol24h)} | **${fmtSigned(p.metricMarkout7dPer1k)}** | ${fmtSigned(p.metricMarkout7d)} |`;
}).join('\n');

const block = [
  `<!-- LIVE-POOLS-START -->`,
  `> Last auto-sync: **${updated} UTC** · Source: [\`${SITE}/ai\`](${SITE}/ai) & [\`${SITE}/api/pools.json\`](${SITE}/api/pools.json) (all fees are Net LP Fees after live protocol fee switches).`,
  ``,
  `**Top 5 Wide V3 Pools (TVL >= $20K · Passive ±20% Net \`$/1k\`)**`,
  ``,
  `| Pair | Chain | Venue | TVL | 24h $/1k | 7d $/1k | Conc | Proto Cut | AI Brief |`,
  `| --- | --- | --- | ---: | ---: | ---: | --- | ---: | --- |`,
  wideRows,
  ``,
  `**Top 3 Metric Oracle AMM Pools (0% Fixed Fee · 7d 5m Post-Trade Markout)**`,
  ``,
  `| Pair | Chain | TVL | 24h Vol | 7d Markout $/1k | 7d Total Markout |`,
  `| --- | --- | ---: | ---: | ---: | ---: |`,
  oracleRows,
  `<!-- LIVE-POOLS-END -->`,
].join('\n');

const readme = fs.readFileSync(README_PATH, 'utf8');
const re = /<!-- LIVE-POOLS-START -->[\s\S]*?<!-- LIVE-POOLS-END -->/;
if (!re.test(readme)) {
  throw new Error('LIVE-POOLS markers not found in README.md');
}
const nextReadme = readme.replace(re, block);
if (nextReadme !== readme) {
  fs.writeFileSync(README_PATH, nextReadme, 'utf8');
  console.log('README.md updated with live pools from', updated, 'UTC');
} else {
  console.log('README.md already up to date.');
}

// Ping IndexNow (Bing / ChatGPT Search / Yandex) with core pages + top tickers (non-fatal)
try {
  const topSlugs = [...new Set([...widePools, ...oraclePools].map((p) => slugify(p.ticker)).filter(Boolean))];
  const urlList = [
    `${SITE}/`,
    `${SITE}/best-pools`,
    `${SITE}/ai`,
    `${SITE}/docs`,
    `${SITE}/stocks`,
    `${SITE}/guide`,
    `${SITE}/pricing`,
    `${SITE}/feed.xml`,
    ...topSlugs.map((s) => `${SITE}/stock/${s}`),
    ...topSlugs.map((s) => `${SITE}/ai/${s}`),
  ];
  const ping = await fetch('https://api.indexnow.org/indexnow', {
    method: 'POST',
    headers: { 'content-type': 'application/json; charset=utf-8' },
    body: JSON.stringify({
      host: 'rwalp.app',
      key: INDEXNOW_KEY,
      keyLocation: `${SITE}/${INDEXNOW_KEY}.txt`,
      urlList,
    }),
  });
  console.log(`IndexNow ping: HTTP ${ping.status} (${urlList.length} URLs)`);
} catch (err) {
  console.warn('IndexNow ping skipped:', err.message);
}
