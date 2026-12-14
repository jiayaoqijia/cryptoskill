---
maturity: stable
name: pr-comment-workflows
description: >-
  Build, test and debug GitHub Actions that react to comments on a pull request, and read what bots such as Cursor Bugbot leave on one. Use when writing or reviewing an `issue_comment` command workflow (for example `@metamaskbot something`), when a comment command did not run, ran twice or left a stuck comment, when a bot review thread did not clear after a push, or when you need to read a bot's inline findings. Covers the default-branch trigger rule, who may start a run, a hidden marker in the bot's own comment, collapsing old comments, concurrency, testing with real comments on a fork, and bot review threads and re-reviews.
---

# PR Comment Workflows

Two related jobs: a workflow that a PR comment starts, and the comments and reviews that bots post on a PR. Watching a run is `ci-run-triage`. Setting up and running a workflow on a fork is `workflow-fork-testing`.

## When To Use

- You write or review a workflow with `on: issue_comment` that turns a comment into work.
- A comment command did nothing, ran twice, or left a comment stuck on "running".
- A bot review thread stays open after you pushed a fix, or you need the bot's findings with file and line.

## Do Not Use When

- The workflow is triggered by a push, a dispatch or a schedule. Use `workflow-fork-testing`.
- You only need a run's result. Use `ci-run-triage`.

## Comment-Triggered Workflows

### What Runs, And Where

An `issue_comment` workflow always runs the workflow file on the default branch, and `GITHUB_SHA` is the default branch's tip. A change to it takes effect only after it merges, so test it on a fork whose `main` carries the change. The event fires for every comment on every issue and PR, so the workflow shows a skipped run for each unrelated comment. A job-level `if` keeps those cheap, and the noise cannot be removed.

A comment posted with `GITHUB_TOKEN` starts no workflow, so one bot cannot invoke another bot's command.

### Decide Who May Start It

Filter in layers, cheapest first:

1. Job `if`: the comment is on a PR (`github.event.issue.pull_request`) and starts with the command.
2. Job `if`: `author_association` is `OWNER`, `MEMBER` or `COLLABORATOR`, so a stranger's comment costs no runner. This is a filter, not a permission check.
3. In the script: the comment is exactly the command, and the commenter's repository permission allows it. `GET repos/O/R/collaborators/USER/permission` returns the legacy `.permission` (`admin`, `write`, `read`, `none`); `maintain` and custom roles based on write show as `write`. A user who is not a collaborator returns `read` or `none`. A 404 means the account does not exist.
4. The PR is open, and its head branch is in this repository unless forks are meant to work.

Refuse a stranger with a reaction (`confused`) and no reply, because a reply per comment is spam. A person who may run it gets a reply that says why (closed PR, fork).

Keep `permissions: {}` at workflow level and grant each job what it needs. Split a cheap gate job (a sparse checkout of the scripts, API calls only) from the work job, which the gate starts through outputs. Never check out or run PR source in an `issue_comment` job. If the work runs the PR's built artifacts, say so: the real protection is who can start it, not the absence of PR code.

### Keep State In The Bot's Own Comment

Put a hidden marker at the top of the result comment, for example `<!-- tool head=SHA base=SHA status=running|done|failed -->`. The script reads it back to decide whether a request is new.

- Update only comments whose author is the workflow's bot (`github-actions[bot]`). A marker pasted into someone else's comment must never be edited.
- The run that writes the result finds its own comment by the marker (head and base), not "the newest bot comment", because a later request may have posted a newer one.
- Treat a request for the same commits as a repeat when the earlier status is `done`, or `running` for less than a stale window (longer than the run can take). After the window, a `running` comment is taken as dead and a new request starts again.
- Post each accepted request as a new comment at the bottom, so it is seen, and collapse the old ones instead of editing them in place. Collapse with GraphQL `minimizeComment` and `classifier: OUTDATED`. Collapse only comments newer than the previous bot comment (the older ones were collapsed already), and do not collapse a result whose run is still going, since that run is about to write there.
- Reactions and collapses are best-effort: catch the error and log a warning, so a missing permission never stops the work.
- Do the fallible lookups before posting the "running" comment. A failure after the post leaves a comment with no run behind it.

### Concurrency

- Use job-level groups. A workflow-level group would let an unrelated comment cancel a queued request.
- Serialize the gate per PR, so a second request sees the first one's `running` comment and counts as a repeat. Without that, two comments posted together both pass the duplicate check and start two runs, and one `running` comment is never updated.
- Group the work per PR head, so different heads run in parallel and the same head runs once.
- A group holds one running and one pending job. A third arrival replaces the pending one even with `cancel-in-progress: false`, so that request is lost. Say so, and tell people to ask again.
- Whether a job skipped by its `if` takes the group is not documented; do not rely on either answer without a test.

### Hand Results Between Jobs

Pass small results as job outputs (`needs.JOB.outputs.NAME`), or read a file written by the same job. An artifact uploaded seconds earlier may not be listed yet, so a download in the next job can miss it, and a script that treats "missing" as "failed" posts a false failure. An output from a skipped step is an empty string, not an error, so handle the empty case on purpose.

### Test It

1. Put the workflow on the fork's `main`, because the event uses the default branch's file.
2. Post real comments as yourself with a user token (`gh pr comment N --repo $R --body COMMAND`). A `GITHUB_TOKEN` comment would not start it.
3. Cover: the accepted path, a repeat after `done`, a repeat while `running`, a closed PR, a fork-origin PR, and two comments posted in quick succession.
4. You are `OWNER` on your fork, so a stranger's comment cannot be tested there. List it as not covered.
5. A fork has no OIDC token exchange and no S3, so a measurement that needs real builds ends at "no build yet". Report that as a limit.
6. Give the fork its own Slack channel variable, or leave it unset so nothing posts, so a fork run cannot reach a production channel.

## Bot Reviews On A PR

A review bot such as Cursor Bugbot reviews a commit, not a PR. A review has a `commit_id`, and the bot re-reviews on pushes. A clean review is silent, so a missing comment does not mean the review has not run.

- **Did it re-review the new head?** Look for the bot's check run on the head SHA (`commits/SHA/check-runs`, filter on the app slug) and for a review whose `commit_id` is that SHA. No check run after several minutes means it has not started. Many bots take a trigger comment (for example `bugbot run`); posting it is a PR comment, so ask first.
- **Read the findings.** `pulls/N/reviews/ID/comments` returns each finding with its path and line. The review body is mostly a footer.
- **Why a thread did not clear.** A thread is outdated only when the lines it is anchored to change. A fix in another file leaves it open, and it clears when the bot re-reviews and resolves it. Read the state through GraphQL:

  ```bash
  gh api graphql -f query='{repository(owner:"O",name:"R"){pullRequest(number:N){reviewThreads(first:50){nodes{isResolved isOutdated path line}}}}}'
  ```

- **Check a finding before fixing it.** Read the code and the claim. A finding can name a real defect and still misstate its effect, and the fix should address the defect, not the stated consequence.
- **Batch the fixes.** The bot re-reviews every push, and a fix can expose a new finding, so fix a round together and push once.
- Do not reply to or resolve a bot's thread on someone's behalf without being asked.

## Report

For a comment-triggered workflow, state which trigger path each test used (real comment, which account), which branch of the logic each case reached, and what the fork could not cover (stranger, OIDC, real builds, the concurrency edge). For a bot review, state the head SHA, whether the bot reviewed it, and which threads are resolved, outdated or open.
