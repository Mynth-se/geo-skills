# Fix what the brand's own old pages say

The single highest-return fix in most audits.

1. **List what AI gets wrong.** From the audit's trace step, take every disputed claim whose origin is the brand's own page. Add the wording of each outdated fact to `outdated_facts` in facts.json, with the correct value.
2. **Sweep the whole site**, not just cited pages:
   `python3 skills/geo-claims-audit/scripts/claim_scan.py --facts facts.json --site https://brand.com --csv own_hits.csv`
   Include the blog, knowledge base, help center, docs subdomains, old landing pages, PDFs that are text, and llms.txt.
3. **Write one list for the brand**: page, current sentence, replacement sentence (from the ground truth). Group by owner (marketing site, help center, docs) so each team gets its part.
4. **Change the sentence, keep the URL.** Old pages often carry links and citations. Deleting them loses those and leaves third-party copies as the only source. Update in place; redirect only if the page has no reason to exist.
5. **Prefer correction to deletion of history.** For a figure that changed, say what it is now ("more than 400 clinics") rather than leaving the old number with a note.
6. **Recheck live** before you report it fixed, and note the date in the findings log.
7. **Then chase the copies**: third-party pages that copied the old wording (correction requests), and directory profiles (claim and update).
8. **Watch the next runs.** The same wrong claim usually fades over a few weekly runs once the source changes. If it does not, look for another source.
