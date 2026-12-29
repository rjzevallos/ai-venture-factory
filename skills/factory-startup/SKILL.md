---
name: factory-startup
description: Research a business idea and turn it into a testable business case - customers, demand, alternatives, business model, riskiest assumption - with every fact tied to a source. Use for market research, competitor analysis, "is this idea worth it?", lean canvas, market size, or before deciding what a new product must do.
license: Apache-2.0
compatibility: Needs an agent with web search for the research part.
metadata:
  author: rjzevallos
  version: "1.0.0"
---

# Startup: market research and business case

The result is a decision with evidence, not a long document. If the evidence is weak, the decision is "test this first".

## Inputs

- The idea in the founder's words.
- Optional: country, budget, what the founder already knows about the customers.

## Steps

1. **Question.** Write what has to be decided and what would make the answer "no".
2. **Sources.** Two or three searches: the need, the alternatives, how it is made and sold. Keep 3-6 sources that say something
   concrete. Copy a verbatim excerpt of each, with title, URL and date. Prefer official statistics, prices on the seller's own page
   and complaints of real users over articles that rank "the 10 best". Give each one an id: e1, e2...
3. **Customers and demand**: [references/market-research.md](references/market-research.md).
4. **Alternatives**: [references/competitors.md](references/competitors.md). "Doing nothing" and a spreadsheet are alternatives too.
5. **Business model and risks**: [references/business-model.md](references/business-model.md).
6. **Riskiest assumption.** The one that, if false, ends the project. Design the cheapest test that can prove it false, with a
   number to pass or fail before you run it.

## Output

`research.md`: the decision in the first two lines; then need, customers, alternatives, model and risks as short claims:

```markdown
- Workshops lose bookings by phone outside opening hours [e2]
- They would pay 40-60 EUR a month (assumption: no source found; test T1)
```

## Acceptance criteria

- Every claim ends with a source id or the word "assumption".
- No figure without a source. A market size is a cited number or it is absent.
- Competitors appear in the sources by name; none is remembered from training.
- There is one riskiest assumption, and a test with a threshold.

## Example

"A B2B SaaS to automate appointments of car repair workshops."

Need: missed calls and no-shows [e1]. Alternatives: the phone, a paper diary, general booking tools [e3], management programs with a
booking module [e4]. Riskiest assumption: workshops accept that customers choose the slot, because the length of a repair is unknown.
Test: ten workshops offer only fixed-length services online for two weeks; pass if six keep it on.
