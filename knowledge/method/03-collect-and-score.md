# 3. Collect and score

## Collect
- **Several engines.** ChatGPT, Gemini, Perplexity, Claude, Copilot and Google's AI answers lean on different sources and disagree often. One engine is an anecdote.
- **Search on.** Users mostly get answers grounded in live web results with citations. Measure that, not the bare model.
- **Clean context.** Fresh chat, logged out or temporary, no memory. History and personalisation change answers.
- **More than one sample.** Ask the most important questions three times. If the brand appears in one of three, that is the honest number, and it tells you how noisy the next comparison will be.
- **Keep the raw answers.** You will want to reread them, quote them and trace them.

APIs with web search (scriptable), Claude Code from an empty folder (no key needed), and pasting answers from the apps all work. They approximate what a user sees; use the same route every time so runs stay comparable.

## Score: three different things
1. **Named.** The brand appears in the answer.
2. **Recommended.** The answer puts it forward: top pick or explicit recommendation, or one of the options in a list. We split this into *top pick* and *listed*.
3. **Cited.** The answer links to the brand's own pages.

A brand can be named and not recommended ("tools like A, B and C exist; for your case, go with A"), named only negatively ("avoid C unless..."), cited without being named (its guide explains the topic, a competitor gets the recommendation), or recommended without being cited (the engine trusts third-party pages about it). Each pattern has a different fix. A single visibility score hides all of them.

Also record:
- **Position** when named (first, second...).
- **Share of voice** against each competitor.
- **Names you are not tracking.** Engines often recommend a competitor nobody in the room considered. Check the list items across answers.
- **Questions where nobody is named.** Open field: the first clear, specific page can own it.
- **Sources** of every answer, sorted into classes: own site, competitor, review platform, directory, listicle, editorial, Reddit and forums, reference. That is [the next step](05-why-competitors-win.md).

Report mentions and citations. Do not invent a composite score per engine; it cannot be checked and it hides what to do.
