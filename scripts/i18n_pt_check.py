"""Lista os textos do painel que ainda não têm tradução em sellbird/web/i18n-pt.js.

Lê os textos visíveis de index.html, app.js e das mensagens do dashboard.py,
e mostra os que nem o dicionário (PT) nem um modelo com números ou nomes (TPL)
cobrem. Use depois de atualizar o Sellbird: o que aparecer aqui ainda sai em
inglês. Nomes de marcas (Gmail, LinkedIn) e pedaços soltos também aparecem;
esses podem ficar como estão.

Uso, na raiz do projeto:  python scripts/i18n_pt_check.py
"""
import ast
import html
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

ATTRS = {"title", "placeholder", "aria-label", "alt", "data-tip", "label"}


def norm(s: str) -> str:
    s = html.unescape(s).replace("\u00a0", " ")
    return re.sub(r"\s+", " ", s).strip()


CODEY = re.compile(r"^[a-z0-9_\-./#:@?=&%+*,()\[\]{}'\"$]+$")


def looks_like_text(s: str, visible: bool) -> bool:
    if not re.search(r"[A-Za-z]{2}", s):
        return False
    if s.startswith(("http://", "https://", "/api", "/static", "var(--", "#i-", "data:")):
        return False
    if re.search(r"[{};]\s*$", s) and ":" in s and " " not in s.strip(";{} "):
        return False
    if re.fullmatch(r"[a-z][a-zA-Z0-9]*[A-Z][a-zA-Z0-9]*", s):  # camelCase
        return False
    if re.fullmatch(r"[A-Z0-9_]{3,}", s):  # SIGNAL_CODES
        return False
    if " " not in s and CODEY.match(s) and not visible:
        return False
    if " " not in s and re.search(r"[_/.#=]", s) and not re.search(r"[.?!:…]$", s):
        return False
    if re.match(r"^[.#][a-z]", s):  # css selectors
        return False
    if re.search(r"(querySelector|getElementById|function|=>|&&|\|\|)", s):
        return False
    if '="' in s or "=\\\"" in s or re.search(r"\w\('|\($", s) or "%;" in s:
        return False
    if re.match(r"^(btn|email-tag|status-dot|badge|icon|form-|stat|chip|pill|t-|sec|row|col)\b", s):
        return False
    if s in ("en-US", "Escape", "Content-Type", "(prefers-reduced-motion: reduce)"):
        return False
    if re.fullmatch(r'["\'\]\s]*[\w.\-\s]*["\'\]]+.*', s) and " " not in s.strip('"\'] '):
        return False
    return True


# ── index.html ──
class Collect(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "code", "kbd", "pre", "textarea", "svg"):
            self.skip += 1
        for k, v in attrs:
            if k in ATTRS and v:
                self.out.append(("attr", norm(v)))

    def handle_endtag(self, tag):
        if tag in ("script", "style", "code", "kbd", "pre", "textarea", "svg") and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            t = norm(data)
            if t:
                self.out.append(("text", t))


def from_html(text: str):
    c = Collect()
    c.feed(text)
    return c.out


# ── app.js: a small tokenizer for string literals ──
REGEX_PREV = set("(,=:[!&|?{};+-*%<>~^") | {""}


def js_strings(src: str):
    """Yield every string literal's raw content (template literals: the
    literal parts, with ${...} replaced by \x00)."""
    i, n = 0, len(src)
    prev = ""  # last significant char
    prev_word = ""
    out = []

    def read_template(i):
        # src[i] == '`'
        i += 1
        buf = []
        while i < n:
            ch = src[i]
            if ch == "\\":
                buf.append(src[i:i + 2]); i += 2; continue
            if ch == "`":
                return "".join(buf), i + 1
            if ch == "$" and i + 1 < n and src[i + 1] == "{":
                buf.append("\x00")
                i = skip_expr(i + 2)
                continue
            buf.append(ch); i += 1
        return "".join(buf), i

    def skip_expr(i):
        depth = 1
        nonlocal_strings = []
        while i < n and depth:
            ch = src[i]
            if ch in "'\"":
                s, i = read_quoted(i)
                out.append(s)
                continue
            if ch == "`":
                s, i = read_template(i)
                out.append(s)
                continue
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
            i += 1
        return i

    def read_quoted(i):
        q = src[i]; i += 1; buf = []
        while i < n:
            ch = src[i]
            if ch == "\\":
                buf.append(src[i:i + 2]); i += 2; continue
            if ch == q or ch == "\n":
                return "".join(buf), i + 1
            buf.append(ch); i += 1
        return "".join(buf), i

    while i < n:
        ch = src[i]
        if ch == "/" and i + 1 < n and src[i + 1] == "/":
            j = src.find("\n", i); i = n if j < 0 else j; continue
        if ch == "/" and i + 1 < n and src[i + 1] == "*":
            j = src.find("*/", i + 2); i = n if j < 0 else j + 2; continue
        if ch in "'\"":
            s, i = read_quoted(i); out.append(s); prev = "a"; continue
        if ch == "`":
            s, i = read_template(i); out.append(s); prev = "a"; continue
        if ch == "/" and (prev in REGEX_PREV or prev_word in ("return", "typeof", "case", "of", "in")):
            # regex literal
            i += 1; in_class = False
            while i < n:
                c = src[i]
                if c == "\\": i += 2; continue
                if c == "[": in_class = True
                elif c == "]": in_class = False
                elif c == "/" and not in_class: i += 1; break
                elif c == "\n": break
                i += 1
            while i < n and src[i].isalpha(): i += 1
            prev = "a"; continue
        if ch.isspace():
            i += 1; continue
        if ch.isalnum() or ch in "_$":
            j = i
            while j < n and (src[j].isalnum() or src[j] in "_$"): j += 1
            prev_word = src[i:j]; prev = "a"; i = j; continue
        prev = ch; prev_word = ""; i += 1
    return out


def unescape_js(s: str) -> str:
    def rep(m):
        e = m.group(1)
        if e.startswith("u{"):
            return chr(int(e[2:-1], 16))
        if e.startswith("u"):
            return chr(int(e[1:], 16))
        if e.startswith("x"):
            return chr(int(e[1:], 16))
        return {"n": "\n", "t": "\t", "r": "", "0": ""}.get(e, e)
    return re.sub(r"\\(u\{[0-9a-fA-F]+\}|u[0-9a-fA-F]{4}|x[0-9a-fA-F]{2}|.)", rep, s, flags=re.S)


ATTR_RE = re.compile(r'\b(title|placeholder|aria-label|alt|data-tip)="([^"]*)"')


def pieces_from_literal(s: str):
    s = unescape_js(s)
    res = []
    for m in ATTR_RE.finditer(s):
        for part in m.group(2).split("\x00"):
            t = norm(part)
            if t:
                res.append(("attr", t))
    # Drop a tag cut at the start ('">text') or end ('text<span class="').
    body = s
    if ">" in body and ("<" not in body or body.index(">") < body.index("<")):
        head = body[: body.index(">")]
        if re.search(r'["\'\w]$', head) and not re.search(r"\s[a-z]", head.strip()[:1] or "x"):
            body = body[body.index(">") + 1:]
    if "<" in body:
        last_lt = body.rfind("<")
        if ">" not in body[last_lt:]:
            body = body[:last_lt]
    has_tags = bool(re.search(r"</?[a-z][^>]*>", body))
    for chunk in re.split(r"<[^>]*>", body):
        for part in chunk.split("\x00"):
            t = norm(part)
            if t:
                res.append(("text" if has_tags else "lit", t))
    return res


def from_js(src: str):
    res = []
    for lit in js_strings(src):
        res.extend(pieces_from_literal(lit))
    return res


# ── dashboard.py: messages the API returns for the page to show ──
PY_KEYS = {"message", "error", "detail", "reason", "hint", "label", "title", "what", "why",
           "blurb", "note", "text", "summary", "headline", "action", "cta", "body", "help"}


def _py_str(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(v.value if isinstance(v, ast.Constant) else "\x00" for v in node.values)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a, b = _py_str(node.left), _py_str(node.right)
        return (a or "\x00") + (b or "\x00")
    return None


def from_py(src: str):
    """Strings returned under a message-like key in a dict literal."""
    res = []
    for node in ast.walk(ast.parse(src)):
        if not isinstance(node, ast.Dict):
            continue
        for k, v in zip(node.keys, node.values):
            if isinstance(k, ast.Constant) and k.value in PY_KEYS:
                for sub in (v.body, v.orelse) if isinstance(v, ast.IfExp) else (v,):
                    s = _py_str(sub)
                    if s and re.search(r"[A-Za-z]{2}", s) and " " in s:
                        for part in s.split("\x00"):
                            t = norm(part)
                            if t:
                                res.append(("py", t))
    return res


def dictionary(js: str):
    """PT (texto → tradução), WORDS e os modelos TPL, lidos do i18n-pt.js."""
    def block(name, open_, close):
        start = js.index(f"const {name} = {open_}")
        end = js.index(f"\n  {close};", start)
        return js[start + len(f"const {name} = "): end + 4]
    pt = json.loads(re.sub(r",\s*}$", "}", block("PT", "{", "}")))
    words = json.loads(re.sub(r",\s*}$", "}", block("WORDS", "{", "}")))
    tpl = json.loads(re.sub(r",\s*\]$", "]", block("TPL", "[", "]")))
    return pt, words, [re.compile("^" + src + "$") for src, _ in tpl]


def main():
    web = ROOT / "sellbird" / "web"
    pt, words, tpl = dictionary((web / "i18n-pt.js").read_text(encoding="utf-8"))
    items = []
    items += [("index",) + x for x in from_html((web / "index.html").read_text(encoding="utf-8"))]
    items += [("app",) + x for x in from_js((web / "app.js").read_text(encoding="utf-8"))]
    items += [("dash",) + x for x in from_py((ROOT / "sellbird" / "dashboard.py").read_text(encoding="utf-8"))]
    seen, missing = set(), []
    for src, kind, t in items:
        if t in seen or not looks_like_text(t, kind in ("text", "attr", "py")):
            continue
        seen.add(t)
        if t in pt or t in words or any(r.match(t) for r in tpl):
            continue
        missing.append(f"{src:5}  {t}")
    print(f"{len(seen)} textos, {len(pt)} traduções; sem tradução: {len(missing)}")
    for line in missing:
        print("  " + line)


if __name__ == "__main__":
    main()
