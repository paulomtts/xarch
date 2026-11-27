"""The reader of TypeScript (a LanguageReader, which SourceTrees hands a profile's reads of TypeScript): parses a file
with tree-sitter's TypeScript grammars, never running it. tree-sitter comes with the extra xarch[typescript], and is
imported only when a file is first read or a text first parsed: SourceTrees lists the files with no parser, and a
reader whose extra is not installed refuses the read, saying how to install it.

A file is read as UTF-8; one that is not UTF-8, or cannot be read, holds why as its unreadable error, worded as every
reader words it. A leading byte-order mark is dropped before the text is parsed, and counts for nothing. A file whose
name ends in .tsx is parsed with the grammar of TSX, which reads JSX elements (and refuses `<T>x`, a cast written so);
every other ending (.ts, .mts, .cts), and a text in no file, with the grammar of TypeScript.

The text's lines are the editor's: a line ends at a line feed, a carriage return and line feed, or a carriage return
alone, and the last line counts though no break ends it (file.lines). A column is counted in characters from 0, never
in tree-sitter's bytes.

A file that does not parse holds as its error the first node tree-sitter marks as an error or as missing, in the order
of the text, at its line from 1: `unexpected "<text>"`, the first line of the error node's first token (a whole
string or template when that token opens one), or `missing "<kind>"`, the kind of token the grammar expected there,
each quoted as a JSON string, so that a quote it holds is escaped. tree-sitter's grammar accepts some text the compiler refuses,
since it is not the compiler's parser (syntax is partial). A file that does not parse holds nothing else.

A comment is each comment node of the tree: its text as written, where it lies (from its first character to past its
last, its last line given when it ends on another), and its marker: `/**` for a doc comment, one opening `/**` with
more than the closing after it (so that `/**/` and `/***/` are block comments), `/*` for any other block, and `//`
for a line comment. Text inside a string or a template literal is never a comment, nor is the shebang line (`#!`).

An import is each statement or call that imports, at its first line, its last given when it spans more, in the order
of the text: `import x from "m"` takes `default`, bound to x (an alias of `default`); `import { a, b as c } from "m"`
takes a and b, b bound to c; `import * as ns from "m"`, `import "m"`, `import x = require("m")` and `export * as ns
from "m"` take the module whole; `export { a } from "m"` takes a, and an alias there is the name it passes a on as;
`export * from "m"` takes every name m makes public, written `*`; `import("m")`, and a call `require("m")` where no
scope binds require (a parameter, a declaration, a catch clause or an import of the name; a `declare` binds nothing),
take the module whole. A call of either whose argument is not a string (or a template with no substitution) imports
what it computes: its module is empty, its text the call as written, and it is unresolved. Statements written
`import type` or `export type` are type-only; in `import { type A, B } from "m"` the names marked `type` are a second,
type-only import at the same line, after the one of the rest, and when every name is marked there is only that one.
No name an import takes is withheld: what a file passes on is public.

A specifier written `./`, `../`, `.` or `..` is followed on the file system from the importing file's folder, its
`.` and `..` steps taken as written (never resolving a link), to the first file that is there of: the path as written
when it ends in .ts, .tsx, .mts or .cts; else, for a path ending in the compiled file's ending NodeNext writes, the
files tsc looks for in its place (.js as .ts, .tsx, then .d.ts; .jsx as .tsx; .mjs as .mts, then .d.mts; .cjs as
.cts, then .d.cts); else, the path written with no such ending, it with .ts, .tsx and .d.ts added, then its
index.ts and its index.tsx. A path that names a folder (`.`, `..`, or one ending in `/`) is only its index.ts or
index.tsx. Each place is looked up, never opened. The file found is named as the language names it: no ending (only
the last one: `types.d.ts` is `types.d`), and an index.ts or index.tsx stands for its folder. When the folder the
specifier climbs to is in the importing file's own root, the import is relative: up is how many folders it climbs,
and its module the found file's steps below that folder. When it climbs out of the root, to a file below the root's
folder (the project folder), it is an import from the top: its module the file's steps from the project folder (so a
test's `../../src/core/x.ts` is `src.core.x`, as a Python test names it). One that climbs above the project folder,
finds no file, or is in a text read with no file is unresolved and relative, up how many folders it climbs and its
module the steps it writes, named as the language names them.

Any other specifier is an outside package, its first step the package (a scope and a name joined, `@scope/pkg`) and
then each segment after a `/`; a builtin written without `node:` is written with it when the standard modules the
reader is handed hold that form, but for node:sea, node:sqlite and node:test, which Node has only by that name (a
bare `sqlite` or `test` is a package of the registry), and the import is of the standard library when they hold its first step. A specifier
starting `#` (a name package.json's imports maps) or `/` is unresolved, its module the specifier whole.

The names an import takes that the file never mentions are kept as unmentioned, by the import's line and the name
taken: a name whose bound name no identifier or type outside an import statement and an export list mentions, and
every name an `export ... from` takes, which binds none in the file. A whole-module import, and `export *`, take none.

Every walk of the tree is iterative, by tree-sitter's cursor, so that a deeply nested expression never exhausts
Python's stack.

With a cache folder and the folder of the reader's own code, each file read is kept there, keyed as FsSourceTree keys
it, with the names the language binds without an import too, and with the versions of tree-sitter and its grammars in
the code's digest, along with each place its relative imports looked up below the project folder and whether a file
was there: a file read again whose text is the same, read the same way, by the same code, whose relative imports find
the same, is not parsed again.
"""
from __future__ import annotations

import bisect
import json
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from importlib import metadata
from pathlib import Path
from typing import Any

from xarch.kernel.logic.placement import module_steps
from xarch.kernel.placement import Marks
from xarch.kernel.source import Import, Unparsable
from xarch.modules.rules.adapters.read_cache import Looked, ReadCache
from xarch.modules.rules.domain.errors import ReaderUnavailable
from xarch.modules.rules.domain.parsed import Comment, SourceFile
from xarch.platform.filesystem import FileSystem
from xarch.profile_values.language import InterfaceMark, RecordMark
from xarch.profile_values.testing import TableForm, TestForm

MISSING = ("needs its reader, which is not installed: install xarch with the extra, "
           "`uv tool install 'xarch[typescript] @ git+https://github.com/paulomtts/xarch'` or "
           "`pip install 'xarch[typescript] @ git+https://github.com/paulomtts/xarch'`")
"""Why a TypeScript profile is refused when the extra that brings tree-sitter is not installed."""
TSX = ".tsx"
"""The ending of a file parsed with the grammar of TSX."""
_QUOTED = ("string", "template_string")
"""The nodes whose opening token is read with the whole node, so that an error at one quotes what it holds."""
_BREAK = re.compile(r"\r\n|\r|\n")
"""What ends a line, as an editor reads it."""
ENDINGS = (".ts", ".tsx", ".mts", ".cts")
"""The endings of a file the reader reads."""
INDEX = ("index.ts", "index.tsx")
"""The files that stand for the folder holding them, in the order a folder's import looks for them."""
_MARKS = Marks(ENDINGS, INDEX)
"""How the language names a file it finds: no ending, and an index file is its folder."""
_COMPILED = {".js": (".ts", ".tsx", ".d.ts"), ".jsx": (".tsx",), ".mjs": (".mts", ".d.mts"),
             ".cjs": (".cts", ".d.cts")}
"""The ending a compiled file carries, which NodeNext writes in an import, with the endings of the files it may be
compiled from or declared by, in the order tsc looks for them."""
_PREFIXED = frozenset({"node:sea", "node:sqlite", "node:test"})
"""The builtins Node has only by their node: name: written without it, each is a package of the registry."""
_ADDED = (".ts", ".tsx", ".d.ts")
"""The endings added, in order, to a path an import writes with none."""
_FUNCTIONS = frozenset({"function_declaration", "generator_function_declaration", "function_expression",
                        "generator_function", "arrow_function", "method_definition", "program"})
"""The nodes a `var` declaration binds its names in."""
_BLOCKS = _FUNCTIONS | {"statement_block", "for_statement", "for_in_statement", "switch_body", "class_body"}
"""The nodes a `let`, `const`, function or class declaration binds its name in."""
_PATTERNS = {"object_pattern": "", "array_pattern": "", "rest_pattern": "", "pair_pattern": "value",
             "assignment_pattern": "left", "object_assignment_pattern": "left"}
"""The patterns a bound name may sit in, with the field of the pattern it binds in ("": any)."""
_OWN = {"arrow_function": "parameter", "catch_clause": "parameter", "for_in_statement": "left",
        "function_expression": "name", "generator_function": "name", "class": "name"}
"""The nodes that bind a name in themselves, with the field the name is written in."""
_DECLARATIONS = frozenset({"function_declaration", "generator_function_declaration", "class_declaration",
                           "abstract_class_declaration"})
"""The declarations that bind their name in the block they are in."""
_MENTIONS = frozenset({"identifier", "type_identifier", "shorthand_property_identifier"})
"""The nodes that mention a name."""


class TreeSitterSourceTree:
    """The TypeScript files below a root read parsed by tree-sitter, with the parsers grammars builds (None: its own,
    from the extra); with a cache folder and the folder of the reader's own code, what is read is kept there as
    FsSourceTree keeps it."""

    LANGUAGE = "typescript"

    def __init__(self, fs: FileSystem, reads: ReadCache, grammars: Callable[[], tuple[Any, Any]] | None = None):
        self._fs, self._reads, self._grammars = fs, reads, grammars or self.grammars
        self._parsers: tuple[Any, Any] | None = None
        self._version: str | None = None

    def read(self, root: Path, paths: list[tuple[str, ...]], tables: tuple[TableForm, ...] = (),
             immutable: tuple[RecordMark, ...] = (), interface: tuple[InterfaceMark, ...] = (), *,
             standard: frozenset[str], private: str, special: str, declared: tuple[TestForm, ...] = (),
             globals: tuple[tuple[str, ...], ...] = (), language: str = "",
             predefined: frozenset[str] = frozenset()) -> list[SourceFile]:
        """Each file below root, read as UTF-8 and parsed; one that is not UTF-8, or cannot be read, holds why as its
        error, as one that does not parse does. Refused when the extra is not installed."""
        parsers = self._loaded()
        handed = (tables, immutable, interface, tuple(sorted(standard)), private, special, declared, globals,
                  tuple(sorted(predefined)))

        def parse(name: str, path: tuple[str, ...], text: str) -> tuple[SourceFile, Looked]:
            places = _Places((root.name, *path[:-1]), root.parent, self._fs, {})
            read = _parsed(name, path, text, parsers[1] if path[-1].endswith(TSX) else parsers[0], standard, places)
            return read, tuple((places.seen or {}).items())

        return self._reads.read(self.LANGUAGE, root, paths, handed, self.version(), parse,
                                _Places((), root.parent, self._fs).exists)

    def version(self) -> str:
        """A digest of the reader's own code, every source file below its folder by path and content, and of the
        versions of tree-sitter and its grammars."""
        if self._version is None:
            self._version = self._reads.code_digest("*.py", (
                f"tree-sitter {metadata.version('tree-sitter')}",
                f"tree-sitter-typescript {metadata.version('tree-sitter-typescript')}"))
        return self._version

    def parsed(self, text: str, standard: frozenset[str], *, private: str, special: str,
               immutable: tuple[RecordMark, ...] = (), interface: tuple[InterfaceMark, ...] = (), language: str = "",
               predefined: frozenset[str] = frozenset()) -> SourceFile:
        return _parsed("", (), text, self._loaded()[0], standard)

    @staticmethod
    def grammars() -> tuple[Any, Any]:
        """A parser of TypeScript and one of TSX, imported only now: ImportError when the extra is not installed."""
        from tree_sitter import Language, Parser
        from tree_sitter_typescript import language_tsx, language_typescript
        return Parser(Language(language_typescript())), Parser(Language(language_tsx()))

    def _loaded(self) -> tuple[Any, Any]:
        """The parsers of TypeScript and of TSX, built at the first read or parse; refused when the extra that brings
        tree-sitter is not installed."""
        if self._parsers is None:
            try:
                self._parsers = self._grammars()
            except ImportError as e:
                raise ReaderUnavailable(self.LANGUAGE, MISSING) from e
        return self._parsers


class _Text:
    """The text as parsed, and where a byte of it lies as an editor counts: its line from 1 and its column in
    characters from 0."""

    def __init__(self, text: str):
        self.text = text
        self.data = text.encode("utf-8")
        self._starts = None if len(self.data) == len(text) else list(_char_starts(text))
        self._lines = [0, *(match.end() for match in _BREAK.finditer(text))]

    def char(self, byte: int) -> int:
        """The character the byte at that offset belongs to, or ends before."""
        return byte if self._starts is None else bisect.bisect_left(self._starts, byte)

    def place(self, byte: int) -> tuple[int, int]:
        """The line, from 1, and the column, in characters from 0, of the byte at that offset."""
        char = self.char(byte)
        line = bisect.bisect_right(self._lines, char)
        return line, char - self._lines[line - 1]

    def lines(self) -> int:
        """How many lines it holds, the last one counted though no break ends it."""
        return len(self._lines) - (1 if self._lines[-1] == len(self.text) else 0)


def _char_starts(text: str) -> Iterable[int]:
    """The offset in bytes at which each character of the text starts in UTF-8."""
    offset = 0
    for character in text:
        yield offset
        offset += len(character.encode("utf-8"))


@dataclass(frozen=True)
class _Places:
    """Where a file read below a root lies, so that its relative imports can be followed: the steps of its folder from
    the project folder (the root's folder), the root's name first, the project folder, and the file system the places
    below it are looked up on; what each look-up answers is noted in seen, when there is one."""
    folder: tuple[str, ...]
    project: Path
    fs: FileSystem
    seen: dict[tuple[str, ...], bool] | None = field(default=None, compare=False)

    def exists(self, steps: tuple[str, ...]) -> bool:
        """Whether steps below the project folder name a file; a place the file system cannot look up is not there."""
        try:
            there = bool(steps) and self.fs.is_file(self.project.joinpath(*steps))
        except OSError:
            there = False
        if self.seen is not None:
            self.seen[steps] = there
        return there


def _parsed(name: str, path: tuple[str, ...], text: str, parser: Any, standard: frozenset[str],
            places: _Places | None = None) -> SourceFile:
    source = _Text(text.removeprefix("\ufeff"))
    tree = parser.parse(source.data)
    error = _error(tree.root_node, source) if tree.root_node.has_error else None
    if error is not None:
        return SourceFile(name, path, (), error=error)
    nodes = list(_nodes(tree.root_node))
    imports, taken = _imports(nodes, source, standard, places)
    mentioned = _mentioned(nodes, source)
    return SourceFile(name, path, tuple(imports), _comments(tree.root_node, source),
                      unmentioned=frozenset(key for key, bound in taken if bound not in mentioned),
                      lines=source.lines())


def _nodes(root: Any) -> Iterable[Any]:
    """Every node below root, root first, in the order of the text, by a cursor and never by recursion."""
    cursor = root.walk()
    while True:
        yield cursor.node
        if cursor.goto_first_child():
            continue
        while not cursor.goto_next_sibling():
            if not cursor.goto_parent():
                return


def _error(root: Any, source: _Text) -> Unparsable | None:
    """The first node marked as an error or as missing, in the order of the text, as the file's error; what it found
    is the error's first token (a whole string or template when the token opens one), its first line, quoted as a
    JSON string so that a quote in it is escaped."""
    for node in _nodes(root):
        if node.is_missing:
            return Unparsable(source.place(node.start_byte)[0], f"missing {json.dumps(node.type, ensure_ascii=False)}")
        if node.is_error:
            leaf = node
            while leaf.child_count:
                leaf = leaf.children[0]
            if leaf.parent is not None and leaf.parent.type in _QUOTED:
                leaf = leaf.parent
            written = source.data[leaf.start_byte:leaf.end_byte].decode("utf-8", errors="replace")
            found = next((line.strip() for line in written.splitlines() if line.strip()), leaf.type)
            return Unparsable(source.place(node.start_byte)[0], f"unexpected {json.dumps(found, ensure_ascii=False)}")
    return None


def _comments(root: Any, source: _Text) -> tuple[Comment, ...]:
    """Each comment node, its text as written, where it lies, its marker and whether it is a doc comment."""
    found: list[Comment] = []
    for node in _nodes(root):
        if node.type != "comment":
            continue
        text = source.text[source.char(node.start_byte):source.char(node.end_byte)]
        (line, column), (last, end) = source.place(node.start_byte), source.place(node.end_byte)
        doc = text.startswith("/**") and text[3:] not in ("/", "*/")
        marker = "/**" if doc else "/*" if text.startswith("/*") else "//"
        found.append(Comment(line, text, column, end, last if last != line else 0, marker, doc))
    return tuple(found)


def _written(node: Any, source: _Text) -> str:
    """The text of a node as written."""
    return source.text[source.char(node.start_byte):source.char(node.end_byte)]


def _span(node: Any, source: _Text) -> tuple[int, int]:
    """The line a node starts on, and the line it ends on when that is another (else 0)."""
    line, last = source.place(node.start_byte)[0], source.place(node.end_byte)[0]
    return line, last if last != line else 0


def _marked(node: Any) -> bool:
    """Whether a statement or a specifier is marked `type`, by the keyword and not by a name that is spelled so."""
    return any(not child.is_named and child.type == "type" for child in node.children)


def _imports(nodes: list[Any], source: _Text, standard: frozenset[str],
             places: _Places | None) -> tuple[list[Import], list[tuple[tuple[int, str], str]]]:
    """Each import of the text, in order, and each name an import takes, by the import's line and the name, with the
    name it binds ("" when it binds none, as a re-export's)."""
    found: list[Import] = []
    taken: list[tuple[tuple[int, str], str]] = []
    bound: frozenset[int] | None = None
    for node in nodes:
        if node.type == "import_statement" or (node.type == "export_statement"
                                               and node.child_by_field_name("source") is not None):
            found += _statement(node, source, standard, places, taken)
        elif node.type == "call_expression" and _calls_import(node, source):
            callee = node.child_by_field_name("function")
            if callee.type == "identifier":
                bound = _binders(nodes, source, "require") if bound is None else bound
                if _in_any(node, bound):
                    continue
            found.append(_call(node, source, standard, places))
    return found, taken


def _calls_import(node: Any, source: _Text) -> bool:
    """Whether a call is of `import(...)` or of a bare `require(...)`."""
    callee = node.child_by_field_name("function")
    return callee is not None and (callee.type == "import" or (callee.type == "identifier"
                                                                and _written(callee, source) == "require"))


def _statement(node: Any, source: _Text, standard: frozenset[str], places: _Places | None,
               taken: list[tuple[tuple[int, str], str]]) -> list[Import]:
    """The imports one import or `export ... from` statement makes, noting each name it takes in taken."""
    clause = next((child for child in node.named_children if child.type == "import_require_clause"), None)
    specifier = (clause or node).child_by_field_name("source")
    if specifier is None:
        return []
    line, last = _span(node, source)
    written = _written(specifier, source)[1:-1]
    module, relative, up, of_standard, unresolved = _target(written, standard, places)
    typed = _marked(node)

    def made(names: tuple[str, ...] | None, aliases: tuple[tuple[str, str], ...] = (), type_only: bool = typed,
             every: bool = False) -> Import:
        return Import(line, module, names, relative, up, of_standard, written, every, last, unresolved,
                      type_only=type_only, aliases=aliases)

    whole: list[Import] = []
    named: list[tuple[str, str, bool]] = []
    exporting = node.type == "export_statement"
    for child in node.named_children:
        if child.type == "import_clause":
            for part in child.named_children:
                if part.type == "identifier":
                    named.append(("default", _written(part, source), False))
                elif part.type == "namespace_import":
                    whole.append(made(None))
                elif part.type == "named_imports":
                    named += _specifiers(part, "import_specifier", source)
        elif child.type == "export_clause":
            named += _specifiers(child, "export_specifier", source)
        elif child.type == "namespace_export":
            whole.append(made(None))
    if exporting and not any(child.type in ("export_clause", "namespace_export") for child in node.named_children):
        return [made(("*",), every=True)]
    if not named and not whole:
        return [made(None)]
    found: list[Import] = []
    for type_only in (False, True):
        names = [(name, alias) for name, alias, marked in named if (marked or typed) == type_only]
        if names:
            found.append(made(tuple(name for name, _ in names),
                              tuple((name, alias) for name, alias in names if alias != name), type_only))
            taken += [((line, name), "" if exporting else alias) for name, alias in names]
    return found + whole


def _specifiers(node: Any, kind: str, source: _Text) -> list[tuple[str, str, bool]]:
    """Each name a list of specifiers takes, with the name it binds or passes it on as, and whether it is marked
    `type`; a name written as a string is its text."""
    found: list[tuple[str, str, bool]] = []
    for specifier in node.named_children:
        if specifier.type != kind:
            continue
        name, alias = specifier.child_by_field_name("name"), specifier.child_by_field_name("alias")
        taken = _written(name, source)
        taken = taken[1:-1] if name.type == "string" else taken
        found.append((taken, _written(alias, source) if alias is not None else taken, _marked(specifier)))
    return found


def _call(node: Any, source: _Text, standard: frozenset[str], places: _Places | None) -> Import:
    """The import a call of `import(...)` or `require(...)` makes: of the module its string names, or, when it
    computes the name, of nothing known, unresolved, written as the call is."""
    line, last = _span(node, source)
    arguments = node.child_by_field_name("arguments")
    first = next((child for child in arguments.named_children if child.type != "comment"), None) if arguments else None
    literal = first is not None and (first.type == "string" or (
        first.type == "template_string" and not any(c.type == "template_substitution" for c in first.named_children)))
    if not literal:
        return Import(line, (), None, written=_written(node, source), last=last, unresolved=True)
    written = _written(first, source)[1:-1]
    module, relative, up, of_standard, unresolved = _target(written, standard, places)
    return Import(line, module, None, relative, up, of_standard, written, last=last, unresolved=unresolved)


def _target(written: str, standard: frozenset[str],
            places: _Places | None) -> tuple[tuple[str, ...], bool, int, bool, bool]:
    """What a specifier names: its module, whether it is relative, how many folders it climbs, whether it is of the
    standard library, and whether it is unresolved."""
    if written in (".", "..") or written.startswith(("./", "../")):
        module, relative, up, unresolved = _followed(written, places)
        return module, relative, up, False, unresolved
    if not written or written.startswith(("#", "/")):
        return (written,) if written else (), False, 0, False, True
    segments = [segment for segment in written.split("/") if segment]
    if written.startswith("@") and len(segments) > 1:
        segments[:2] = [f"{segments[0]}/{segments[1]}"]
    if f"node:{segments[0]}" in standard - _PREFIXED:
        segments[0] = f"node:{segments[0]}"
    return tuple(segments), False, 0, segments[0] in standard, False


def _followed(written: str, places: _Places | None) -> tuple[tuple[str, ...], bool, int, bool]:
    """What a relative specifier names (see the module's docstring): its module, whether it is still relative, how
    many folders it climbs and whether it is unresolved."""
    segments = written.split("/")
    folder = places.folder if places is not None else ()
    at, depth, up = list(folder), 0, 0
    for segment in segments:
        if segment == "..":
            depth -= 1
            up = max(up, -depth)
            at = at[:-1]
        elif segment not in ("", "."):
            depth += 1
            at.append(segment)
    above = up > len(folder)
    named = module_steps(tuple(segment for segment in segments if segment not in ("", ".", "..")), _MARKS)
    found = None if places is None or above else next(
        (steps for steps in _candidates(tuple(at), segments[-1] in ("", ".", "..")) if places.exists(steps)), None)
    if found is None:
        return named, True, up, True
    target, common = module_steps(found, _MARKS), len(folder) - up
    return (target[common:], True, up, False) if common >= 1 else (target, False, 0, False)


def _candidates(at: tuple[str, ...], folder: bool) -> list[tuple[str, ...]]:
    """The files a relative specifier may name, in the order they are looked for (see the module's docstring)."""
    index = [(*at, name) for name in INDEX]
    if folder or not at:
        return index
    last = at[-1]
    if last.endswith(ENDINGS):
        return [at]
    compiled = next((ending for ending in _COMPILED if last.endswith(ending)), None)
    if compiled is not None:
        return [(*at[:-1], last.removesuffix(compiled) + ending) for ending in _COMPILED[compiled]]
    return [(*at[:-1], last + ending) for ending in _ADDED] + index


def _child_is(parent: Any, name: str, node: Any) -> bool:
    """Whether node is the child of parent in the field of that name."""
    child = parent.child_by_field_name(name)
    return child is not None and child.id == node.id


def _ancestor(node: Any, kinds: frozenset[str]) -> Any | None:
    """The nearest node above node of one of the kinds."""
    node = node.parent
    while node is not None and node.type not in kinds:
        node = node.parent
    return node


def _binders(nodes: list[Any], source: _Text, name: str) -> frozenset[int]:
    """The scopes that bind the name, by their nodes' ids: a function by a parameter, an arrow by its parameter, a
    catch clause by what it catches, a block (or a function, for `var`) by a declaration, a `for` by what it declares,
    a function or class expression by its own name, and the file by an import that binds it; a `declare` binds
    nothing."""
    found: set[int] = set()
    for node in nodes:
        if node.type in ("identifier", "shorthand_property_identifier_pattern") and _written(node, source) == name:
            scope = _binding_scope(node)
            if scope is not None:
                found.add(scope.id)
    return frozenset(found)


def _binding_scope(node: Any) -> Any | None:
    """The scope a name binds in when it is written where a name is bound, else None."""
    while node.parent is not None and node.parent.type in _PATTERNS and (
            not _PATTERNS[node.parent.type] or _child_is(node.parent, _PATTERNS[node.parent.type], node)):
        node = node.parent
    parent = node.parent
    kind = parent.type if parent is not None else ""
    if kind in ("required_parameter", "optional_parameter") and _child_is(parent, "pattern", node):
        return parent.parent.parent if parent.parent is not None else None
    if kind in _OWN and _child_is(parent, _OWN[kind], node):
        return parent
    if _ancestor(node, frozenset({"ambient_declaration"})) is not None:
        return None
    if kind == "variable_declarator" and _child_is(parent, "name", node):
        return _ancestor(parent, _FUNCTIONS if parent.parent.type == "variable_declaration" else _BLOCKS)
    if kind in _DECLARATIONS and _child_is(parent, "name", node):
        return _ancestor(parent, _BLOCKS)
    if kind == "import_specifier" and parent.child_by_field_name("alias") is not None:
        return None if _child_is(parent, "name", node) else _ancestor(parent, frozenset({"program"}))
    statement = _ancestor(node, frozenset({"import_statement"}))
    return _ancestor(statement, frozenset({"program"})) if statement is not None else None


def _in_any(node: Any, scopes: frozenset[int]) -> bool:
    """Whether a node lies in one of the scopes, by their nodes' ids."""
    node = node.parent
    while node is not None:
        if node.id in scopes:
            return True
        node = node.parent
    return False


def _mentioned(nodes: list[Any], source: _Text) -> frozenset[str]:
    """Every name an identifier or a type mentions outside an import statement and an export list."""
    found: set[str] = set()
    skip = -1
    for node in nodes:
        if node.type in ("import_statement", "export_clause"):
            skip = max(skip, node.end_byte)
        elif node.type in _MENTIONS and node.start_byte >= skip:
            found.add(_written(node, source))
    return frozenset(found)
