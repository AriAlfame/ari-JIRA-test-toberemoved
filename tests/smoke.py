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


DOM_SHIM = """
var __errors = [];
var console = { error: function (m) { __errors.push(String(m)); }, log: function () {}, warn: function () {} };
function __el(id) {
  var listeners = [];
  return {
    id: id, textContent: "", style: {},
    addEventListener: function (t, f) { if (t === "click") listeners.push(f); },
    click: function () { listeners.forEach(function (f) { f({}); }); }
  };
}
var __els = {};
var document = {
  title: "",
  getElementById: function (id) { return __els[id] || (__els[id] = __el(id)); },
  documentElement: { setAttribute: function () {}, dataset: {} }
};
var window = { addEventListener: function () {} };
"""


def open_page(text, randoms):
    """Run the page script in QuickJS with a tiny DOM stand-in; only Math.random is scripted."""
    import json
    import quickjs

    script = re.search(r"<script\b[^>]*>(.*)</script>", text, re.S | re.I).group(1)
    ctx = quickjs.Context()
    ctx.eval(DOM_SHIM)
    ctx.eval(
        "var __seq = %s, __i = 0;"
        "Math.random = function () { return __seq[Math.min(__i++, __seq.length - 1)]; };"
        % json.dumps(randoms)
    )
    ctx.eval(script + "\n;globalThis.__JOKES = JOKES;")
    return ctx


def rule_page_shows_joke_on_load(text):
    import json

    try:
        ctx = open_page(text, [0.5])
    except ImportError as e:
        return f"the quickjs package is needed to run the page: {e}"
    except Exception as e:
        return f"page script failed to run: {e}"
    jokes = json.loads(ctx.eval("JSON.stringify(__JOKES.fi || [])"))
    if len(jokes) != 3:
        return f"expected 3 Finnish jokes in JOKES.fi, found {len(jokes)}"
    got = lambda i: ctx.eval(f"document.getElementById('{i}').textContent")
    if got("title") != "Vitsigeneraattori":
        return f"title is {got('title')!r}"
    if got("next") != "Seuraava vitsi":
        return f"button is {got('next')!r}"
    if got("joke") not in jokes:
        return f"joke shown on load is not from JOKES.fi: {got('joke')!r}"
    errors = json.loads(ctx.eval("JSON.stringify(__errors)"))
    if errors:
        return f"console errors: {errors}"


def rule_next_button_shows_a_different_joke(text):
    import json

    # Load picks index 0; each click first collides with the last index, then re-picks.
    cycle = [(0.0, 0.5), (0.5, 0.9), (0.9, 0.0)]
    randoms = [0.0]
    for i in range(10):
        randoms += cycle[i % 3]
    try:
        ctx = open_page(text, randoms)
    except ImportError as e:
        return f"the quickjs package is needed to run the page: {e}"
    except Exception as e:
        return f"page script failed to run: {e}"
    jokes = json.loads(ctx.eval("JSON.stringify(__JOKES.fi || [])"))
    shown = lambda: ctx.eval("document.getElementById('joke').textContent")
    previous = shown()
    for n in range(1, 11):
        ctx.eval("document.getElementById('next').click()")
        now = shown()
        if now not in jokes:
            return f"click {n} shows no joke from JOKES.fi: {now!r}"
        if now == previous:
            return f"click {n} shows the same joke as before: {now!r}"
        previous = now


def rule_joke_list_and_markup_text(text):
    pass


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
    failures = sum(1 for _, _, msg in results if msg)
    suite = ET.Element(
        "testsuite", name="smoke", tests=str(len(results)),
        failures=str(failures), errors="0", time=f"{elapsed:.3f}",
    )
    for name, secs, msg in results:
        case = ET.SubElement(suite, "testcase", classname="smoke", name=name, time=f"{secs:.3f}")
        if msg:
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
        print(("FAIL " if msg else "ok   ") + name + (f": {msg}" if msg else ""))
    write_report(results, time.time() - start)
    return 1 if any(m for _, _, m in results) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
