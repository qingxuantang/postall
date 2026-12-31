"""Card library: one idea per card, Markdown + a tiny YAML front matter.

Front matter subset (hand-parsed, stdlib only — no PyYAML):
  key: scalar            (string, may be quoted)
  key: [a, b, c]         (inline list)
  key: {k: v, k2: v2}    (inline map, single line)
Body: the first '# ' line is the claim; the rest is why-it-matters + context.
"""
import os
import re

from .common import cards_dir


def _parse_scalar(raw):
    raw = raw.strip()
    if len(raw) >= 2 and raw[0] in "\"'" and raw[-1] == raw[0]:
        return raw[1:-1]
    return raw


def _split_flow(inner):
    """Split a flow value on top-level commas (no nesting in our subset)."""
    parts, depth, cur = [], 0, ""
    for ch in inner:
        if ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        parts.append(cur)
    return [p.strip() for p in parts]


def parse_front_matter(text):
    """Return (front_dict, body). No front matter -> ({}, text)."""
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---", 4)
    if end == -1:
        return {}, text
    fm, body = {}, text[4:end]
    for line in body.splitlines():
        if ":" not in line:
            continue
        key, raw = line.split(":", 1)
        key, raw = key.strip(), raw.strip()
        if raw.startswith("[") and raw.endswith("]"):
            fm[key] = [_parse_scalar(p) for p in _split_flow(raw[1:-1])]
        elif raw.startswith("{") and raw.endswith("}"):
            d = {}
            for p in _split_flow(raw[1:-1]):
                if ":" in p:
                    k, v = p.split(":", 1)
                    d[k.strip()] = _parse_scalar(v)
            fm[key] = d
        else:
            fm[key] = _parse_scalar(raw)
    return fm, text[end + 4:].lstrip("\n")


def _fmt_scalar(v):
    s = str(v)
    return '"%s"' % s.replace('"', "'") if any(c in s for c in ":#") else s


def render_card(front, body):
    lines = ["---"]
    for key in ("id", "tags", "source", "links", "created_at"):
        if key not in front:
            continue
        v = front[key]
        if isinstance(v, list):
            lines.append("%s: [%s]" % (key, ", ".join(_fmt_scalar(x) for x in v)))
        elif isinstance(v, dict):
            lines.append("%s: {%s}" % (key, ", ".join(
                "%s: %s" % (k, _fmt_scalar(x)) for k, x in v.items())))
        else:
            lines.append("%s: %s" % (key, _fmt_scalar(v)))
    lines.append("---\n")
    lines.append(body.rstrip("\n") + "\n")
    return "\n".join(lines)


def parse_card(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    fm, body = parse_front_matter(text)
    claim = ""
    m = re.search(r"^#\s+(.+)$", body, re.M)
    if m:
        claim = m.group(1).strip()
    fm["_path"] = path
    fm["_claim"] = claim
    fm["_body"] = body
    return fm


def load_cards(directory=None):
    cards = []
    d = directory or cards_dir()
    if not os.path.isdir(d):
        return cards
    for name in sorted(os.listdir(d)):
        if name.endswith(".md") and name != "README.md":
            try:
                cards.append(parse_card(os.path.join(d, name)))
            except Exception as e:  # one bad card must not kill the run
                print("WARN skip bad card %s: %s" % (name, e))
    return cards


def normalize_claim(claim):
    return re.sub(r"\s+", "", claim.strip().lower())


def find_duplicate(cards, claim):
    norm = normalize_claim(claim)
    for c in cards:
        if normalize_claim(c.get("_claim", "")) == norm:
            return c.get("id")
    return None


def next_seq_id(cards, prefix):
    n = 0
    pat = re.compile(r"^%s-(\d+)$" % re.escape(prefix))
    for c in cards:
        m = pat.match(str(c.get("id", "")))
        if m:
            n = max(n, int(m.group(1)))
    return "%s-%03d" % (prefix, n + 1)


def write_card(front, body, directory=None):
    d = directory or cards_dir()
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, front["id"] + ".md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(render_card(front, body))
    return path
