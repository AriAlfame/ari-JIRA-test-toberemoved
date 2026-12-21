# Conventions

## Content
- AI writes the jokes as part of the work, in Finnish and English, family friendly at dad-joke level: no politics, religion, swearing or meanness about any group. (found: Confluence spec page 2058944517 v2, general rules)
- A person approves each new joke list before its ticket merges, so tickets that add jokes are reviewed before merge. (you)

## Browsers
- Latest Chrome, Firefox and Safari are enough; no old browsers. Manual checks run in Chrome at least. (found: Confluence spec page 2058944517 v2, general rules; page 2058649604 v1, Testing)

## Dependencies
- No dependencies; nobody adds one. (found: Confluence spec page 2058944517 v2, general rules)

## Configuration
- No configuration or secrets; user settings live only in the browser's localStorage. (found: Confluence spec page 2058944517 v2, not in scope)

## Errors
- No error popups; when storage or the clipboard fails, fall back to the defaults or hide the feature without a message. (found: Confluence spec page 2058944517 v2, chapters 2 and 5)

## Testing
- No test framework; each chapter's Done when list is checked manually and the browser console must be clean. These lists are the acceptance criteria. (found: Confluence spec page 2058944517 v2, not in scope; page 2058649604 v1, Testing)
- The one automated check is a standard-library Python smoke script that writes a JUnit XML report; it tests only structure (no external URLs, one app file, required constants) and a chapter may extend it with a structural check but never adds a dependency. (lead's call)
- New structural smoke checks may be tiny functions registered as named cases in the existing runner, containing plain assertions and minimal local text selection; assertion failures use the existing JUnit reporting path. Short bounded regex or split operations may select the known joke and text sections, count string entries, and compare complete text-key sets. No general JS or CSS parser, joke-policy filter, mutation test, test of tests, or dependency is added. (you: recommended)
- Code review checks implementation against the behavioural criteria. Human Chrome checks and joke approval are performed at the human merge review and remain explicitly pending until then; automated stages must not invent evidence of that approval or try to prove it with a smoke test. (lead's call)
- The new smoke-case rules are forward-looking; the existing runner and unrelated legacy cases stay unchanged in the English epic. A general cleanup of legacy smoke checks is separate work. (found: Epic 13 testing decisions explicitly leave existing smoke machinery alone)
