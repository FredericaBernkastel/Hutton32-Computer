"""Spade text as HTML with its tokens marked, for the page's listings: `highlight(text)`.

The token classes are those of Spade's own editor grammar (spade-lang/spade-vscode,
syntaxes/spade.tmLanguage.json): keywords, language constants, types, functions and entities,
namespaces, numbers, operators, comments. Each becomes `<span class="X">` with X a letter of
`CLASSES`; brackets, separators and variables stay plain. Every character belongs to a token: a
character the lexer does not know is an error, and the text without its tags is the text given."""
import html
import re

CLASSES = {"c": "comment", "k": "keyword", "l": "language constant, generic parameter", "t": "type", "f": "function, entity",
           "m": "namespace", "n": "number", "o": "operator", "s": "string"}

KEYWORDS = set("as assert decl entity enum extern fn for impl initial inst inv let mod mut pipeline pub reg reset set stage struct "
               "trait type unsafe use where wire else gen if match lib super".split())
CONSTANTS = set("HIGH HIGHIMP LOW false port self true".split())
BUILTIN_TYPES = set("bit bool clock int tri uint Memory Option".split())

TOKEN = re.compile(r"""
    (?P<space>\s+)
  | (?P<comment>//[^\n]*)
  | (?P<block>/\*)
  | (?P<string>"[^"]*")
  | (?P<infix>`\w+`)
  | (?P<number>[0-9]\w*)
  | (?P<ident>[^\W\d]\w*)
  | (?P<op>&&|\|\||\^\^|[!=><]=|->|=>|\.\.|(?:<<|>>|[+\-*])\.?|[&|^=!><~\#/%])
  | (?P<punct>::|[.:,;(){}\[\]])
""", re.X)


def tokens(text):
    """[(kind, text)] of the whole of `text`; block comments nest."""
    out, i = [], 0
    while i < len(text):
        m = TOKEN.match(text, i)
        if not m:
            raise ValueError(f"no Spade token at line {text.count(chr(10), 0, i) + 1}: {text[i:i + 20]!r}")
        kind, end = m.lastgroup, m.end()
        if kind == "block":
            depth, kind = 1, "comment"
            while depth:
                n = re.compile(r"/\*|\*/").search(text, end)
                if not n:
                    raise ValueError(f"a block comment without an end at line {text.count(chr(10), 0, i) + 1}")
                depth, end = depth + (1 if n.group() == "/*" else -1), n.end()
        out.append((kind, text[i:end]))
        i = end
    return out


def classes(toks):
    """The class letter of every token, None for plain ones."""
    code = [i for i, (k, _) in enumerate(toks) if k not in ("space", "comment")]
    out = [{"comment": "c", "string": "s", "number": "n", "op": "o", "infix": "f"}.get(k) for k, _ in toks]
    generic, use = 0, False                      # depth of <...> around types; inside a `use` statement
    for j, i in enumerate(code):
        kind, t = toks[i]
        near = lambda d: toks[code[j + d]][1] if 0 <= j + d < len(code) else ""
        before, after = near(-1), near(1)
        if kind == "ident":
            if t in KEYWORDS:
                out[i], use = "k", use or t == "use"
            elif t in CONSTANTS:
                out[i] = "l"
            elif before in ("struct", "enum", "trait") or t in BUILTIN_TYPES:
                out[i] = "t"
            elif re.fullmatch(r"[A-Z][A-Z0-9_]*", t):
                out[i] = "l"
            elif t[0].isupper():
                out[i] = "t"
            elif before == "mod" or (after == "::" and near(2) != "<"):
                out[i] = "m"
            elif before in ("fn", "entity", "pipeline") or after == "(" or after == "::" or (use and after in (";", ",", "}")):
                out[i] = "f"
        elif t == "<" and (before == "::" or toks[code[j - 1]][0] == "ident" and out[code[j - 1]] in ("t", "f")):
            generic, out[i] = generic + 1, None  # a bracket here, not "less than"
        elif t == ">" and generic:
            generic, out[i] = generic - 1, None
        elif t == ";":
            use = False
    return out


def highlight(text):
    toks = tokens(text)
    out = "".join(html.escape(t) if c is None else f'<span class="{c}">{html.escape(t)}</span>' for (_, t), c in zip(toks, classes(toks)))
    assert html.unescape(re.sub(r"</?span[^>]*>", "", out)) == text, "the marked text is not the text"
    return out
