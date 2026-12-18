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
- A ticket may add to the smoke check only plain asserts on the page text; no helper rules, parsers or tests of tests. (you: recommended)
