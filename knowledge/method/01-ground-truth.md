# 1. Ground truth

Before you measure anything, write down what is true about the brand and in which words. Every later step depends on it.

**Why it comes first.** You will judge AI answers as right or wrong. Judged against what? Not the brand's website: in our work the website was the most common source of the wrong answers. Old blog posts, a knowledge base nobody maintains, a pricing page from two plans ago, last year's tagline in llms.txt. The engines read all of it. If you check answers against the live site, you approve the errors.

**What goes into it** (`facts.json`, template in `skills/geo-ground-truth/references/`):

- Descriptions in four lengths (one line, about 35, 60 and 120 words). The same company in each, so a reader who meets two profiles sees one brand. The short one starts with the brand name.
- Facts that may be cited, each with a public source. The list is exhaustive: a number not on it is not cleared, wherever else it appears.
- Customer and partner names that may be used. Public elsewhere does not mean cleared.
- Claims the brand never makes: superlatives, certification and compliance language it cannot back, past-tense assurance for something still in progress, speed and effort promises, "AI-powered" as a headline when AI is not what produces the result.
- Outdated figures still in circulation, with the correct value. These drive the sweeps that find old pages.
- Competitors with domains, segments, markets, current prices, profiles, the questions buyers ask in deals.
- Who approves what. Text taken word for word from the approved descriptions, with listed facts only, needs no approval. New figures, new names, comparisons and article drafts do.

**How to get it.** Ask the owner five things: how they describe the company in their own words; their closest competitors and what concretely differs; the questions buyers ask in real deals; how they describe their method or data; what they do not want to be associated with. Rough notes are fine. You turn them into the file, they sign off.

**Correct with the mechanism.** When AI says "the figures are just averages", the fix is a sentence that explains how the figures are produced, not "that is false". Denials get ignored; explanations get quoted.
