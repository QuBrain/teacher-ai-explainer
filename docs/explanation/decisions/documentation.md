# Decisions: documentation

Explanation. Each entry is one decision and the reason for it; a comment cites the number and stops. Index: [decisions.md](../decisions.md).

### D8 A comment is one line

A comment says what the code is, or names the decision it implements. Rationale, alternatives and mechanism live in the module's README, which the comment may cite. Long comments drift out of step with the code underneath them, and nobody reviews the prose once it is inside the source.

### D9 No artificial line breaks

A paragraph is one line, a bullet is one line, and the editor wraps it. A hard-wrapped paragraph reflows when one word changes, so a one-word fix arrives as six changed lines with the real edit hidden among them. Break a line only where the break carries meaning: list items, table rows, headings, fenced code.

### D10 A document is one Diataxis type

Reference answers "what is the interface", how-to answers "how do I do this one thing", explanation answers "why is it shaped this way", tutorial teaches from nothing. A document that is two types is two documents, and the reader cannot tell which part is which.

### D11 Reading time is a budget

Under 3 minutes is the target and 10 minutes is the maximum, which at roughly 200 words a minute is 600 and 2,000 words. A document over the limit is split by type or by audience, or cut. Length is not thoroughness: a fact that would not change what the reader does next does not go in.

### D12 A fact has one home

Everywhere else links to it. Two documents explaining the same decision drift apart, and the reader cannot tell which is current. So the port table lives in [configuration.md](../../reference/configuration.md), the severity policy in [annotations.md](../../reference/annotations.md), and the KaTeX override in [D29](frontend.md).

### D13 The machine-checkable rules are checked

`utils/check_docs.py` fails a comment block that is not one line, a multi-line docstring, and a document over 2,000 words. It runs in `just check` and in the `Layout` CI job. Diataxis types, "say it once" and plain language are review rules: no test decides them, and claiming otherwise would make the test suite look thorough while nothing verified those claims.
