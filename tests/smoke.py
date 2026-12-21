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

# Short politics, religion and swearing stems, matched case-insensitively.
BAD_STEMS = (
    "vaali", "politi", "puolue", "eduskun", "presidentti", "hallitus",
    "jumala", "jeesus", "raamattu", "uskonto", "kirkko", "rukous", "saatana",
    "perkele", "vittu", "paska", "helvet", "haista",
)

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


SIMPLE_ESCAPES = {"n": "\n", "t": "\t", "\\": "\\", '"': '"', "'": "'", "/": "/"}
ESCAPE = re.compile(r"\\(?:u\{([0-9A-Fa-f]+)\}|u([0-9A-Fa-f]{4})|x([0-9A-Fa-f]{2})|(.))", re.S)


def decode_js_string(src):
    """The runtime value of a JS string literal's contents; unsupported escapes raise ValueError."""
    def one(m):
        code = m.group(1) or m.group(2) or m.group(3)
        if code:
            return chr(int(code, 16))
        if m.group(4) in SIMPLE_ESCAPES:
            return SIMPLE_ESCAPES[m.group(4)]
        raise ValueError(f"unsupported escape \\{m.group(4)}")
    return ESCAPE.sub(one, src)


def rule_joke_list_and_markup_text(text):
    block = re.search(r"\bconst\s+JOKES\s*=\s*\{.*?\bfi\s*:\s*\[((?:\"(?:[^\"\\]|\\.)*\"|[^\]\"])*)\]", text, re.S)
    if not block:
        return "JOKES has no Finnish list"
    raw = [i[1:-1] for i in re.findall(r'"(?:[^"\\]|\\.)*"', block.group(1))]
    try:
        items = [decode_js_string(i) for i in raw]
    except ValueError as e:
        return f"joke list uses an {e}"
    if len(items) < 20:
        return f"expected at least 20 Finnish jokes, found {len(items)}"
    if any(not i.strip() for i in items):
        return "empty joke in the Finnish list"
    if len(set(items)) != len(items):
        return "duplicate joke in the Finnish list"
    for i in items:
        parts = i.split("\n")
        if len(parts) > 2 or (len(parts) == 2 and not all(p.strip() for p in parts)):
            return f"joke needs one line break between a non-empty question and answer: {i}"
    for i in items:
        stem = next((b for b in BAD_STEMS if b in i.lower()), None)
        if stem:
            return f"joke contains the stem {stem!r}: {i}"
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


def with_finnish_jokes(text, jokes):
    """A copy of the app text whose Finnish list holds the given jokes."""
    items = ",\n".join('    "%s"' % j for j in jokes)
    return re.sub(
        r"(\bfi\s*:\s*\[).*?(\])",
        lambda m: f"{m.group(1)}\n{items}\n  {m.group(2)}",
        text,
        count=1,
        flags=re.S,
    )


def rule_joke_count_rule_enforces_minimum(text):
    """The joke list rule rejects 3 and 19 Finnish jokes and accepts 20."""
    def make(n):
        return with_finnish_jokes(text, [f"Kysymys {i}?\\nVastaus {i}." for i in range(n)])

    for n in (3, 19):
        if not rule_joke_list_and_markup_text(make(n)):
            return f"the rule accepts a Finnish list of {n} jokes"
    msg = rule_joke_list_and_markup_text(make(20))
    if msg:
        return f"the rule rejects a Finnish list of 20 jokes: {msg}"


def rule_joke_line_break_shape(text):
    """The joke list rule accepts a question and answer or a one-liner and rejects an empty part or two breaks."""
    filler = [f"Kysymys {i}?\\nVastaus {i}." for i in range(20)]

    def verdict(joke):
        return rule_joke_list_and_markup_text(with_finnish_jokes(text, filler + [joke]))

    for good in ("Kysymys?\\nVastaus.", "Pelkkä vitsi."):
        msg = verdict(good)
        if msg:
            return f"the rule rejects {good!r}: {msg}"
    for bad in ("Kysymys?\\n", "\\nVastaus.", "Kysymys?\\n\\nVastaus.", "A\\nB\\nC"):
        if not verdict(bad):
            return f"the rule accepts {bad!r}"


def rule_joke_stem_guard(text):
    """The joke list rule rejects a joke with a politics or religion stem, case-insensitively, and names it."""
    filler = [f"Kysymys {i}?\\nVastaus {i}." for i in range(20)]
    msg = rule_joke_list_and_markup_text(text)
    if msg:
        return f"the rule rejects the app itself: {msg}"
    for bad in ("Vaalit ovat tänään.", "Jumala nauroi.", "Kysymys?\\nVastaus on VAALI.", "Kysymys?\\nJUMALAUTA."):
        msg = rule_joke_list_and_markup_text(with_finnish_jokes(text, filler + [bad]))
        if not msg:
            return f"the rule accepts {bad!r}"
        if bad.split("\\n")[0] not in msg:
            return f"the failure message does not name the joke {bad!r}: {msg}"


def rule_finnish_list_is_complete(text):
    """The app's Finnish list passes the count, duplicate, line-break and stem rules; one duplicated joke fails the duplicate rule."""
    msg = rule_joke_list_and_markup_text(text)
    if msg:
        return f"the app's Finnish list is rejected: {msg}"
    block = re.search(r"\bfi\s*:\s*\[(.*?)\]", text, re.S)
    items = [i[1:-1] for i in re.findall(r'"(?:[^"\\]|\\.)*"', block.group(1))]
    if len(items) < 20:
        return f"expected at least 20 Finnish jokes, found {len(items)}"
    msg = rule_joke_list_and_markup_text(with_finnish_jokes(text, items + [items[0]]))
    if not msg or "duplicate" not in msg:
        return f"a list with one joke duplicated does not fail the duplicate rule: {msg}"


def rule_no_repeat_in_a_row_holds(text):
    """The list has 20 or more distinct jokes and the picker re-picks on equality; a duplicate or a missing re-pick is rejected."""
    def check(t):
        msg = rule_joke_list_and_markup_text(t) or rule_next_button_shows_a_different_joke(t)
        return msg

    msg = check(text)
    if msg:
        return f"the app can repeat a joke in a row: {msg}"
    block = re.search(r"\bfi\s*:\s*\[(.*?)\]", text, re.S)
    items = [i[1:-1] for i in re.findall(r'"(?:[^"\\]|\\.)*"', block.group(1))]
    no_repick = re.sub(r"while\s*\(([^)]*?)index\s*===\s*last", r"while (\1false", text, count=1)
    for label, broken in {
        "a duplicated joke": with_finnish_jokes(text, items + [items[0]]),
        "no re-pick on equality": no_repick,
        "a list of one joke short of the minimum": with_finnish_jokes(text, items[:19]),
    }.items():
        if broken == text:
            return f"could not build the {label} variant"
        if not check(broken):
            return f"the check accepts {label}"


def rule_question_and_answer_on_two_lines(text):
    """The joke element is styled white-space: pre-line and set with textContent, and a joke with a line break has two parts; the check rejects a missing pre-line."""
    def check(t):
        rule = re.search(r"#joke\s*\{([^}]*)\}", t)
        if not rule or not re.search(r"white-space\s*:\s*pre-line", rule.group(1)):
            return "#joke is not styled with white-space: pre-line"
        if not re.search(r"joke\.textContent\s*=\s*jokes\[", script_of(t)):
            return "the joke is not set with textContent"
        block = re.search(r"\bfi\s*:\s*\[(.*?)\]", t, re.S)
        raw = [i[1:-1] for i in re.findall(r'"(?:[^"\\]|\\.)*"', block.group(1))]
        if not any("\n" in decode_js_string(i) for i in raw):
            return "no joke has a line break between question and answer"

    msg = check(text)
    if msg:
        return f"a question and answer would not show on two lines: {msg}"
    for label, broken in {
        "pre-line replaced by normal": text.replace("white-space: pre-line", "white-space: normal", 1),
        "no line break in any joke": text.replace("\\n", " "),
    }.items():
        if broken == text:
            return f"could not build the {label} variant"
        if not check(broken):
            return f"the check accepts a file with {label}"


def rule_list_ready_for_read_through(text):
    """The real list holds no word stem, and each stem on the guard list is rejected in a joke, so the reviewer reads only for meanness, which the guard does not detect."""
    msg = rule_joke_list_and_markup_text(text)
    if msg:
        return f"the list is not ready for the reviewer: {msg}"
    filler = [f"Kysymys {i}?\\nVastaus {i}." for i in range(20)]
    for stem in BAD_STEMS:
        joke = f"Kysymys?\\nVastaus {stem.upper()}ISSA."
        if not rule_joke_list_and_markup_text(with_finnish_jokes(text, filler + [joke])):
            return f"the stem guard accepts a joke with the stem {stem!r}"


def rule_joke_escapes_are_decoded(text):
    """The joke list rule reads jokes as the browser does: an escaped backslash is no line break, escaped letters spell the stem, unsupported escapes are rejected."""
    filler = [f"Kysymys {i}?\\nVastaus {i}." for i in range(20)]

    def verdict(joke):
        return rule_joke_list_and_markup_text(with_finnish_jokes(text, filler + [joke]))

    for bad in (
        "\\u0076aali",
        "Kysymys?\\nVastaus \\u{76}aali.",
        "Kysymys?\\nVastaus \\x76aali.",
        "Kysymys?\\nJ\\u0055MALA.",
        "A\\u000aB\\nC",
        "Kysymys?\\u000a",
        "Kysymys\\qvastaus.",
    ):
        if not verdict(bad):
            return f"the rule accepts {bad!r}"
    for good in ("A\\\\nB.", "Kysymys?\\u000aVastaus.", "Kysymys?\\nVastaus \\u00e4."):
        msg = verdict(good)
        if msg:
            return f"the rule rejects {good!r}: {msg}"


def style_of(text):
    m = re.search(r"<style\b[^>]*>(.*?)</style>", text, re.S | re.I)
    return re.sub(r"/\*.*?\*/", "", m.group(1), flags=re.S) if m else ""


MEDIA = r"@media[^{]*?max-width\s*:\s*([\d.]+)(px|em|rem)[^{]*\{((?:[^{}]*\{[^{}]*\})*)\s*\}"


def parse_blocks(css):
    return re.findall(r"([^{}@]+?)\s*\{([^{}]*)\}", css)


def collect(blocks, selector):
    found = {}
    for sel, body in blocks:
        if selector in [x.strip() for x in sel.split(",")]:
            for prop, val in re.findall(r"([a-z-]+)\s*:\s*([^;]+)", body):
                found[prop] = val.strip()
    return found


def in_source_order(text):
    """Style blocks in source order as (max-width limit in px or None, selector, body)."""
    out = []
    pattern = MEDIA + r"|([^{}@]+?)\s*\{([^{}]*)\}"
    for m in re.finditer(pattern, style_of(text)):
        if m.group(1):
            limit = float(m.group(1)) * (1 if m.group(2) == "px" else 16)
            out += [(limit, sel, body) for sel, body in parse_blocks(m.group(3))]
        else:
            out.append((None, m.group(4), m.group(5)))
    return out


def declarations(text, selector):
    """Declarations of the style blocks outside media queries whose selector list contains selector."""
    return collect([(sel, body) for limit, sel, body in in_source_order(text) if limit is None], selector)


def declarations_at(text, selector, viewport):
    """Declarations that apply at a viewport width in px, the later one winning as in CSS."""
    return collect(
        [(sel, body) for limit, sel, body in in_source_order(text) if limit is None or viewport <= limit],
        selector,
    )


def to_px(value):
    m = re.fullmatch(r"([\d.]+)(px|rem|em)", value.strip())
    if not m:
        return None
    return float(m.group(1)) * (1 if m.group(2) == "px" else 16)


def length_at(value, viewport):
    """A length such as 1.5rem, 6vw or 1rem + 2vw in px at a viewport width, or None."""
    total = 0.0
    for term in re.sub(r"^calc\((.*)\)$", r"\1", value.strip()).split("+"):
        term = term.strip()
        vw = re.fullmatch(r"([\d.]+)vw", term)
        px = to_px(term)
        if vw:
            total += float(vw.group(1)) * viewport / 100
        elif px is not None:
            total += px
        else:
            return None
    return total


def font_size_at(text, selector, viewport, default):
    value = declarations_at(text, selector, viewport).get("font-size", default)
    clamp = re.fullmatch(r"clamp\(([^,]+),([^,]+),([^)]+)\)", value)
    if not clamp:
        return length_at(value, viewport)
    low, mid, high = (length_at(part, viewport) for part in clamp.groups())
    if None in (low, mid, high):
        return None
    return max(low, min(mid, high))


def grows(joke):
    """True when the joke's flex-grow is positive."""
    if "flex-grow" in joke:
        grow = joke["flex-grow"]
    else:
        flex = joke.get("flex", "0").split()
        grow = "1" if flex[0] == "auto" else flex[0]
    try:
        return float(grow) > 0
    except ValueError:
        return False


def rule_page_layout_centred(text):
    body = declarations(text, "body")
    if body.get("display") != "flex" or body.get("flex-direction") != "column":
        return "page layout: body is not a flex column"
    ids = re.findall(r'<(?:h1|div|button)\b[^>]*\bid="(title|joke|next)"', markup_only(text))
    if ids != ["title", "joke", "next"]:
        return f"page layout: markup order is {ids}, expected title, joke, next"
    if body.get("min-height") not in ("100vh", "100dvh", "100svh") and body.get("height") not in ("100vh", "100dvh", "100svh"):
        return "page layout: body has no viewport height, so the joke has no free space (min-height: 100vh)"
    joke = declarations(text, "#joke")
    if not grows(joke):
        return "page layout: joke has no free-space rule (positive flex or flex-grow)"
    if joke.get("display") not in ("flex", "grid"):
        return "page layout: joke is not a flex or grid container for centring"
    if joke.get("align-items") != "center":
        return "page layout: joke has no vertical centring rule (align-items: center)"
    if joke.get("justify-content") != "center":
        return "page layout: joke has no centring rule on the main axis (justify-content: center)"
    if joke.get("text-align") != "center":
        return "page layout: joke has no horizontal centring rule (text-align: center)"


def rule_reading_font_size(text):
    if not declarations(text, "#joke").get("font-size"):
        return "font size: joke has no font-size"
    sizes = {}
    for label, viewport in (("desktop", 1280), ("phone", 375)):
        sizes[label] = (
            font_size_at(text, "#joke", viewport, ""),
            font_size_at(text, "#title", viewport, "2rem"),
            font_size_at(text, "#next", viewport, "1rem"),
        )
        if None in sizes[label]:
            return f"font size: cannot read the font sizes at {label} width"
        joke, title, button = sizes[label]
        if joke <= max(title, button):
            return f"font size: joke font is not larger than the title and button text at {label} width"
    if sizes["phone"][0] >= sizes["desktop"][0]:
        return "font size: joke font does not scale down for phones (clamp or narrow media query)"


def rule_phone_fit(text):
    if not re.search(r'<meta\b[^>]*name="viewport"[^>]*width=device-width', text, re.I):
        return "phone fit: no viewport meta tag"
    joke = declarations(text, "#joke")
    if joke.get("overflow-wrap") not in ("break-word", "anywhere") and joke.get("word-break") not in ("break-word", "break-all"):
        return "phone fit: joke does not wrap long words (overflow-wrap or word-break)"
    css = style_of(text)
    blocks = parse_blocks(re.sub(MEDIA, "", css))
    for _, _, inner in re.findall(MEDIA, css):
        blocks += parse_blocks(inner)
    for sel, body in blocks:
        for prop, val in re.findall(r"(?:^|[;\s])(width|min-width)\s*:\s*([^;]+)", body):
            px = to_px(val)
            if px is not None and px > 375:
                return f"phone fit: fixed {prop} {val.strip()} is wider than a phone"


def rule_page_rules_catch_broken_copies(text):
    """The layout, font and phone-fit rules accept the app and reject broken copies of it."""
    cases = [
        (rule_page_layout_centred, "vertical centring", re.sub(r"(#joke \{[^}]*?)align-items:\s*center;", r"\1", text, 1)),
        (rule_page_layout_centred, "horizontal centring", re.sub(r"(#joke \{[^}]*?)text-align:\s*center;", r"\1", text, 1)),
        (rule_page_layout_centred, "free space", re.sub(r"(#joke \{[^}]*?)flex(?:-grow)?:[^;]*;", r"\1", text, 1)),
        (rule_page_layout_centred, "viewport height", re.sub(r"min-height:\s*100vh;", "", text, 1)),
        (rule_page_layout_centred, "positive growth", re.sub(r"(#joke \{[^}]*?)flex:[^;]*;", r"\1flex-grow: 0;", text, 1)),
        (rule_phone_fit, "viewport", re.sub(r"<meta name=\"viewport\"[^>]*>", "", text, 1)),
        (rule_phone_fit, "wide width", text.replace("</style>", "  #joke { width: 600px; }\n</style>", 1)),
        (rule_phone_fit, "word wrap", re.sub(r"(overflow-wrap|word-break):[^;]*;", "", text)),
    ]
    for rule, label, broken in cases:
        if rule(text):
            return f"the rule rejects the app itself: {rule(text)}"
        if broken == text:
            return f"could not build the {label} variant"
        if not rule(broken):
            return f"the rule accepts a page without {label}"
    small = re.sub(r"(#joke \{[^}]*?)font-size:[^;]*;", r"\1font-size: 1.25rem;", text, 1)
    if not rule_reading_font_size(small):
        return "the font rule accepts a joke font smaller than the title with no scaling"


def rule_font_rule_examples(text):
    """The font rule on copies of the app with other joke font sizes."""
    def with_joke_font(value, extra=""):
        out = re.sub(r"(#joke \{[^}]*?)font-size:[^;]*;", lambda m: m.group(1) + f"font-size: {value};", text, 1)
        return out.replace("</style>", extra + "</style>", 1)

    media = "  @media (max-width: 600px) { #joke { font-size: 1.75rem; } }\n"
    bigger = "  @media (max-width: 600px) { #joke { font-size: 4rem; } }\n"
    smaller = "  @media (max-width: 600px) { #joke { font-size: 1rem; } }\n"
    cases = [
        ("1.25rem with no scaling", with_joke_font("1.25rem"), True),
        ("large but fixed size", with_joke_font("2.5rem"), True),
        ("clamp below the title size", with_joke_font("clamp(1rem, 4vw, 1.25rem)"), True),
        ("a later base rule that overrides the phone media query", with_joke_font("2.5rem", media + "  #joke { font-size: 2.5rem; }\n"), True),
        ("a phone media query that makes the joke bigger", with_joke_font("2.5rem", bigger), True),
        ("a phone media query that makes the joke smaller than the title", with_joke_font("2.5rem", smaller), True),
        ("clamp that is smaller than the title at phone width", with_joke_font("clamp(1rem, 6vw, 2.5rem)"), True),
        ("clamp above title and button", with_joke_font("clamp(1.75rem, 6vw, 2.5rem)"), False),
        ("large size with a narrow media query", with_joke_font("2.5rem", media), False),
    ]
    for label, page, should_fail in cases:
        msg = rule_reading_font_size(page)
        if should_fail and not msg:
            return f"the font rule accepts {label}"
        if should_fail and "font size" not in msg:
            return f"the font rule message does not name the rule for {label}: {msg}"
        if not should_fail and msg:
            return f"the font rule rejects {label}: {msg}"


def rule_phone_fit_examples(text):
    """The phone-fit rule on copies of the app, and its message names the rule."""
    def add_style(css):
        return text.replace("</style>", css + "\n</style>", 1)

    no_wrap = re.sub(r"(overflow-wrap|word-break):[^;]*;", "", text)
    cases = [
        ("no word wrap", no_wrap, True),
        ("width 600px added", add_style("  #joke { width: 600px; }"), True),
        ("min-width 40rem added", add_style("  #next { min-width: 40rem; }"), True),
        ("no viewport tag", re.sub(r"<meta name=\"viewport\"[^>]*>", "", text, 1), True),
        ("word-break instead of overflow-wrap", no_wrap.replace("</style>", "  #joke { word-break: break-word; }\n</style>", 1), False),
        ("max-width wider than a phone", add_style("  #next { max-width: 40rem; }"), False),
        ("narrow fixed width and relative max-width", add_style("  #next { width: 300px; max-width: 100%; }"), False),
    ]
    for label, page, should_fail in cases:
        if page == text:
            return f"could not build the {label} variant"
        msg = rule_phone_fit(page)
        if should_fail and not msg:
            return f"the phone-fit rule accepts {label}"
        if should_fail and "phone fit" not in msg:
            return f"the phone-fit message does not name the rule for {label}: {msg}"
        if not should_fail and msg:
            return f"the phone-fit rule rejects {label}: {msg}"


def rule_english_jokes_at_least_20(text):
    section = re.search(r"\bconst\s+JOKES\s*=\s*\{(.*?)\n\};", text, re.S)
    if not section:
        return "no JOKES section"
    block = re.search(r"\ben\s*:\s*\[((?:\"(?:[^\"\\]|\\.)*\"|[^\]\"])*)\]", section.group(1))
    if not block:
        return "JOKES has no English list"
    count = len(re.findall(r'"(?:[^"\\]|\\.)*"', block.group(1)))
    assert count >= 20, f"JOKES.en has {count} string entries, need at least 20"


def rule_english_text_keys_match_finnish(text):
    section = re.search(r"\bconst\s+TEXTS\s*=\s*\{(.*?)\n\};", text, re.S)
    assert section, "no TEXTS section"
    keys = {}
    for lang in ("fi", "en"):
        inner = re.search(r"\b" + lang + r"\s*:\s*\{([^}]*)\}", section.group(1))
        assert inner, f"TEXTS has no {lang} object"
        keys[lang] = set(re.findall(r"^\s*(\w+)\s*:", inner.group(1), re.M))
    assert "title" in keys["fi"] and "next" in keys["fi"], "Finnish texts lack title or next"
    assert keys["en"] == keys["fi"], f"English text keys {sorted(keys['en'])} differ from Finnish {sorted(keys['fi'])}"


def rule_english_text_values(text):
    section = re.search(r"\bconst\s+TEXTS\s*=\s*\{(.*?)\n\};", text, re.S)
    assert section, "no TEXTS section"
    inner = re.search(r"\ben\s*:\s*\{([^}]*)\}", section.group(1))
    assert inner, "TEXTS has no en object"
    assert re.search(r'^\s*title\s*:\s*"Joke generator"\s*,?\s*$', inner.group(1), re.M), "TEXTS.en.title is not \"Joke generator\""
    assert re.search(r'^\s*next\s*:\s*"Next joke"\s*,?\s*$', inner.group(1), re.M), "TEXTS.en.next is not \"Next joke\""


def rule_english_question_and_answer_in_one_string(text):
    section = re.search(r"\bconst\s+JOKES\s*=\s*\{(.*?)\n\};", text, re.S)
    assert section, "no JOKES section"
    block = re.search(r"\ben\s*:\s*\[((?:\"(?:[^\"\\]|\\.)*\"|[^\]\"])*)\]", section.group(1))
    assert block, "JOKES has no English list"
    strings = re.findall(r'"(?:[^"\\]|\\.)*"', block.group(1))
    assert any("\\n" in item for item in strings), "no English joke has a line break inside one string"


def rule_next_joke_uses_current_language(text):
    start = re.search(r"function\s+showJoke\s*\(\)\s*\{", text)
    assert start, "no showJoke function"
    body = text[start.end():text.find("\n  }", start.end())]
    assert re.search(r"JOKES\[\s*settings\.language\s*\]", body), (
        "showJoke does not look jokes up by JOKES[settings.language]"
    )


def rule_language_buttons_are_empty_native_controls(text):
    for lang in ("fi", "en"):
        found = re.findall(
            r"<button\b[^>]*\bdata-language=\"" + lang + r"\"[^>]*>(.*?)</button>",
            markup_only(text), re.S,
        )
        assert len(found) == 1, f"expected one native button with data-language={lang}, found {len(found)}"
        assert found[0].strip() == "", f"the {lang} button is not empty in markup"


def rule_language_labels_in_both_texts(text):
    section = re.search(r"\bconst\s+TEXTS\s*=\s*\{(.*?)\n\};", text, re.S)
    assert section, "no TEXTS section"
    for lang in ("fi", "en"):
        inner = re.search(r"\b" + lang + r"\s*:\s*\{([^}]*)\}", section.group(1))
        assert inner, f"TEXTS has no {lang} object"
        assert re.search(r"\blanguageFi\s*:\s*\"FI\"", inner.group(1)), f"{lang} texts lack languageFi FI"
        assert re.search(r"\blanguageEn\s*:\s*\"EN\"", inner.group(1)), f"{lang} texts lack languageEn EN"


def rule_language_click_handlers(text):
    script = re.search(r"<script\b[^>]*>(.*?)</script>", text, re.S | re.I).group(1)
    assert re.search(r"\bsettings\.language\s*=[^=]", script), "no code assigns the selected language"
    assert re.search(r"data-language|dataset\.language", script), "script does not find the language buttons"
    assert len(re.findall(r"addEventListener\(\s*[\"']click[\"']", script)) >= 2, (
        "expected click handlers for Next and the language buttons"
    )


def script_text(text):
    return re.search(r"<script\b[^>]*>(.*?)</script>", text, re.S | re.I).group(1)


def rule_settings_read_at_startup(text):
    script = script_text(text)
    assert re.search(r"localStorage\.getItem\(\s*STORAGE_KEY\s*\)", script), "no localStorage read under STORAGE_KEY"
    assert re.search(r"JSON\.parse\(", script), "stored settings are not parsed as JSON"


def rule_selected_language_saved_as_json(text):
    script = script_text(text)
    assert re.search(r"localStorage\.setItem\(\s*STORAGE_KEY\s*,\s*JSON\.stringify\(", script), (
        "selection is not saved with localStorage.setItem(STORAGE_KEY, JSON.stringify(...))"
    )
    sel = re.search(r"function\s+selectLanguage\s*\([^)]*\)\s*\{(.*?)\n  }", script, re.S)
    assert sel, "no selectLanguage function"
    assert re.search(r"\bsave\w*\(", sel.group(1)), "selectLanguage does not save the settings"


def rule_reselecting_active_language_keeps_picker_history(text):
    sel = re.search(r"function\s+selectLanguage\s*\((\w+)\)\s*\{(.*?)\n  }", script_text(text), re.S)
    assert sel, "no selectLanguage function"
    param, body = sel.group(1), sel.group(2)
    compare = re.search(
        r"\b" + param + r"\s*[!=]==?\s*settings\.language\b|\bsettings\.language\s*[!=]==?\s*" + param + r"\b",
        body,
    )
    reset = re.search(r"\blast\s*=\s*-1", body)
    assert compare, "selectLanguage does not compare the chosen language with the current one"
    assert reset and compare.start() < reset.start(), (
        "the picker history is reset before checking that the language changes"
    )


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
    ("joke_count_rule_enforces_minimum", rule_joke_count_rule_enforces_minimum),
    ("joke_line_break_shape", rule_joke_line_break_shape),
    ("joke_stem_guard", rule_joke_stem_guard),
    ("finnish_list_is_complete", rule_finnish_list_is_complete),
    ("no_repeat_in_a_row_holds", rule_no_repeat_in_a_row_holds),
    ("question_and_answer_on_two_lines", rule_question_and_answer_on_two_lines),
    ("list_ready_for_read_through", rule_list_ready_for_read_through),
    ("joke_escapes_are_decoded", rule_joke_escapes_are_decoded),
    ("page_layout_centred", rule_page_layout_centred),
    ("reading_font_size", rule_reading_font_size),
    ("phone_fit", rule_phone_fit),
    ("font_rule_examples", rule_font_rule_examples),
    ("phone_fit_examples", rule_phone_fit_examples),
    ("page_rules_catch_broken_copies", rule_page_rules_catch_broken_copies),
    ("english_jokes_at_least_20", rule_english_jokes_at_least_20),
    ("english_text_keys_match_finnish", rule_english_text_keys_match_finnish),
    ("english_text_values", rule_english_text_values),
    ("english_question_and_answer_in_one_string", rule_english_question_and_answer_in_one_string),
    ("next_joke_uses_current_language", rule_next_joke_uses_current_language),
    ("language_buttons_are_empty_native_controls", rule_language_buttons_are_empty_native_controls),
    ("language_labels_in_both_texts", rule_language_labels_in_both_texts),
    ("language_click_handlers", rule_language_click_handlers),
    ("reselecting_active_language_keeps_picker_history", rule_reselecting_active_language_keeps_picker_history),
    ("settings_read_at_startup", rule_settings_read_at_startup),
    ("selected_language_saved_as_json", rule_selected_language_saved_as_json),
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
