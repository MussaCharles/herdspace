"""The syntax colors of the code viewer (hopen --view): a small tokenizer for
the common languages, with only the standard library.

Each language is a table (LANGUAGES). Lexer turns the table into one regular
expression, and colors one line at a time: line() returns the spans of the
line, (start, end, style), and the state at its end. The state is None, or a
block comment or a string that goes on to the next line. state_after() finds
only that state, with a smaller expression, so that the viewer can jump to
the end of a large file and color only the lines on the screen.

The tokenizer has no grammar, so some cases are wrong: nested generics, the
inside of f-strings, and here-documents of the shell. A new language is a new
table. The styles are the names of SYNTAX in mode.py.
"""
import os
import re

C_KEYS = ("if else for while do switch case default break continue return goto sizeof typedef struct enum union "
          "const static extern void int char long short float double unsigned signed bool auto register volatile "
          "inline restrict true false NULL nullptr class public private protected new delete this namespace using "
          "template typename try catch throw virtual override final operator friend constexpr noexcept "
          "@interface @implementation @end @property @protocol self nil YES NO")
JAVA_KEYS = ("abstract assert boolean break byte case catch char class const continue default do double else enum "
             "extends final finally float for goto if implements import instanceof int interface long native new "
             "package private protected public return short static strictfp super switch synchronized this throw "
             "throws transient try void volatile while var record sealed permits yield true false null")
KOTLIN_KEYS = ("as break class continue do else false for fun if in interface is null object package return super "
               "this throw true try typealias typeof val var when while by catch constructor delegate dynamic field "
               "file finally get import init param property receiver set setparam where actual abstract annotation "
               "companion const crossinline data enum expect external final infix inline inner internal lateinit "
               "noinline open operator out override private protected public reified sealed suspend tailrec vararg")
CSHARP_KEYS = ("abstract as base bool break byte case catch char checked class const continue decimal default "
               "delegate do double else enum event explicit extern false finally fixed float for foreach goto if "
               "implicit in int interface internal is lock long namespace new null object operator out override "
               "params private protected public readonly ref return sbyte sealed short sizeof stackalloc static "
               "string struct switch this throw true try typeof uint ulong unchecked unsafe ushort using virtual "
               "void volatile while var async await record init get set value yield")
JS_KEYS = ("abstract async await break case catch class const continue debugger default delete do else enum export "
           "extends finally for from function if implements import in instanceof interface let new of private "
           "protected public readonly return static super switch this throw try type typeof var void while with "
           "yield true false null undefined as declare namespace keyof satisfies")

# A table holds: line, the starts of a line comment; multi, the (opener,
# closer, style) of block comments and strings over many lines; quotes, the
# quote characters of one-line strings; keys, the keywords. Options: nocase
# (keywords in any case), key (a key before ":" or "="), head (a [table]
# line), var (shell variables), lead (an expression at the start of a line,
# a keyword), tag and attr (HTML), whole (a line that starts with a prefix
# gets one style), words (False: no color for other words), types (False: a
# capital letter does not make a type), at (CSS @rules and decorators), hex
# (CSS colors).
LANGUAGES = {
    "python": dict(line=("#",), multi=(('"""', '"""', "str"), ("'''", "'''", "str")), quotes="\"'", at=True,
                   keys="and as assert async await break class continue def del elif else except finally for from "
                        "global if import in is lambda nonlocal not or pass raise return try while with yield match "
                        "case type True False None self cls"),
    "js": dict(line=("//",), multi=(("/*", "*/", "com"), ("`", "`", "str")), quotes="\"'", keys=JS_KEYS, at=True),
    "go": dict(line=("//",), multi=(("/*", "*/", "com"), ("`", "`", "str")), quotes="\"'",
               keys="break case chan const continue default defer else fallthrough for func go goto if import "
                    "interface map package range return select struct switch type var true false nil iota"),
    "rust": dict(line=("//",), multi=(("/*", "*/", "com"),), quotes="\"",
                 keys="as async await break const continue crate dyn else enum extern fn for if impl in let loop "
                      "match mod move mut pub ref return self Self static struct super trait type unsafe use where "
                      "while true false"),
    "swift": dict(line=("//",), multi=(("/*", "*/", "com"), ('"""', '"""', "str")), quotes="\"", at=True,
                  keys="actor associatedtype async await break case catch class continue default defer deinit do "
                       "else enum extension fallthrough false fileprivate for func guard if import in init inout "
                       "internal is let nil open operator private protocol public repeat rethrows return self Self "
                       "some any static struct subscript super switch throw throws true try typealias var where "
                       "while"),
    "c": dict(line=("//",), multi=(("/*", "*/", "com"),), quotes="\"'", keys=C_KEYS,
              lead=r"\s*#\s*\w+"),
    "java": dict(line=("//",), multi=(("/*", "*/", "com"), ('"""', '"""', "str")), quotes="\"'", keys=JAVA_KEYS,
                 at=True),
    "kotlin": dict(line=("//",), multi=(("/*", "*/", "com"), ('"""', '"""', "str")), quotes="\"'",
                   keys=KOTLIN_KEYS, at=True),
    "csharp": dict(line=("//",), multi=(("/*", "*/", "com"),), quotes="\"'", keys=CSHARP_KEYS,
                   lead=r"\s*#\s*\w+"),
    "php": dict(line=("//", "#"), multi=(("/*", "*/", "com"),), quotes="\"'", var=True,
                keys="abstract and array as break callable case catch class clone const continue declare default "
                     "do echo else elseif empty enddeclare endfor endforeach endif endswitch endwhile enum extends "
                     "final finally fn for foreach function global goto if implements include include_once "
                     "instanceof insteadof interface isset list match namespace new or print private protected "
                     "public readonly require require_once return static switch throw trait try unset use var while "
                     "xor yield true false null self parent"),
    "ruby": dict(line=("#",), multi=(("=begin", "=end", "com"),), quotes="\"'", var=True,
                 keys="BEGIN END alias and begin break case class def defined? do else elsif end ensure false for "
                      "if in module next nil not or redo rescue retry return self super then true undef unless "
                      "until when while yield require attr_reader attr_writer attr_accessor private protected public"),
    "lua": dict(line=("--",), multi=(("--[[", "]]", "com"), ("[[", "]]", "str")), quotes="\"'",
                keys="and break do else elseif end false for function goto if in local nil not or repeat return "
                     "then true until while self"),
    "shell": dict(line=("#",), multi=(), quotes="\"'", var=True, types=False,
                  keys="if then else elif fi for while until do done case esac in function select return exit local "
                       "export readonly declare set unset shift break continue true false source alias eval exec "
                       "trap wait"),
    "json": dict(line=("//",), multi=(("/*", "*/", "com"),), quotes="\"", keys="true false null", key=True,
                 words=False),
    "yaml": dict(line=("#",), multi=(), quotes="\"'", keys="true false null yes no on off", key=True, words=False,
                 lead=r"\s*(?:---|\.\.\.)\s*$"),
    "toml": dict(line=("#",), multi=(('"""', '"""', "str"), ("'''", "'''", "str")), quotes="\"'",
                 keys="true false", key=True, head=True, words=False),
    "ini": dict(line=("#", ";"), multi=(), quotes="\"'", keys="true false yes no on off", key=True, head=True,
                words=False),
    "html": dict(line=(), multi=(("<!--", "-->", "com"),), quotes="\"'", keys="", tag=True, words=False),
    "css": dict(line=(), multi=(("/*", "*/", "com"),), quotes="\"'", keys="!important", key=True, at=True, hex=True,
                words=False),
    "sql": dict(line=("--",), multi=(("/*", "*/", "com"),), quotes="'\"", nocase=True, types=False,
                keys="add all alter and any as asc begin between by case check column commit constraint create "
                     "cross database default delete desc distinct drop else end exists foreign from full group "
                     "having if in index inner insert into is join key left like limit not null on or order outer "
                     "primary references returning right rollback select set table then transaction truncate union "
                     "unique update using values view when where with integer int text varchar boolean bigint "
                     "serial timestamp date real true false"),
    "dockerfile": dict(line=("#",), multi=(), quotes="\"'", var=True, types=False, words=False, keys="",
                       lead=r"\s*(?i:from|run|cmd|label|maintainer|expose|env|add|copy|entrypoint|volume|user|"
                            r"workdir|arg|onbuild|stopsignal|healthcheck|shell)\b"),
    "make": dict(line=("#",), multi=(), quotes="\"'", var=True, types=False, words=False,
                 keys="ifeq ifneq ifdef ifndef else endif include define endef export override",
                 lead=r"[\w./%$(){}-]+(?=\s*::?(?!=))"),
    "markdown": dict(line=(), multi=(("```", "```", "str"),), quotes="`", keys="", words=False, types=False,
                     lead=r"\s{0,3}(?:#{1,6}\s.*|[-*+]\s|\d+[.)]\s|>)"),
    "diff": dict(line=(), multi=(), quotes="", keys="", words=False, types=False,
                 whole=(("+++", "head"), ("---", "head"), ("diff ", "head"), ("index ", "com"), ("@@", "type"),
                        ("+", "add"), ("-", "del"))),
}

# The definitions of each language, for symbols.py (go to symbol, the outline,
# and folding), with no language server. A row is (kind, regular expression):
# the expression is matched at the start of a line, and its group "n" is the
# name. The tokenizer says whether the line starts inside a comment or a
# string, and then it does not count. A new language adds its rows here.
# BLOCKS says how the blocks of a language end: "brace" ({ } and, in JSON,
# [ ]), "indent" (a deeper indentation), or "heading" (a section goes on to
# the next heading of the same or a higher level). LEVELS keeps only the keys
# of the top levels (YAML and JSON).
_MOD = r"(?:(?:pub|public|private|protected|internal|export|default|static|final|abstract|open|override|async|unsafe|extern|const|sealed|partial|virtual|data|inline|suspend|fileprivate|public\(set\)|mutating|nonmutating|@\w+)\s+)*"
DEFS = {
    "python": (("class", r"\s*class\s+(?P<n>\w+)"), ("function", r"\s*(?:async\s+)?def\s+(?P<n>\w+)"),
               ("constant", r"(?P<n>[A-Z][A-Z0-9_]+)\s*(?::[^=]+)?=(?!=)")),
    "js": (("function", r"\s*" + _MOD + r"function\s*\*?\s*(?P<n>[\w$]+)"),
           ("class", r"\s*" + _MOD + r"class\s+(?P<n>[\w$]+)"),
           ("interface", r"\s*" + _MOD + r"interface\s+(?P<n>[\w$]+)"),
           ("enum", r"\s*" + _MOD + r"(?:const\s+)?enum\s+(?P<n>[\w$]+)"),
           ("type", r"\s*" + _MOD + r"type\s+(?P<n>[\w$]+)\s*(?:<[^=]*>)?\s*="),
           ("module", r"\s*" + _MOD + r"(?:namespace|module)\s+(?P<n>[\w$.]+)"),
           ("function", r"\s*" + _MOD + r"(?:const|let|var)\s+(?P<n>[\w$]+)\s*(?::[^=]+)?=\s*(?:async\s*)?"
                        r"(?:function\b|\([^)]*\)\s*(?::[^=]+)?=>|[\w$]+\s*=>)"),
           ("constant", r"(?:export\s+)?const\s+(?P<n>[A-Z][A-Z0-9_]+)\s*(?::[^=]+)?="),
           ("method", r"\s+(?:(?:public|private|protected|static|async|readonly|override|abstract|get|set)\s+)*"
                      r"\*?(?P<n>(?!(?:if|for|while|switch|catch|function|return|with|else|do|try|await|new|typeof)\b)"
                      r"[A-Za-z_$][\w$]*)\s*(?:<[^>]*>)?\([^)]*\)?\s*(?::\s*[^{;=]+)?\{\s*$")),
    "go": (("function", r"func\s+(?P<n>\w+)"), ("method", r"func\s+\([^)]*\)\s*(?P<n>\w+)"),
           ("struct", r"type\s+(?P<n>\w+)\s+(?:\[[^\]]*\]\s*)?struct\b"),
           ("interface", r"type\s+(?P<n>\w+)\s+(?:\[[^\]]*\]\s*)?interface\b"),
           ("type", r"type\s+(?P<n>\w+)\s+(?!struct\b|interface\b)\S"),
           ("constant", r"const\s+(?P<n>\w+)"), ("variable", r"var\s+(?P<n>\w+)")),
    "rust": (("function", r"\s*" + _MOD + r"fn\s+(?P<n>\w+)"), ("struct", r"\s*" + _MOD + r"struct\s+(?P<n>\w+)"),
             ("enum", r"\s*" + _MOD + r"enum\s+(?P<n>\w+)"), ("interface", r"\s*" + _MOD + r"trait\s+(?P<n>\w+)"),
             ("module", r"\s*" + _MOD + r"impl(?:<[^>]*>)?\s+(?P<n>[^{]*?)\s*(?:\{|where\b|$)"),
             ("module", r"\s*" + _MOD + r"mod\s+(?P<n>\w+)"),
             ("constant", r"\s*" + _MOD + r"(?:const|static)\s+(?:mut\s+)?(?P<n>\w+)\s*:"),
             ("type", r"\s*" + _MOD + r"type\s+(?P<n>\w+)")),
    "swift": (("class", r"\s*" + _MOD + r"(?:final\s+)?(?:class|actor)\s+(?P<n>\w+)"),
              ("struct", r"\s*" + _MOD + r"struct\s+(?P<n>\w+)"), ("enum", r"\s*" + _MOD + r"enum\s+(?P<n>\w+)"),
              ("interface", r"\s*" + _MOD + r"protocol\s+(?P<n>\w+)"),
              ("module", r"\s*" + _MOD + r"extension\s+(?P<n>[\w.]+)"),
              ("function", r"\s*" + _MOD + r"func\s+(?P<n>[^\s(<]+)"), ("function", r"\s*" + _MOD + r"(?P<n>init)\s*[?!]?\("),
              ("type", r"\s*" + _MOD + r"typealias\s+(?P<n>\w+)")),
    "c": (("struct", r"\s*(?:typedef\s+)?(?:struct|union)\s+(?P<n>\w+)\s*(?::[^{]*)?(?:\{|$)"),
          ("enum", r"\s*(?:typedef\s+)?enum\s+(?:class\s+)?(?P<n>\w+)\s*(?::[^{]*)?(?:\{|$)"),
          ("class", r"\s*(?:template\s*<[^>]*>\s*)?class\s+(?P<n>\w+)\s*(?::[^{;]*)?(?:\{|$)"),
          ("module", r"\s*namespace\s+(?P<n>[\w:]+)"), ("interface", r"@(?:interface|protocol)\s+(?P<n>\w+)"),
          ("constant", r"\s*#\s*define\s+(?P<n>\w+)"),
          ("function", r"(?!(?:if|for|while|switch|return|else|do|typedef|using|case|sizeof)\b)"
                       r"[A-Za-z_][\w\s\*&:<>,~]*?[\s\*&](?P<n>[A-Za-z_~][\w:~]*)\s*\([^;]*$"),
          ("function", r"[-+]\s*\([^)]*\)\s*(?P<n>\w+)")),
    "java": (("class", r"\s*" + _MOD + r"(?:class|record)\s+(?P<n>\w+)"), ("interface", r"\s*" + _MOD + r"@?interface\s+(?P<n>\w+)"),
             ("enum", r"\s*" + _MOD + r"enum\s+(?P<n>\w+)"),
             ("method", r"\s+" + _MOD + r"(?:<[^>]*>\s+)?[\w<>\[\],.? ]+\s+(?P<n>(?!(?:if|for|while|switch|catch|return|else|new|throw)\b)\w+)\s*\([^;]*$")),
    "kotlin": (("class", r"\s*" + _MOD + r"(?:class|object)\s+(?P<n>\w+)"), ("interface", r"\s*" + _MOD + r"interface\s+(?P<n>\w+)"),
               ("function", r"\s*" + _MOD + r"fun\s+(?:<[^>]*>\s*)?(?:[\w.<>?]+\.)?(?P<n>\w+)")),
    "csharp": (("class", r"\s*" + _MOD + r"(?:class|record)\s+(?P<n>\w+)"), ("struct", r"\s*" + _MOD + r"struct\s+(?P<n>\w+)"),
               ("interface", r"\s*" + _MOD + r"interface\s+(?P<n>\w+)"), ("enum", r"\s*" + _MOD + r"enum\s+(?P<n>\w+)"),
               ("module", r"\s*namespace\s+(?P<n>[\w.]+)"),
               ("method", r"\s+" + _MOD + r"[\w<>\[\],.?]+\s+(?P<n>(?!(?:if|for|foreach|while|switch|catch|return|else|new|throw|using|lock)\b)\w+)\s*\([^;]*$")),
    "php": (("class", r"\s*" + _MOD + r"(?:class|trait|enum)\s+(?P<n>\w+)"), ("interface", r"\s*interface\s+(?P<n>\w+)"),
            ("function", r"\s*" + _MOD + r"function\s+&?(?P<n>\w+)")),
    "ruby": (("class", r"\s*class\s+(?P<n>[\w:]+)"), ("module", r"\s*module\s+(?P<n>[\w:]+)"),
             ("function", r"\s*def\s+(?:self\.)?(?P<n>[\w?!=]+)")),
    "lua": (("function", r"\s*(?:local\s+)?function\s+(?P<n>[\w.:]+)"),
            ("function", r"\s*(?:local\s+)?(?P<n>[\w.]+)\s*=\s*function\b")),
    "shell": (("function", r"\s*function\s+(?P<n>[\w:.-]+)"), ("function", r"\s*(?P<n>[\w:.-]+)\s*\(\)\s*\{?")),
    "json": (("property", r"\s*\"(?P<n>[^\"]+)\"\s*:"),),
    "yaml": (("property", r"\s*(?:-\s+)?(?P<n>[\w./-]+|\"[^\"]*\"|'[^']*')\s*:(?:\s|$)"),),
    "toml": (("table", r"\s*\[\[?(?P<n>[^\]\n]+)\]\]?"),),
    "ini": (("table", r"\s*\[(?P<n>[^\]\n]+)\]"),),
    "css": (("class", r"(?P<n>[.#@]?[\w:*,>+~ .#-]+?)\s*\{\s*$"),),
    "sql": (("table", r"\s*create\s+(?:or\s+replace\s+)?(?:temp(?:orary)?\s+)?(?:table|view|materialized\s+view)\s+(?:if\s+not\s+exists\s+)?(?P<n>[\w.\"]+)"),
            ("function", r"\s*create\s+(?:or\s+replace\s+)?(?:function|procedure|trigger)\s+(?P<n>[\w.\"]+)"),
            ("module", r"\s*create\s+(?:unique\s+)?index\s+(?:if\s+not\s+exists\s+)?(?P<n>[\w.\"]+)")),
    "dockerfile": (("module", r"(?P<n>(?i:from)\s+\S+(?:\s+as\s+\S+)?)"),),
    "make": (("function", r"(?P<n>[\w./%$(){}-]+(?:\s+[\w./%$(){}-]+)*)\s*::?(?!=)"), ("variable", r"(?P<n>[A-Z_][A-Z0-9_]*)\s*[:?+]?=")),
    "markdown": (("heading", r"\s{0,3}#{1,6}\s+(?P<n>.+?)\s*#*\s*$"),),
}
BLOCKS = {
    "python": "indent", "yaml": "indent", "ruby": "indent", "lua": "indent", "shell": "indent", "html": "indent",
    "dockerfile": "heading", "make": "indent", "sql": "indent", "markdown": "heading", "toml": "heading",
    "ini": "heading", "diff": "heading",
}
LEVELS = {"json": 2, "yaml": 2}

EXTENSIONS = {
    "py": "python", "pyi": "python", "pyw": "python",
    "js": "js", "mjs": "js", "cjs": "js", "jsx": "js", "ts": "js", "tsx": "js", "mts": "js", "cts": "js",
    "go": "go", "rs": "rust", "swift": "swift",
    "c": "c", "h": "c", "cc": "c", "cpp": "c", "cxx": "c", "hpp": "c", "hh": "c", "hxx": "c", "m": "c", "mm": "c",
    "java": "java", "kt": "kotlin", "kts": "kotlin", "cs": "csharp", "php": "php", "rb": "ruby", "rake": "ruby",
    "lua": "lua", "sh": "shell", "bash": "shell", "zsh": "shell", "ksh": "shell",
    "json": "json", "jsonc": "json", "json5": "json", "yaml": "yaml", "yml": "yaml", "toml": "toml",
    "ini": "ini", "cfg": "ini", "conf": "ini", "properties": "ini", "env": "ini",
    "html": "html", "htm": "html", "xml": "html", "svg": "html", "xhtml": "html", "plist": "html", "vue": "html",
    "css": "css", "scss": "css", "less": "css", "sql": "sql", "dockerfile": "dockerfile", "mk": "make",
    "md": "markdown", "markdown": "markdown", "diff": "diff", "patch": "diff",
}
NAMES = {
    "dockerfile": "dockerfile", "containerfile": "dockerfile", "makefile": "make", "gnumakefile": "make",
    ".bashrc": "shell", ".bash_profile": "shell", ".profile": "shell", ".zshrc": "shell", ".zshenv": "shell",
    ".zprofile": "shell", "gemfile": "ruby", "rakefile": "ruby", ".gitconfig": "ini", ".editorconfig": "ini",
    "pkgbuild": "shell",
}
SHEBANG = (("python", "python"), ("node", "js"), ("deno", "js"), ("bun", "js"), ("ruby", "ruby"), ("lua", "lua"),
           ("php", "php"), ("bash", "shell"), ("zsh", "shell"), ("sh", "shell"))
STYLES = {"c": "com", "s": "str", "n": "num", "h": "head", "v": "var", "k": "fn", "l": "kw", "t": "kw",
          "a": "fn", "x": "num", "d": "type"}


def language_of(path, first_line=""):
    """The language of the file PATH, from its name or its first line, or
    None."""
    name = os.path.basename(path).lower()
    if name in NAMES:
        return NAMES[name]
    if name.startswith("dockerfile.") or name.endswith(".dockerfile"):
        return "dockerfile"
    ext = name.rpartition(".")[2] if "." in name.lstrip(".") else ""
    if ext in EXTENSIONS:
        return EXTENSIONS[ext]
    if first_line.startswith("#!"):
        words = re.split(r"[\s/]+", first_line[2:])
        for word, lang in SHEBANG:
            if any(w == word or w.startswith(word + ".") or re.fullmatch(re.escape(word) + r"[\d.]*", w)
                   for w in words):
                return lang
    return None


class Lexer:
    """The compiled table of one language."""

    def __init__(self, name):
        spec = LANGUAGES[name]
        self.name = name
        self.nocase = spec.get("nocase", False)
        self.words = frozenset(k.lower() if self.nocase else k for k in spec["keys"].split())
        self.color_words = spec.get("words", True)
        self.types = spec.get("types", True)
        self.whole = spec.get("whole", ())
        self.openers = {o: (c, style) for o, c, style in spec["multi"]}
        multi = "|".join(re.escape(o) for o in sorted(self.openers, key=len, reverse=True))
        line = "|".join(re.escape(p) for p in spec["line"])
        quotes = spec["quotes"]
        string = "|".join(f"{re.escape(q)}(?:\\\\.|[^{re.escape(q)}\\\\])*{re.escape(q)}?" for q in quotes)
        parts = []
        if spec.get("lead"):
            parts.append(f"(?P<l>^(?:{spec['lead']}))")
        if multi:
            parts.append(f"(?P<ml>{multi})")
        if line:
            parts.append(f"(?P<c>(?:{line}).*)")
        if spec.get("head"):
            parts.append(r"(?P<h>^\s*\[\[?[^\]\n]*\]\]?)")
        if spec.get("tag"):
            parts.append(r"(?P<t></?[A-Za-z!?][\w:.-]*|/?>|\?>)")
            parts.append(r"(?P<a>[\w:.-]+(?=\s*=))")
            parts.append(r"(?P<x>&#?\w+;)")
        if spec.get("key"):
            parts.append(r"(?P<k>(?:\"(?:\\.|[^\"\\])*\"|'[^']*'|[\w.-]+)(?=\s*[:=](?:\s|$|\{|\[|\"|')))")
        if string:
            parts.append(f"(?P<s>{string})")
        if spec.get("hex"):
            parts.append(r"(?P<x>#[0-9a-fA-F]{3,8}\b)")
        parts.append(r"(?P<n>\b0[xXbBoO][0-9a-fA-F_]+\b|\b\d[\d_]*(?:\.\d+)?(?:[eE][+-]?\d+)?\b)")
        if spec.get("var"):
            parts.append(r"(?P<v>\$(?:\{[^}]*\}|\(\w+\)|\w+|[@#?$!*0-9]))")
        if spec.get("at"):
            parts.append(r"(?P<d>@[A-Za-z_][\w.-]*)")
        parts.append(r"(?P<w>[A-Za-z_][\w?]*)" if name == "ruby" else
                     r"(?P<w>@?[A-Za-z_]\w*)" if name == "c" else r"(?P<w>[A-Za-z_]\w*)")
        self.regex = re.compile("|".join(parts))
        # The smaller expression of state_after: only what can open or hide
        # a block comment or a string over many lines.
        scan = [f"(?P<ml>{multi})"] if multi else []
        if line:
            scan.append(f"(?P<c>{line})")
        if string:
            scan.append(f"(?P<s>{string})")
        self.scan = re.compile("|".join(scan)) if multi else None
        self.has_state = bool(multi)

    def state_after(self, text, state):
        """The state at the end of TEXT, a line that starts in STATE."""
        if not self.scan:
            return None
        pos = 0
        if state:
            end = text.find(state[0])
            if end < 0:
                return state
            pos = end + len(state[0])
        while True:
            m = self.scan.search(text, pos)
            if not m:
                return None
            kind = m.lastgroup
            if kind == "c":
                return None
            if kind == "ml":
                closer = self.openers[m.group()]
                end = text.find(closer[0], m.end())
                if end < 0:
                    return closer
                pos = end + len(closer[0])
            else:
                pos = m.end()

    def line(self, text, state):
        """(spans, state at the end) of TEXT, a line that starts in STATE. A
        span is (start, end, style)."""
        spans = []
        pos = 0
        if state:
            closer, style = state
            end = text.find(closer)
            if end < 0:
                return ([(0, len(text), style)] if text else []), state
            end += len(closer)
            spans.append((0, end, style))
            pos, state = end, None
        elif self.whole:
            for prefix, style in self.whole:
                if text.startswith(prefix):
                    return [(0, len(text), style)], None
            return [], None
        words, nocase, color_words, types = self.words, self.nocase, self.color_words, self.types
        search = self.regex.search
        while True:
            m = search(text, pos)
            if not m:
                break
            kind = m.lastgroup
            start, end = m.span()
            if kind == "w":
                word = m.group()
                if (word.lower() if nocase else word) in words:
                    spans.append((start, end, "kw"))
                elif color_words:
                    if text.startswith("(", end):
                        spans.append((start, end, "fn"))
                    elif types and word[0].isupper() and not word.isupper():
                        spans.append((start, end, "type"))
            elif kind == "ml":
                closer, style = self.openers[m.group()]
                close_at = text.find(closer, end)
                if close_at < 0:
                    spans.append((start, len(text), style))
                    return spans, (closer, style)
                end = close_at + len(closer)
                spans.append((start, end, style))
            else:
                spans.append((start, end, STYLES[kind]))
            pos = max(end, start + 1)
        return spans, state


_LEXERS = {}


def lexer(name):
    """The Lexer of the language NAME, compiled once."""
    if name not in _LEXERS:
        _LEXERS[name] = Lexer(name)
    return _LEXERS[name]
