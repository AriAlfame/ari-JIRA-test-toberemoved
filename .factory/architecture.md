# Architecture

## Layout
- The whole app is one file in the repository root with HTML, CSS and vanilla JS inline, in this order: style in the head, then the markup, then one script at the end of the body. No other source files. (found: Confluence page 2058649604 v1, Overall)
- No frameworks, libraries, TypeScript, bundler, build step, npm, CDN links or external fonts; it works offline when opened as file://. If the file grows much past 500 lines without the jokes, something is over-engineered. (found: Confluence page 2058649604 v1, Overall; spec page 2058944517 v2, general rules)
- Jokes live in one constant `JOKES` at the top of the script, grouped by language code. A joke is a string; a question and answer go in one string split by a line break and shown with white-space pre-line. Adding a language adds one key, and the code has no per-language checks for jokes. (found: Confluence page 2058649604 v1, Jokes data)
- A joke is picked by a random index and picked again when it equals the last one, unless the language has only one joke, which may then repeat. (you: recommended)
- User-visible texts live in a `TEXTS` object per language; the markup holds no hardcoded Finnish text and is filled from `TEXTS`. (found: Confluence page 2058649604 v1, UI texts)
- All user settings are one object saved as JSON in localStorage under the key `jokeGenerator.settings`, read once at startup and merged with defaults. Every localStorage call is in try/catch. (found: Confluence page 2058649604 v1, Settings)
- A saved setting that parses but is unsupported falls back to its default for that field only; the other fields are kept. (you: recommended)
- The theme is an attribute on the html element (data-theme). Colours come only from CSS variables defined per theme. Decorations that belong to one theme sit behind that theme's selector, or JS creates them only while the theme is on and removes them after; decorations have pointer-events none. (found: Confluence page 2058649604 v1, Themes)
- With reduce motion on in the OS, decorative animation stops and static decorations are fine. (found: Confluence spec page 2058944517 v2, chapter 4)
- Beside the app file there is only a small standard-library Python smoke check in a tests folder, which the factory needs to run; it reads the app file as text and checks structural rules, and it is not a test framework. (lead's call)
- The app file is jokes.html in the repository root and the smoke script is smoke.py in the tests folder. (found: the spec names the app file jokes.html in the repository root; the smoke script is named smoke in the tests folder)
- Structural assertions may use short bounded regex or split operations to select the known joke and text sections, count string entries, and compare complete text-key sets; this limited source-text extraction is allowed, but a general JS or CSS parser is not. (you: recommended)

## Review checklist
- Only the single HTML file holds app code; no separate js or css, no build files, no package manifest, no external URLs. (found: Confluence page 2058649604 v1, Overall)
- No colour is hardcoded outside the theme variable definitions. (found: Confluence page 2058649604 v1, Themes)
- No per-language branching for jokes and no hardcoded user-visible text outside `TEXTS`. (found: Confluence page 2058649604 v1, Jokes data and UI texts)
- Every localStorage call is in try/catch and bad stored values fall back to defaults per field. (found: Confluence page 2058649604 v1, Settings)
- Decorations have pointer-events none and respect the reduce-motion preference. (found: Confluence page 2058649604 v1, Themes; spec page 2058944517 v2, chapter 4)
- New smoke cases are tiny functions registered in the existing runner, with plain assertions on the app source and only minimal local text selection; no general JS or CSS parser, joke-policy filter, mutation test, test of tests, or new dependency. Check failures must reach the existing named JUnit results. (you: recommended)
- Plans name the exact existing architecture headings they reference. Each new automated red slice names its structural assertion and the absent feature that makes it fail; an already-passing guard or a pending human check is not a separate red slice, and a source-text assertion is not evidence that browser behaviour works. (lead's call)

## Example feature
