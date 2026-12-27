# Contributing

Start with one small synthetic example of a scorer that passes a wrong output. Include the intended contract, a known-good output, one edited version and why the distinction matters. Please omit customer traces, real account data and credentials.

For new operators, include a case where the edit should apply and a case where it should not. Keep mutations deterministic and independent. Do not call a model or invoke an actual agent tool.

Run `python -m unittest discover -s tests -v` and the invoice example in the README. Changes to the sample study should include a reproducible command and explain any change to the checked-in counts.
