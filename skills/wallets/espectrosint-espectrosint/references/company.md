# Company

## Order of work

1. Get the legal name and registration number. Trading names lead to the wrong record. The site's footer, terms, privacy policy or invoice usually has them.
2. Open the official registry of that country, below. Note the status, incorporation date, address, officers and last filing.
3. `python3 scripts/probe.py name "LEGAL NAME"` finds its LEI record, if it has one.
4. `python3 scripts/dork.py company "NAME"`, then run the searches: legal name for registries, trading name for press and people.
5. `python3 scripts/probe.py domain DOMAIN` on its site. Compare the domain's date with the company's.
6. For a grant, an investment or a large contract, read the latest annual accounts and the auditor's report, usually PDFs on the site or in the registry. Look for "going concern", lawsuits, and who signed.
7. Officers go to [person.md](person.md).

What an organisation publishes about itself is a claim. Write "according to its own site" next to the grade until a registry or an authority says the same. When the site and a filing name different directors, report both, with dates.

## Registries

These answered without a key when tested on 21 December 2026.

| Country | Search | Officers shown |
|---|---|---|
| United Kingdom | `find-and-update.company-information.service.gov.uk/search/companies?q=NAME` | Yes, with month and year of birth. `/search/officers?q=NAME` searches by person |
| France | `recherche-entreprises.api.gouv.fr/search?q=NAME` (JSON) | Yes |
| Norway | `data.brreg.no/enhetsregisteret/api/enheter?navn=NAME`, then `/enheter/NUMBER/roller` | Yes |
| Finland | `avoindata.prh.fi/opendata-ytj-api/v3/companies?name=NAME` | No |
| Czechia | `ares.gov.cz/ekonomicke-subjekty-v-be/rest/ekonomicke-subjekty/NUMBER` | No |
| Estonia | `ariregister.rik.ee/eng/api/autocomplete?q=NAME` | On the company page |
| Brazil | `brasilapi.com.br/api/cnpj/v1/NUMBER` | Yes |
| European Union, VAT number | `ec.europa.eu/taxation_customs/vies/rest-api/ms/COUNTRY/vat/NUMBER` (JSON) | No. Shows whether it is valid and, for many countries, the name and address |
| United States, SEC filers | `efts.sec.gov/LATEST/search-index?q="NAME"` | In the filings |

US companies register with a state; search that state's Secretary of State site. For other countries, [OpenCorporates](https://opencorporates.com) and [North Data](https://www.northdata.com) cover many registries but block scripts, so use a browser.

An empty answer from a registry can mean the wrong spelling or the wrong country. Search engines on these sites are literal: the French one finds nothing for `lichess` and one record for `lichess.org`, which is the legal name. Search a company you know is registered there before you write "not registered".

## Associations, charities and foundations

They are often missing from company registries, or listed there without officers.

| Country | Search |
|---|---|
| France | `journal-officiel-datadila.opendatasoft.com/api/explore/v2.1/catalog/datasets/jo_associations/records?where=search(*,"NAME")` gives the founding notice, the declared website and the accounts filed. The association's number starts with `W` |
| United Kingdom | [Charity register](https://register-of-charities.charitycommission.gov.uk/en/charity-search), with trustees and accounts |
| United States | `projects.propublica.org/nonprofits/api/v2/search.json?q=NAME` gives the EIN; `/organizations/EIN.json` on the same address gives yearly revenue and expenses. Its `organization` block can be a year ahead of `filings_with_data`. For the declared website, officers and audit status, open `www.charitynavigator.org/ein/EIN` |

Before a donation, check three things: that the payment page belongs to the entity in the register, whether that entity can issue a tax receipt in the donor's country, and whether a "friends of" charity abroad already accepts money. A company giving money should also ask for the invoice or receipt in the entity's legal name and confirm the bank details through a contact found in the register, because payment requests get forged.

## Who owns it

- UK "people with significant control", France's officer list and Brazil's `qsa` field name people directly. Most countries don't publish ultimate owners.
- GLEIF lists parent companies for firms with an LEI. When it has no parent on record, that means none was reported.
- The [ICIJ Offshore Leaks database](https://offshoreleaks.icij.org) covers several leaked archives. It blocks scripts. Being listed isn't evidence of wrongdoing, and names collide often.
- Check the company and its officers at [OpenSanctions](https://www.opensanctions.org/search/). It answers a name it doesn't have with other names, so read each one, in a browser: scripts get the page without the results. Then confirm at the source: [OFAC](https://sanctionssearch.ofac.treas.gov) or the [UK list](https://search-uk-sanctions-list.service.gov.uk).

## Signing a contract with it

- **Which entity.** Groups keep dormant companies with the brand's name, so read the status and the accounts of the one you are about to name. The terms page of each brand usually states the company behind it, and several brands can share one.
- **Their terms.** Check what they cover. Large buyers often have one set for goods they resell and another for everything else.
- **How they pay.** In the UK, large companies report it at `check-payment-practices.service.gov.uk`. Take the newest report.
- **Charges.** Describe a charge from the registry's own page for it. Accounts often summarise it loosely.
- **Who signs.** The registry doesn't show it. Ask for written confirmation of the signer's authority.

## Is it legitimate?

Weigh these together. No single one decides it.

| Worrying | Why |
|---|---|
| The number on the site belongs to another company, or to none | Copied from a real firm. Match name, number and address |
| Domain registered recently, company claims many years | The history is invented |
| Claims a licence the regulator doesn't list | Search the regulator's own register, and compare the phone and site listed there with the ones you were given |
| Dissolved, or accounts overdue | It may no longer trade |
| Staff photos appear elsewhere in a reverse search | The team is invented |
| Reviews all posted within a few days | Bought |
| Payment asked to a person, to another company or in crypto | The company on the contract isn't the one being paid |

A shared address with hundreds of firms is normal for registered-office services, and a young company isn't a fake one. Cloned firms are the hardest case: every record is real and belongs to somebody else. Contact details from the regulator or registry settle it.
