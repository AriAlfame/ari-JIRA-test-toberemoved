# Joke generator

Open `jokes.html` directly in a browser to view the page from the file system.

To preview it with a static file server, run `python3 -m http.server 8000` from
the repository root, then open <http://localhost:8000/jokes.html>.

Run the structural smoke check with `python3 tests/smoke.py`. It writes the
JUnit report to `test-report.xml` in the repository root. To check another HTML
file, pass its path: `python3 tests/smoke.py path/to/page.html`.

The page provides FI and EN controls in the top-right corner. It starts in
Finnish unless a supported language choice was previously saved in
`localStorage` under `jokeGenerator.settings`; selecting a language updates the
title, next-joke button, displayed joke, and active control immediately. The
choice is saved as JSON. If saved settings are missing, invalid, unsupported,
or inaccessible, the page falls back to Finnish; storage failures do not prevent
using the page.

The smoke check verifies source structure and selected data properties: the
Finnish joke list's count, duplicates, line-break shape, and word-stem guard;
English joke data; matching Finnish and English text keys; and the presence of
language controls, language-keyed joke lookup, handlers, and settings
read/write. These checks do not execute the page or prove that switching,
rendering, persistence, random selection, or storage error handling works.

The following human merge checks in Chrome on the local file are pending; do
not treat structural smoke checks as a substitute:

Human approval of the new English joke list by a person at human merge review is
also pending. Structural checks are not content approval, and this approval is
not required before opening the delivery pull request.

- On first opening without a saved choice, verify the Finnish joke, title
  “Vitsigeneraattori,” next button “Seuraava vitsi,” and active FI control.
- Verify FI → EN → FI updates the displayed joke, title, next-button text, and
  active control each time.
- Select EN, click Next repeatedly, and confirm English jokes do not repeat
  consecutively; verify the one-joke case may repeat.
- Select EN, close and reopen the file, and confirm the first render is English
  with EN active and the saved JSON language is `en`.
- Check missing, invalid, and unsupported saved settings, plus blocked storage
  reads and writes: Finnish is the fallback where no readable supported choice
  exists, the page remains usable, and there is no popup or uncaught console
  error.
- Confirm the title and joke layout, narrow-screen wrapping, and clean console.

## Manual Chrome checks

- In a desktop-size window, confirm the title is at the top, the joke is
  centred in the middle in a large font, and the button is below it.
- At 375 px wide, confirm there is no horizontal scrollbar and all text is
  visible.
- At 375 px wide, show the longest joke and confirm it wraps inside the screen.
