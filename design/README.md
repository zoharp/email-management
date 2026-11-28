# Daily Email Review App

Development handoff for a private Gmail productivity app. Start here, then read BUILD_SPEC.md and DATA_AND_LEARNING.md. NOVEMBER_2026_REVIEW.md is the real Inbox review baseline and contains private business and personal context. Use it only in an authorized development environment. Keep it out of the app repository, application logs, and public demos. Use a synthetic fixture for tests.

## Prompt for the development LLM

> Build the first working version of the app described in this package. Start with the Inbox review, then Gmail actions, tasks, and teachable recommendations. Follow the approval and message-selection rules in BUILD_SPEC.md. Use the mappings and verification tests in IMPLEMENTATION_PLAN.md. Treat the November review as private reference data. Use the glossary and learning records in DATA_AND_LEARNING.md to build the memory model. Make settings and rules editable from the UI. Implement a fake Gmail adapter and tests before enabling live writes. When a product decision needs my input, ask one short question and present options with a recommendation.

## Files

| File | Purpose |
|---|---|
| BUILD_SPEC.md | App behavior, screens, controls, review scope, and Gmail actions |
| DATA_AND_LEARNING.md | DB model, Markdown import/export, teaching, examples, and context retrieval |
| IMPLEMENTATION_PLAN.md | Architecture, implementation order, Gmail integration, and acceptance tests |
| NOVEMBER_2026_REVIEW.md | Detailed Inbox review, with one recommendation per included thread |

## November baseline

The review covers November through Nov 28, 2026 ET. It found 220 conversations with a matching Inbox message and excluded 16 whose latest message was already marked `0. Handled`. The final recommendations covered 204 conversations, including 17 reply drafts to consider, 43 follow-ups, 23 to keep in Inbox, 84 to move to `0. Handled`, and 37 to Trash. These were review recommendations. Treat current Gmail state as authoritative before applying any action. Use the historical policy above for reproducing the November baseline and the message-level rules in BUILD_SPEC.md for live Inbox eligibility.
