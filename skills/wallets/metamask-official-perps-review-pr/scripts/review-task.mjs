#!/usr/bin/env node
// Task folder for a review you launch yourself: a marked checklist, and what each round reviewed.
//   review-task.mjs start <PR number or URL | branch | base..head> [--pr <number>] [--cold] [--round <N>] [--prior-review <path>]
//   review-task.mjs finish <round folder>
// Rounds live in temp/tasks/review/<target>/r<N>, where `mm-harness status --watch` finds them.
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const skillDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const skillFile = path.join(skillDir, 'SKILL.md');
const preflightScript = path.join(skillDir, 'scripts/preflight-diff-checks.mjs');
const checklistId = path.basename(skillDir).replace(/^mms-/, '');
const [command, ...rest] = process.argv.slice(2);
const fail = message => { console.error(`review-task: ${message}`); process.exit(1); };
const gitRaw = (...args) => {
  const result = spawnSync('git', args, { encoding: 'utf8', maxBuffer: 1 << 28 });
  return result.status === 0 ? result.stdout : undefined;
};
const git = (...args) => gitRaw(...args)?.trim();
const commit = ref => git('rev-parse', '--verify', '--quiet', `${ref}^{commit}`);
const readJson = file => JSON.parse(fs.readFileSync(file, 'utf8'));
const run = (file, args) => spawnSync(file, args, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] });

const initialCwd = process.cwd();
const root = git('rev-parse', '--show-toplevel') ?? fail('run this inside the repository under review');
process.chdir(root);
const revision = () => createHash('sha256')
  .update(fs.readFileSync(skillFile))
  .update(fs.readFileSync(path.join(skillDir, 'references/review-sources.json')))
  .digest('hex').slice(0, 16);

// A file's change in the PR, without line numbers, so a merge from the default branch is not a change.
function contribution(forkPoint, head) {
  const patch = gitRaw('diff', '--no-color', '--no-ext-diff', '--no-renames', forkPoint, head) ?? fail(`cannot diff ${forkPoint}..${head}`);
  const files = new Map(patch.trim().split(/^(?=diff --git )/m).filter(Boolean).map(text => {
    const name = text.match(/^diff --git a\/(.*) b\/\1$/m)?.[1] ?? text.split('\n', 1)[0];
    return [name, text.replace(/^index .*\n/m, '').replace(/^@@ .*$/gm, '@@')];
  }));
  return { patch, files };
}

function resolveTarget(target, prOption) {
  const range = target.match(/^(.+?)\.\.\.?(.+)$/);
  const pr = prOption ?? target.match(/(?:^|\/pull\/)(\d+)\/?$/)?.[1];
  if (range) {
    const [base, head] = [commit(range[1]), commit(range[2])];
    if (!base || !head) fail(`${target}: fetch both commits first`);
    const forkPoint = git('merge-base', base, head);
    return { pr, head, forkPoint: forkPoint ?? base, forkPointKind: forkPoint ? 'merge-base' : 'given base' };
  }
  let head = commit(target); let baseRef = git('symbolic-ref', '--quiet', 'refs/remotes/origin/HEAD') ?? 'origin/main';
  if (pr) {
    const view = run('gh', ['pr', 'view', target, '--json', 'headRefOid,baseRefName']);
    if (view.status !== 0) fail(`cannot read PR ${pr}; pass base..head with --pr ${pr}`);
    const { headRefOid, baseRefName } = JSON.parse(view.stdout);
    head = commit(headRefOid); baseRef = `origin/${baseRefName}`;
    if (!head) fail(`PR ${pr} head ${headRefOid} is not here; run: git fetch origin pull/${pr}/head`);
  }
  if (!head) fail(`unknown review target: ${target}`);
  const forkPoint = git('merge-base', baseRef, head);
  if (!forkPoint) fail(`no merge base with ${baseRef}; fetch it, or pass base..head`);
  return { pr, head, forkPoint, forkPointKind: 'merge-base' };
}

const BLOCKING_SEVERITIES = new Set(['must_fix', 'blocker', 'major']);
const ADVISORY_SEVERITIES = new Set(['suggestion', 'nitpick', 'minor', 'nit']);

function convergenceGuidance(round) {
  if (round >= 3) {
    return `Round ${round} convergence rule: ONLY unresolved prior blocking defects or concrete production regressions introduced by the fix delta may return REQUEST_CHANGES; advisory-only findings (suggestion/nitpick/minor/nit) MUST use COMMENT or APPROVE (enforced by finish).`;
  }
  if (round === 2) {
    return 'Round 2 scope lock: verify prior findings and inspect inputs/since-last.diff for concrete regressions only; do NOT open new speculative blocking findings on unchanged code already reviewed in r1.';
  }
  return 'Round 1 severity gate: every blocking finding (must_fix / REQUEST_CHANGES) requires a concrete, realistic production trigger (Trigger:); speculative edge cases, docs-only wording gaps on correct behavior, and lint-suppression entries moved without a net new suppression belong in suggestion / nitpick (COMMENT).';
}

// Warm only when the earlier round can be trusted to cover what did not change.
// Rebased/amended branches stay warm as long as the earlier commits remain in git.
function coldReason(previous, head, force) {
  if (force) return 'cold was requested';
  if (!previous) return 'first round';
  if (!previous.verdict) return `r${previous.round} did not finish`;
  if (previous.revision !== revision()) return 'the rules or checklist changed';
  if (previous.head === head) return `the head is the one r${previous.round} reviewed`;
  if (git('merge-base', '--is-ancestor', previous.head, head) !== undefined) return undefined;
  if (previous.forkPoint && commit(previous.head) && commit(previous.forkPoint)) return undefined;
  return `the r${previous.round} commits are unavailable in git`;
}

async function start() {
  let force = false;
  let prOption;
  let roundOption;
  let priorReviewOption;
  const positional = [];
  for (let i = 0; i < rest.length; i++) {
    const arg = rest[i];
    if (arg === '--cold') force = true;
    else if (arg === '--pr') {
      if (i + 1 >= rest.length) fail('--pr needs a number');
      prOption = rest[++i];
    } else if (arg === '--round') {
      if (i + 1 >= rest.length) fail('--round needs a positive integer');
      roundOption = rest[++i];
    } else if (arg === '--prior-review') {
      if (i + 1 >= rest.length) fail('--prior-review needs a path');
      priorReviewOption = rest[++i];
    } else if (arg.startsWith('--')) {
      fail(`unknown option: ${arg}`);
    } else {
      positional.push(arg);
    }
  }
  const [target] = positional;
  if (!target) fail('start needs a PR, a branch or base..head');
  if (prOption !== undefined && !/^\d+$/.test(prOption)) fail('--pr needs a number');
  if (roundOption !== undefined && !/^[1-9]\d*$/.test(roundOption)) fail('--round needs a positive integer');
  const minRound = roundOption !== undefined ? Number(roundOption) : 1;
  let priorReviewPath;
  if (priorReviewOption !== undefined) {
    priorReviewPath = path.resolve(initialCwd, priorReviewOption);
    if (!fs.existsSync(priorReviewPath) || !fs.statSync(priorReviewPath).isFile()) fail(`--prior-review file not found: ${priorReviewOption}`);
    try { readJson(priorReviewPath); } catch { fail(`--prior-review must be valid JSON: ${priorReviewOption}`); }
  }
  if (!fs.existsSync(skillFile)) fail('run the installed skill: its SKILL.md carries the repository checks');
  const review = resolveTarget(target, prOption);
  const name = review.pr ? `pr-${review.pr}` : (target.includes('..') ? `head-${review.head.slice(0, 10)}` : target).replace(/[^\w.-]+/g, '-');
  const base = path.join('temp/tasks/review', name);
  fs.mkdirSync(base, { recursive: true });
  fs.writeFileSync('temp/tasks/review/.gitignore', '*\n');
  const rounds = fs.readdirSync(base).map(entry => Number(entry.match(/^r(\d+)$/)?.[1])).filter(Boolean).sort((a, b) => a - b);
  const last = rounds.at(-1);
  const lastFile = last && path.join(base, `r${last}`, 'review.json');
  const previous = lastFile && fs.existsSync(lastFile) ? readJson(lastFile) : undefined;
  if (previous && !previous.verdict && previous.head === review.head && !force && previous.round >= minRound) return report(path.join(base, `r${last}`), previous, 'Resuming');

  const round = Math.max((last ?? 0) + 1, minRound);
  const dir = path.join(base, `r${round}`);
  const reason = coldReason(previous, review.head, force);
  const isWarm = !reason;
  const rebased = isWarm && git('merge-base', '--is-ancestor', previous.head, review.head) === undefined;
  const record = {
    schemaVersion: 1,
    skill: checklistId,
    revision: revision(),
    target,
    ...review,
    round,
    mode: isWarm ? 'warm' : 'cold',
    reason: reason ?? `r${previous.round} finished with ${previous.verdict}${rebased ? ' (rebased)' : ''}`,
    ...(rebased ? { rebased: true } : {}),
    previous: previous ? `r${previous.round}` : null,
    ...(priorReviewPath ? { priorReview: 'inputs/prior-review.json' } : {}),
    startedAt: new Date().toISOString(),
  };
  fs.mkdirSync(path.join(dir, 'inputs'), { recursive: true });
  fs.mkdirSync(path.join(dir, 'artifacts'), { recursive: true });
  if (priorReviewPath) fs.copyFileSync(priorReviewPath, path.join(dir, 'inputs/prior-review.json'));
  const { patch: fullPatch, files: now } = contribution(review.forkPoint, review.head);
  let preflightDiff = fullPatch;
  let preflightScope = 'full';
  let preflightBase = review.forkPoint;
  if (isWarm) {
    const { files: before } = contribution(previous.forkPoint, previous.head);
    record.changedFiles = [...new Set([...before.keys(), ...now.keys()])].filter(file => before.get(file) !== now.get(file)).sort();
    const fileDiff = record.changedFiles.length
      ? (gitRaw('diff', '--no-color', '--no-ext-diff', '--no-renames', previous.head, review.head, '--', ...record.changedFiles) ?? '')
      : '';
    let diff = fileDiff.trim();
    if (rebased) {
      const rangeDiff = git('range-diff', '--no-color', `${previous.forkPoint}..${previous.head}`, `${review.forkPoint}..${review.head}`);
      diff = [rangeDiff, diff].filter(Boolean).join('\n\n');
    }
    fs.writeFileSync(path.join(dir, 'inputs/since-last.diff'), `${diff}\n`);
    preflightDiff = fileDiff;
    preflightScope = 'since-last';
    preflightBase = previous.head;
  }
  if (fs.existsSync(preflightScript)) {
    const { parseUnifiedDiff, scanUnifiedDiff } = await import(pathToFileURL(preflightScript).href);
    // In warm rounds, intersect with the PR's own forkPoint..head additions so lines merged or
    // rebased from the default branch into a PR-modified file are never flagged as PR regressions.
    const allowedCoords = isWarm
      ? new Set(parseUnifiedDiff(fullPatch).addedLines.map(entry => `${entry.file}:${entry.line}`))
      : undefined;
    const preflight = scanUnifiedDiff(preflightDiff, {
      scope: preflightScope,
      base: preflightBase,
      head: review.head,
      ...(allowedCoords ? { allowedCoords } : {}),
    });
    fs.writeFileSync(path.join(dir, 'inputs/preflight-findings.json'), `${JSON.stringify(preflight, null, 2)}\n`);
    record.preflight = {
      file: 'inputs/preflight-findings.json',
      scope: preflightScope,
      scannedFiles: preflight.scannedFiles,
      ...preflight.summary,
    };
  }
  record.files = [...now.keys()].sort();
  materialize(dir, record);
  record.checklist = 'CHECKLIST.md';
  record.rows = rowsOf(checklistText()).length;
  fs.writeFileSync(path.join(dir, 'review.json'), `${JSON.stringify(record, null, 2)}\n`);
  report(dir, record, 'Started');
}

const rowsOf = text => [...text.matchAll(/^- \[[ xX]\] (?:\d+\. )?(.*)$/gm)].map(match => match[1]);
const checklistText = () => fs.readFileSync(skillFile, 'utf8').replace(/^[\s\S]*?(?=^## Setup$)/m, '');

// A mark says a row is done; its ledger section says what was found.
function ledgerGaps(text) {
  const sections = new Map(text.split(/^## (?=\d+\. )/m).slice(1).map(section => [Number(section.match(/^\d+/)[0]), section]));
  return rowsOf(checklistText()).flatMap((title, index) => {
    const section = sections.get(index + 1);
    const outcome = section?.match(/^Outcome: *(.*)$/m);
    if (!/^(PASS|FINDING|NOT_APPLICABLE|NOT_CHECKED)\b/.test(outcome?.[1] ?? '')) return [`${index + 1}. ${title}: no outcome`];
    const evidence = outcome[1].replace(/^\w+[\s.:,;-]*/, '') + section.slice(section.indexOf(outcome[0]) + outcome[0].length);
    return evidence.trim() ? [] : [`${index + 1}. ${title}: no evidence`];
  });
}

// mm-harness owns the task and its marks. Without it the checklist is a plain file.
function materialize(dir, record) {
  let number = 0;
  const rows = checklistText().replace(/^- \[ \] /gm, () => `- [ ] ${++number}. `);
  fs.writeFileSync(path.join(dir, 'artifacts/review-ledger.md'), `# Review ledger\n\n${rowsOf(rows).map((title, index) => `## ${index + 1}. ${title}\n\nOutcome:\n`).join('\n')}`);
  if (run('mm-harness', ['--version']).status === 0) {
    const templates = fs.mkdtempSync(path.join(os.tmpdir(), 'review-template-'));
    fs.mkdirSync(path.join(templates, 'review-pr'));
    fs.writeFileSync(path.join(templates, 'review-pr/default.md'), `---\nplatforms: [mobile, extension, core, terminal, web-dapp, cli]\ndescription: Static review with the installed team checklist.\n---\n\n# Static review\n\n${rows}`);
    const init = run('mm-harness', ['task', 'init', dir, '--flow', 'review-pr', '--template', 'review-pr/default', '--dir', templates, '--title', `Review ${record.pr ? `PR ${record.pr}` : record.target} r${record.round}`, '--task-text', `Static review of ${record.forkPoint}..${record.head}. ${convergenceGuidance(record.round)}`]);
    fs.rmSync(templates, { recursive: true, force: true });
    const mark = path.resolve(dir, 'mark');
    if (init.status === 0 && run(mark, ['start']).status === 0) {
      record.marks = true;
      return;
    }
    console.error(`review-task: mm-harness could not create the task, using a plain checklist: ${(init.stderr || init.stdout).trim().split('\n').filter(line => !/update available|→ .* available/.test(line)).at(-1)}`);
  }
  record.marks = false;
  fs.writeFileSync(path.join(dir, 'CHECKLIST.md'), rows);
}

function formatPreflightSummary(dir, pf) {
  const filePath = `${dir}/${pf.file}`;
  if (!pf.total) return `preflight: ${filePath} (0 findings across ${pf.scannedFiles} files; mechanical checks clear)`;
  const rules = Object.entries(pf.byRule ?? {}).map(([rule, count]) => `${rule}=${count}`).join(', ');
  return `preflight: ${filePath} (${pf.total} findings: ${pf.blocking} blocking, ${pf.advisory} advisory, ${pf.advisoryVerify} advisory-verify${rules ? `; ${rules}` : ''}) — inspect first instead of grepping the diff`;
}

function report(dir, record, verb) {
  const self = path.relative(root, fileURLToPath(import.meta.url));
  console.log([
    `${verb} ${record.mode} round r${record.round}: ${record.reason}`,
    `folder: ${dir}`,
    `review: git diff ${record.forkPoint} ${record.head} (${record.forkPointKind}, ${record.files.length} files)`,
    ...(record.mode === 'warm' ? [`since ${record.previous}: ${record.changedFiles.length} files, ${dir}/inputs/since-last.diff`] : []),
    ...(record.preflight ? [formatPreflightSummary(dir, record.preflight)] : []),
    ...(record.previous ? [`earlier round: ${path.join(path.dirname(dir), record.previous)}/artifacts`] : []),
    ...(record.priorReview ? [`prior review: ${dir}/${record.priorReview}`] : []),
    convergenceGuidance(record.round),
    record.marks ? `checklist: ${dir}/CHECKLIST.md; after each row: ${dir}/mark <row>` : `checklist: ${dir}/CHECKLIST.md; tick each row`,
    `ledger: ${dir}/artifacts/review-ledger.md; each Outcome is PASS, FINDING, NOT_APPLICABLE or NOT_CHECKED, then the evidence. A later row may correct an earlier one.`,
    ...(record.marks ? ['watch: mm-harness status --watch'] : []),
    `finish: node ${self} finish ${dir}`,
  ].join('\n'));
}

function finish() {
  const [dir] = rest;
  const file = dir && path.join(dir, 'review.json');
  if (!file || !fs.existsSync(file)) fail('finish needs a round folder');
  const record = readJson(file);
  const artifact = name => path.join(dir, 'artifacts', name);
  for (const name of ['review.md', 'review-ledger.md', 'line-comments.json', 'learnings.md']) if (!fs.existsSync(artifact(name)) || !fs.readFileSync(artifact(name), 'utf8').trim()) fail(`${artifact(name)} is missing or empty`);
  const gaps = ledgerGaps(fs.readFileSync(artifact('review-ledger.md'), 'utf8'));
  if (gaps.length) fail(`review-ledger.md is incomplete for ${gaps.length} rows:\n${gaps.slice(0, 10).join('\n')}`);
  const body = fs.readFileSync(artifact('review.md'), 'utf8');
  const verdict = body.match(/^VERDICT: (APPROVE|COMMENT|REQUEST_CHANGES)\s*$/m)?.[1] ?? fail('review.md needs a VERDICT line');
  if (body.match(/^COMMIT: ([0-9a-f]{40})\s*$/m)?.[1] !== record.head) fail(`review.md must name COMMIT: ${record.head}`);
  const comments = readJson(artifact('line-comments.json'));
  if (comments.recommendation !== undefined && comments.recommendation !== verdict) fail(`line-comments.json recommends ${comments.recommendation}, review.md says ${verdict}`);
  if (verdict === 'REQUEST_CHANGES') {
    const commentsList = Array.isArray(comments.comments) ? comments.comments : [];
    const hasBlockingComment = commentsList.some(c => BLOCKING_SEVERITIES.has(String(c?.severity ?? '').toLowerCase()));
    const allCommentsAdvisory = commentsList.length > 0 && commentsList.every(c => ADVISORY_SEVERITIES.has(String(c?.severity ?? '').toLowerCase()));
    const hasBodyBlocking = /(?:^|\n)\s*(?:#+\s*)?(?:\*\*)?(?:Blocker|Major|Must[- ]fix)\b/im.test(body);
    if (allCommentsAdvisory && !hasBodyBlocking) {
      fail('REQUEST_CHANGES requires at least one blocking (must_fix/major/blocker) finding; all line comments are advisory-only — use COMMENT or APPROVE.');
    }
    if (record.round >= 3 && !hasBlockingComment && !hasBodyBlocking) {
      fail(`Round ${record.round} convergence rule: REQUEST_CHANGES requires at least one concrete blocking (must_fix/major/blocker) finding; use COMMENT or APPROVE for advisory-only feedback.`);
    }
  }
  const checklist = path.join(dir, 'CHECKLIST.md');
  const open = (fs.readFileSync(checklist, 'utf8').match(/^- \[ \] /gm) ?? []).length;
  if (open) fail(`${open} rows are still open in ${checklist}`);
  if (record.marks) {
    const mark = path.resolve(dir, 'mark');
    const result = run(mark, ['complete', '--mark-last']);
    if (result.status !== 0) fail((result.stderr || result.stdout).trim());
  }
  fs.writeFileSync(file, `${JSON.stringify({ ...record, verdict, finishedAt: new Date().toISOString() }, null, 2)}\n`);
  console.log(`Finished r${record.round}: ${verdict}. Nothing was posted.`);
}

if (command === 'start') await start();
else if (command === 'finish') finish();
else fail('use start or finish');
