---
name: testable-requirements
description: Write user stories, priorities and acceptance checks that two people would accept and reject in the same way.
---

# Requirements that can be tested

1. Form: "As a <person>, I <do something>, so that <result>". The result is what decides if the feature is worth making.
2. Two to four checks for each: the normal case with real values, one error, one empty or limit case. Values, not adjectives:
   "in the first screen", "under 2 seconds with 500 rows", never "fast" or "intuitive".
3. One behaviour per requirement. An "and" in the title is usually two.
4. Say what the user sees when it fails and how they continue.
5. Priority: must (the path breaks without it), should (it hurts, there is a workaround), not now. If everything is a must,
   nothing has been decided.
6. Data: which fields, which are obligatory, who can see them, when they are deleted. Ask for the minimum of personal data.
7. Explicit exclusions prevent more work than any other line of the document.
