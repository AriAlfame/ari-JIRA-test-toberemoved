# Joke generator

Open `jokes.html` directly in a browser to view the page from the file system.

To preview it with a static file server, run `python3 -m http.server 8000` from
the repository root, then open <http://localhost:8000/jokes.html>.

Run the structural smoke check with `python3 tests/smoke.py`. It writes the
JUnit report to `test-report.xml` in the repository root. To check another HTML
file, pass its path: `python3 tests/smoke.py path/to/page.html`.
