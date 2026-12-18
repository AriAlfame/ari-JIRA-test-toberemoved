# Joke generator

Open `jokes.html` directly in a browser to view the page from the file system.

To preview it with a static file server, run `python3 -m http.server 8000` from
the repository root, then open <http://localhost:8000/jokes.html>.

Run the structural smoke check with `python3 tests/smoke.py`. It writes the
JUnit report to `test-report.xml` in the repository root. To check another HTML
file, pass its path: `python3 tests/smoke.py path/to/page.html`.

The smoke check verifies the Finnish joke list's count, duplicates, line-break
shape, and word-stem guard. It also checks that `JOKES.en` has at least 20
string entries and that `TEXTS.en` has the same complete set of keys as
`TEXTS.fi`. The page remains Finnish; there is no language switch.

At merge review, manually check in Chrome that clicking “Seuraava vitsi” 30
times never repeats the same joke twice in a row, and that a
question-and-answer joke appears on two lines. The English collections are not
shown in the UI: inspect `JOKES.en` and `TEXTS.en` through DevTools, confirm the
English UI values are “Joke generator” and “Next joke”, read the entire English
joke list for politics, religion, swearing, or meanness about any group, then
approve it. This Chrome/DevTools review is pending until a person completes it.

## Manual Chrome checks

- In a desktop-size window, confirm the title is at the top, the joke is
  centred in the middle in a large font, and the button is below it.
- At 375 px wide, confirm there is no horizontal scrollbar and all text is
  visible.
- At 375 px wide, show the longest joke and confirm it wraps inside the screen.
