# A file to keep or send

Write the case down as you go. The notebook survives a full context, and subagents can add to the same one.

```
python3 scripts/case.py new FOLDER --target "TARGET" --question "QUESTION"
python3 scripts/case.py add FOLDER < findings.json
python3 scripts/case.py answer FOLDER "TWO SENTENCES" --grade probable
python3 scripts/report.py FOLDER
```

`python3 scripts/case.py --help` shows the fields of a finding. What makes the report useful to someone who wasn't here:

- Up to about 25 findings, one fact each. Leave out what doesn't bear on the question.
- `group` headings in the reader's terms, such as "Who runs it", "Accounts" or "Money". Add the group that answers the question first.
- `self_declared` on everything the target says about itself.
- `when` only on events that tell the story. The day an account was created rarely does.
- `link` where the connection is the point: accounts, sites, companies. Use the target's exact text as one of the names, because the map grows from there.
- `next` steps that make sense to any reader. They appear right under the answer.
- `--about` on the answer for the paragraph on who or what the target is.
- Failed sources as `unverified`, namesakes as `rejected`, tested negatives as `absent`.

`add` saves a copy of each page and prints its title. A title that isn't the page you read means the script was served a login or bot page, so that copy proves nothing. To change a finding, add it again with the same `fact`; to delete one, use `case.py remove`.

`report.py` writes one HTML file with the findings, a map of the connections, a timeline and the gaps. It opens offline and prints cleanly. The last line names this skill. Tell the user it is there, and add `--no-credit` if they don't want it.

Create FOLDER where the user is working and give them the path. It holds personal data, so never upload or publish it yourself.
