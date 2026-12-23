# Phone number

No open source reliably maps a phone number to its owner. What works is finding pages where the owner, or somebody they annoyed, published it.

## Order of work

1. Get the country code. Without it the number is ambiguous; ask, or infer from where the user got it and say that you did.
2. `python3 scripts/dork.py phone "+44 20 7887 8888"`. Type it with the spacing people use in that country, because the script keeps it for the national form.
3. Run all three forms it prints, national first. In our tests the national form found all five numbers and the international form missed one.
4. `python3 scripts/dork.py check "NUMBER" URL URL`. It matches digits with any spacing and rejects a number that only contains yours. Skip this step and you will cite pages that share seven digits with your target.

## What the number says

- **Country and type.** The prefix usually tells mobile, landline, toll-free or premium apart. Look up the national numbering plan; don't guess from memory.
- **Region.** Landline area codes point to a region. Mobile numbers do in some countries, but people move and keep the number.
- **Carrier.** A prefix shows the carrier it was first assigned to. Portability makes that stale, so write "originally assigned to".
- **Virtual numbers.** Internet numbers are cheap and look like local ones. A local prefix doesn't place the caller in that city.
- **Recycling.** Carriers reassign numbers, in the United States after as little as 45 days. An old page may describe an earlier owner. Compare the page's date with the user's contact.

## Reading the results

- A business that prints the number on its own site is good evidence. Check that the site is the real one.
- Caller-report sites show complaints. Several detailed, recent complaints of the same story mean something; a lone "scam!!" doesn't. Many of those sites generate a page for every possible number, so an empty page isn't a report.
- Classified ads are often the richest hit: a first name, a city, a second handle.
- Caller ID can be forged. "This number belongs to X" and "X called you" are separate findings with separate grades, and open sources can only settle the first. Tell the user to contact X through the number on its own site.

## Don't

- Add the number to a phone's contacts to see which apps recognise it, or import it into a social network. That needs an account and can alert the owner.
- Use caller-ID apps that ask for the user's address book. They upload everyone in it.
- Start a password recovery to read the masked email or name.
- Call or text.
