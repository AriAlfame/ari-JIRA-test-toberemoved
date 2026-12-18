"""Structural smoke check for the joke generator. Standard library only.

Usage: python3 tests/smoke.py [path-to-html]
Writes a JUnit XML report to test-report.xml in the repository root.
"""
import re
import sys
import time
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "jokes.html"
REPORT = ROOT / "test-report.xml"

SKIP_DIRS = {".git", ".factory", "tests", "__pycache__"}
SOURCE_SUFFIXES = {".html", ".htm", ".js", ".mjs", ".css", ".ts", ".jsx", ".tsx"}


def markup_only(text):
    """The text without script and style blocks."""
    text = re.sub(r"<script\b.*?</script>", "", text, flags=re.S | re.I)
    return re.sub(r"<style\b.*?</style>", "", text, flags=re.S | re.I)


def rule_no_external_urls(text):
    m = re.search(r"(?:https?:)?//[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+[^\s\"'<>)]*", text)
    if m:
        return f"external URL found: {m.group(0)}"


def rule_single_app_file(text):
    if not APP.is_file():
        return "jokes.html is missing from the repository root"
    extra = []
    for p in ROOT.rglob("*"):
        rel = p.relative_to(ROOT)
        if not p.is_file() or SKIP_DIRS & set(rel.parts):
            continue
        if p.suffix.lower() in SOURCE_SUFFIXES and rel != Path("jokes.html"):
            extra.append(str(rel))
    if extra:
        return "other source files found: " + ", ".join(extra)


def rule_constants(text):
    missing = [
        name
        for name, pat in [
            ("JOKES", r"\bconst\s+JOKES\s*="),
            ("TEXTS", r"\bconst\s+TEXTS\s*="),
            ("storage key jokeGenerator.settings", r"jokeGenerator\.settings"),
            ("DEFAULT_SETTINGS", r"\bconst\s+DEFAULT_SETTINGS\s*="),
        ]
        if not re.search(pat, text)
    ]
    if missing:
        return "missing constants: " + ", ".join(missing)


def rule_layout(text):
    style = re.search(r"<style\b", text, re.I)
    head_end = re.search(r"</head>", text, re.I)
    body = re.search(r"<body\b", text, re.I)
    body_end = re.search(r"</body>", text, re.I)
    scripts = list(re.finditer(r"<script\b", text, re.I))
    if not (style and head_end and body and body_end):
        return "style element, head or body is missing"
    if not style.start() < head_end.start() < body.start():
        return "style element is not in the head"
    if len(scripts) != 1:
        return f"expected exactly one script element, found {len(scripts)}"
    s = scripts[0]
    if not body.start() < s.start() < body_end.start():
        return "script is not inside the body"
    after = text[s.start():body_end.start()].split("</script>", 1)[1]
    if re.search(r"<[a-zA-Z]", after):
        return "script is not the last element of the body"
    before = text[body.start():s.start()].split(">", 1)[1]
    if not re.search(r"<[a-zA-Z]", before):
        return "no markup between body start and script"


def rule_no_finnish(text):
    markup = markup_only(text)
    if re.search(r"[äöåÄÖÅ]", markup):
        return "Finnish characters found in markup"
    m = re.search(r"\b(vitsi\w*|seuraava|generaattori\w*|asetukset|kieli|teema)\b", markup, re.I)
    if m:
        return f"Finnish word found in markup: {m.group(0)}"


def rule_no_hardcoded_text(text):
    markup = re.sub(r"<!--.*?-->", "", markup_only(text), flags=re.S)
    m = re.search(r"<title\b[^>]*>\s*([^<\s][^<]*)</title>", markup, re.I)
    if m:
        return f"hardcoded title text: {m.group(1).strip()}"
    body = re.search(r"<body\b.*", markup, re.S | re.I)
    m = re.search(r">\s*([^<\s][^<]*)<", body.group(0) if body else "")
    if m:
        return f"hardcoded text in body markup: {m.group(1).strip()}"
    m = re.search(r"\b(?:aria-label|alt|placeholder|title)\s*=\s*[\"']\s*[^\"'\s]", markup, re.I)
    if m:
        return f"hardcoded text in attribute: {m.group(0)}"


def script_of(text):
    m = re.search(r"<script\b[^>]*>(.*)</script>", text, re.S | re.I)
    return m.group(1) if m else ""


SKIP = "skip"

DOM_SHIM = """
var __errors = [];
var console = { error: function (m) { __errors.push(String(m)); }, log: function () {}, warn: function () {} };
var __els = {};
function __el(id) {
  var l = [];
  return { id: id, textContent: "", style: {},
    addEventListener: function (t, f) { if (t === "click") l.push(f); },
    click: function () { l.forEach(function (f) { f({}); }); } };
}
var document = {
  title: "",
  getElementById: function (id) { return __els[id] || (__els[id] = __el(id)); },
  documentElement: { setAttribute: function () {}, dataset: {} }
};
var window = { addEventListener: function () {} };
"""


def run_page(text, randoms, clicks):
    """Run the page script in node with a tiny DOM stand-in and a finite Math.random sequence.

    Returns the shown jokes (after load, then after each click), or SKIP without node.
    """
    import json
    import shutil
    import subprocess

    node = shutil.which("node")
    if not node:
        return SKIP, None
    # Once the sequence runs out, the stub returns a value that differs from the last index.
    program = (
        DOM_SHIM
        + "var __seq = %s, __i = 0;" % json.dumps(randoms)
        + "Math.random = function () { return __i < __seq.length ? __seq[__i++] : (__i++ % 2 ? 0.1 : 0.6); };"
        + script_of(text)
        + ";var __shown = [document.getElementById('joke').textContent];"
        + "for (var n = 0; n < %d; n++) { document.getElementById('next').click();"
        % clicks
        + " __shown.push(document.getElementById('joke').textContent); }"
        + "process.stdout.write(JSON.stringify({shown: __shown, errors: __errors,"
        + " title: document.getElementById('title').textContent,"
        + " button: document.getElementById('next').textContent,"
        + " jokes: JOKES.fi}));"
    )
    try:
        r = subprocess.run([node, "-"], input=program, capture_output=True, text=True, timeout=30)
    except Exception as e:
        return f"could not run node: {e}", None
    if r.returncode != 0:
        return f"page script failed to run: {r.stderr.strip()[:300]}", None
    return None, json.loads(r.stdout)


def rule_page_shows_joke_on_load(text):
    script = script_of(text)
    if not re.search(r"\bconst\s+JOKES\s*=\s*\{[^;]*?\bfi\s*:\s*\[", script, re.S):
        return "JOKES has no Finnish list"
    start = re.search(r"function\s+start\s*\(\)\s*\{(.*?)\n\}", script, re.S)
    if not start:
        return "no start function"
    body = start.group(1)
    for what, pat in [
        ("title from TEXTS", r"getElementById\(\"title\"\)\.textContent\s*=\s*texts\.title"),
        ("button from TEXTS", r"getElementById\(\"next\"\)\.textContent\s*=\s*texts\.next"),
        ("texts read from TEXTS", r"texts\s*=\s*TEXTS\["),
        ("jokes read from JOKES", r"jokes\s*=\s*JOKES\["),
        ("joke set with textContent", r"joke\.textContent\s*=\s*jokes\["),
    ]:
        if not re.search(pat, body):
            return f"start does not fill {what}"
    if not re.search(r"^\s*showJoke\(\);", body, re.M):
        return "start does not show a joke without a click"
    if not re.search(r"^start\(\);", script, re.M):
        return "start is never called"
    err, run = run_page(text, [0.5], 0)
    if err:
        return err
    if run["title"] != "Vitsigeneraattori" or run["button"] != "Seuraava vitsi":
        return f"title or button wrong: {run['title']!r}, {run['button']!r}"
    if run["shown"][0] not in run["jokes"]:
        return f"joke shown on load is not from JOKES.fi: {run['shown'][0]!r}"
    if run["errors"]:
        return f"console errors: {run['errors']}"


def rule_next_button_shows_a_different_joke(text):
    script = script_of(text)
    picker = re.search(r"function\s+pickIndex\s*\(\s*length\s*,\s*last\s*\)\s*\{(.*?)\n\}", script, re.S)
    if not picker:
        return "no pickIndex(length, last) function"
    pb = picker.group(1)
    if not re.search(r"while\s*\([^)]*index\s*===\s*last", pb):
        return "picker does not pick again when the index equals the last one"
    if not re.search(r"length\s*>\s*1", pb):
        return "picker may loop forever with a single joke"
    if not re.search(r"getElementById\(\"next\"\)\.addEventListener\(\"click\",\s*showJoke\)", script):
        return "the next button has no click handler that shows a joke"
    if not re.search(r"last\s*=\s*pickIndex\(\s*jokes\.length\s*,\s*last\s*\)", script):
        return "showJoke does not pass the last index to the picker"
    # Load picks index 0; each click first collides with the last index, then re-picks.
    cycle = [(0.0, 0.5), (0.5, 0.9), (0.9, 0.0)]
    randoms = [0.0]
    for i in range(10):
        randoms += cycle[i % 3]
    err, run = run_page(text, randoms, 10)
    if err:
        return err
    shown = run["shown"]
    for n in range(1, 11):
        if shown[n] not in run["jokes"]:
            return f"click {n} shows no joke from JOKES.fi: {shown[n]!r}"
        if shown[n] == shown[n - 1]:
            return f"click {n} shows the same joke as before: {shown[n]!r}"
    if run["errors"]:
        return f"console errors: {run['errors']}"


def rule_joke_list_and_markup_text(text):
    block = re.search(r"\bconst\s+JOKES\s*=\s*\{.*?\bfi\s*:\s*\[(.*?)\]", text, re.S)
    if not block:
        return "JOKES has no Finnish list"
    items = [i[1:-1] for i in re.findall(r'"(?:[^"\\]|\\.)*"', block.group(1))]
    if len(items) < 3:
        return f"expected at least 3 Finnish jokes, found {len(items)}"
    if any(not i.strip() for i in items):
        return "empty joke in the Finnish list"
    if len(set(items)) != len(items):
        return "duplicate joke in the Finnish list"
    markup = markup_only(text)
    for shown in ("Vitsigeneraattori", "Seuraava vitsi"):
        if shown in markup:
            return f"text {shown!r} is written in the markup"


def rule_joke_list_rule_catches_bad_files(text):
    """The joke list rule accepts the app and rejects a duplicate joke and title or button text in the markup."""
    if rule_joke_list_and_markup_text(text):
        return f"the rule rejects the app itself: {rule_joke_list_and_markup_text(text)}"
    block = re.search(r"\bfi\s*:\s*\[(.*?)\]", text, re.S)
    if not block:
        return "no fi list in JOKES to build a duplicate from"
    items = re.findall(r'"(?:[^"\\]|\\.)*"', block.group(1))
    if len(items) < 2:
        return "need at least two jokes to build a duplicate from"
    bad = {
        "duplicated joke": text.replace(items[-1], items[0], 1),
        "title text in markup": text.replace(
            '<h1 id="title"></h1>', '<h1 id="title">Vitsigeneraattori</h1>', 1
        ),
        "button text in markup": text.replace(
            '<button id="next" type="button"></button>',
            '<button id="next" type="button">Seuraava vitsi</button>',
            1,
        ),
    }
    for label, broken in bad.items():
        if broken == text:
            return f"could not build the {label} variant"
        if not rule_joke_list_and_markup_text(broken):
            return f"the rule accepts a file with a {label}"


RULES = [
    ("no_external_urls", rule_no_external_urls),
    ("single_app_file", rule_single_app_file),
    ("required_constants", rule_constants),
    ("layout_style_markup_script", rule_layout),
    ("no_finnish_in_markup", rule_no_finnish),
    ("no_hardcoded_text_in_markup", rule_no_hardcoded_text),
    ("page_shows_joke_on_load", rule_page_shows_joke_on_load),
    ("next_button_shows_a_different_joke", rule_next_button_shows_a_different_joke),
    ("joke_list_rule_catches_bad_files", rule_joke_list_rule_catches_bad_files),
]


def write_report(results, elapsed):
    failures = sum(1 for _, _, msg in results if msg and msg != SKIP)
    suite = ET.Element(
        "testsuite", name="smoke", tests=str(len(results)),
        failures=str(failures), errors="0", time=f"{elapsed:.3f}",
    )
    for name, secs, msg in results:
        case = ET.SubElement(suite, "testcase", classname="smoke", name=name, time=f"{secs:.3f}")
        if msg == SKIP:
            ET.SubElement(case, "skipped", message="runtime part skipped: node is not installed")
        elif msg:
            ET.SubElement(case, "failure", message=f"{name}: {msg}").text = f"{name}: {msg}"
    root = ET.Element("testsuites")
    root.append(suite)
    ET.ElementTree(root).write(REPORT, encoding="utf-8", xml_declaration=True)


def main(argv):
    path = Path(argv[1]) if len(argv) > 1 else APP
    start = time.time()
    read_error = None
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        text, read_error = "", f"cannot read {path}: {e}"
    results = []
    for name, fn in RULES:
        t0 = time.time()
        msg = read_error
        if msg is None:
            try:
                msg = fn(text)
            except Exception as e:  # a crashing rule is a failing rule
                msg = f"rule crashed: {e}"
        results.append((name, time.time() - t0, msg))
        print(("skip " if msg == SKIP else "FAIL " if msg else "ok   ") + name + (f": {msg}" if msg and msg != SKIP else ""))
    write_report(results, time.time() - start)
    return 1 if any(m and m != SKIP for _, _, m in results) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
