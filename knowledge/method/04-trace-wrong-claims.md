# 4. Trace wrong claims

The most valuable hour in an audit. Every wrong statement AI makes about the brand comes from somewhere, and where it comes from decides the fix.

## Steps
1. **Split answers into single claims.** "X has a free plan." "X only works for food companies." "X is hard to set up." Note engine, question, tone and cited URLs.
2. **Check each against the ground truth**, not against the site. Mark confirmed, or disputed with a reason: outdated (was true once), unsupported (nothing says it), wrong. Negative but true claims are confirmed: they are a content task, not an error.
3. **Open the pages the answer cited and read them.** A citation does not prove the claim came from that page. Write down only what the page actually says.
4. **Set the origin:**
   - **The brand's own page** still says it. Record URL and sentence.
   - **A third party** says it: directory, review site, listicle, a competitor's comparison page.
   - **Another company with a similar name**: the answer cites a domain that is not the brand's.
   - **No source**: the engine concluded it, often because a page was vague.
5. **Sweep the brand's whole site for the same wording**, so you also catch the pages AI has not cited yet.

## What we keep finding
In a three-month engagement, about half of all disputed claims traced back to the client's own older material (see the [case study](../case-studies/b2b-software-wrong-claims.md)). The same wrong figure came back in every weekly run until the page changed. One claim survived on two third-party pages after the original blog post was redirected: fix the source and then chase the copies.

## Fixes by origin
| Origin | Fix |
|---|---|
| Own page | Change the sentence, keep the URL. Send the brand one list: page, sentence, replacement. |
| Third party | Correction request with the exact sentence and a source ([templates](../../skills/geo-editorial-outreach/references/templates.md)). Profiles you can claim, fix yourself. |
| Similar-named company | State the difference explicitly: entity map, Organization schema with sameAs, About page. |
| No source | Publish a clear statement of the mechanism where the engine would look for it. Add a perception question that tests exactly that claim. |

Count a wrong claim once per run it appears in. Repetition across runs is what makes it a priority.
