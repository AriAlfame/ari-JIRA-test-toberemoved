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


RULES = [
    ("no_external_urls", rule_no_external_urls),
    ("single_app_file", rule_single_app_file),
    ("required_constants", rule_constants),
    ("layout_style_markup_script", rule_layout),
    ("no_finnish_in_markup", rule_no_finnish),
    ("no_hardcoded_text_in_markup", rule_no_hardcoded_text),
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
