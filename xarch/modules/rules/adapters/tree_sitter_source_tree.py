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
scope binds require as a value (as scopes are read below), take the module whole. A call of either whose argument is
not a string (or a template with no substitution) imports what it computes: its module is empty, its text the call as
written, and it is unresolved. Statements written `import type` or `export type` are type-only; in
`import { type A, B } from "m"` the names marked `type` are a second, type-only import at the same line, after the one
of the rest, and when every name is marked there is only that one.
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

A name is read as TypeScript scopes it, through the innermost scope that binds it: a block (a statement block, a
`for` head, a catch clause, a switch body, an enum body), which binds its `let` and `const` declarations and the
functions and classes it declares; a function, arrow, method, or a signature or function type, which binds its
parameters and every `var` of its body; a class, interface or type alias, which binds its type parameters (and a
class or function expression its own name); a namespace (written `namespace`, or with the older keyword), by its
block; then the file. A class body binds no name its methods read, since a member is read only on its object. The
type parameters `infer U` and a mapped type's `[K in ...]` bind no name. `const x = require("m")` binds x to nothing,
since the import it makes binds no name, so a member called on x is no call and reaches no import. A declaration
binds through its whole scope, before it as after it, and a `declare` binds nothing. Each scope binds a name once in
each of two spaces: an interface, a type alias and a type parameter bind a type, a variable, parameter or function a
value, and an import, a class, an enum and a namespace both; a name written where a type is read (`let v: X`) is
looked up among types, any other among values. A name reaches what an import binds it to only when that scope binds
it by the import and nothing else (a second, different binding, or an assignment to it, makes it reach nothing): a
name of the app by the root's name, the steps of the file below the root and the name (from the project folder for an
import written relative that climbs out of the root), bound none of its steps, since a relative import names none of
them from the top; an outside name by its package, the steps below it and the name, each of them bound; a whole
module by its steps alone; an import that is unresolved, nothing. The one declaration followed is a plain rebinding,
`const x = y` or `let x = y` with a bare name on each side: x reaches what y reaches, read from the scope of x
outwards (a ring of them reaching nothing); destructuring is never followed. A name no scope binds that the reader is
handed as one the language binds without an import (the data file's builtins) reaches the global namespace,
("globalThis", name), bound none of its steps, and `globalThis.x` is ("globalThis", "x").

A use is every name read, in code or in a type, called or not, with the chain of members read on it, `a.b.c` once as
the whole chain (`a["b"]`, with a string written whole, reads as `a.b`, and `a!.b` as `a.b`), and the name of a JSX
element (`<Foo />`, `<ui.Button />`; a lowercase one is the platform's own element and no name); a name a declaration
binds, a property's key and a name an assignment rebinds are not read, nor is a name of an export list. A member read
by a computed name on what an import binds (`ns[key]`) is also the use ("globalThis", "Reflect", "get"), bound none,
whose subject is what that object reaches, since that is what the read means. A call's callee records as its subject
what its first argument reaches through an import, when it reaches one.

A call is each call or `new` whose callee reaches what an import binds, a tagged template being no call: its
arguments in order, each what it reaches through an import or None (a literal, `undefined` included, or any other
expression), but those spread (`...xs`), which make it unpacked; its literal arguments as written, each by its place
from 0 up to the first one spread: a string with its quotes, a template with no substitution, a number, a signed
number, true, false, null and undefined; its type arguments (`f<T, U>()`) in order, each what a type name reaches
through an import or None; no keyword argument, since TypeScript passes none by name; and the function of the top
level it sits in, however deep: the outermost function declaration, method of a class, or top-level `const f` whose
value is an arrow or a function expression ("" at the top level). A call whose callee is a member and reaches no
import is a method call by the member's name, with its literals and function as a call holds them, held when the
chain of members it is read on starts from `this` inside a method of a class, or an arrow in one (a function nested
in it, or a method of an object literal, binds `this` anew). A method call on a parameter itself, `p.read()`, is also
a parameter call, and a call of a parameter by its bare name a callback, each only when the nearest scope that binds
the name binds it as a parameter and nothing else, and nothing assigns to it: a callback names the function whose
parameter it is (its own name, else the name of the variable it is the value of, else <anonymous>), is never a
receiver, since TypeScript has none, and is annotated as a callable when its annotation is a function type written in
place or Function, alone, in parentheses or in a union; an alias or an interface that is callable is not read so
(callback is partial).

A file names (named) every name its text mentions: each identifier, type name and property name, an import's and an
export list's included, but the name a declaration declares (a function, class, method, interface, type alias, enum,
namespace or method signature) and the names its parameters bind; a variable's and a property's name are mentioned.

Every walk of the tree is iterative, by tree-sitter's cursor or by a stack that hands each node its parent (tree-sitter
finds a node's parent only by walking down from the root), so that a deeply nested expression never exhausts Python's
stack, nor takes time that grows with the square of its depth.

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
from dataclasses import dataclass, field, replace
from importlib import metadata
from pathlib import Path
from typing import Any

from xarch.kernel.logic.placement import module_steps
from xarch.kernel.placement import Marks
from xarch.kernel.source import Import, Unparsable
from xarch.modules.rules.adapters.read_cache import Looked, ReadCache
from xarch.modules.rules.domain.errors import ReaderUnavailable
from xarch.modules.rules.domain.parsed import Call, Callback, Comment, MethodCall, ParameterCall, SourceFile, Use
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
_MENTIONS = frozenset({"identifier", "type_identifier", "shorthand_property_identifier"})
"""The nodes that mention a name."""
_NAMED = _MENTIONS | {"property_identifier", "shorthand_property_identifier_pattern"}
"""The nodes whose text is a name the file mentions (named)."""
_NAMING = frozenset({"function_declaration", "generator_function_declaration", "function_signature",
                     "function_expression", "generator_function", "class_declaration", "abstract_class_declaration",
                     "class", "method_definition", "method_signature", "abstract_method_signature",
                     "interface_declaration", "type_alias_declaration", "enum_declaration"})
"""The declarations whose name field names what they declare, which the file does not count as mentioned."""
_GLOBAL = "globalThis"
"""The namespace a name the language binds without an import is read in, and the name that reads it."""
_REFLECTED = (_GLOBAL, "Reflect", "get")
"""What a member read by a computed name of what an import binds is a use of, as the data file's dynamic_attributes
names it."""
_ANONYMOUS = "<anonymous>"
"""The name of a function written with none, as Node names it in a stack trace."""
_VALUE, _TYPE = 0, 1
"""The two spaces a scope binds a name in, values and types."""
_BOTH = (_VALUE, _TYPE)
"""Both spaces, for what binds a name as a value and as a type (an import, a class, an enum, a namespace)."""
_FUNCTIONS = frozenset({"function_declaration", "generator_function_declaration", "function_expression",
                        "generator_function", "arrow_function", "method_definition", "function_signature",
                        "method_signature", "abstract_method_signature", "call_signature", "construct_signature",
                        "function_type", "constructor_type"})
"""The nodes that bind their parameters, and the `var` declarations of their body, in a scope of their own."""
_DECLARED = frozenset({"function_declaration", "generator_function_declaration"})
"""The functions declared as statements, which bind their name in the block they are in."""
_EXPRESSIONS = frozenset({"arrow_function", "function_expression", "generator_function"})
"""The functions written as expressions, named after the variable they are the value of."""
_THIS = frozenset({"function_declaration", "generator_function_declaration", "function_expression",
                   "generator_function"})
"""The functions that bind `this` anew, so that a method's `this` does not reach into them."""
_BLOCKS = frozenset({"statement_block", "for_statement", "for_in_statement", "catch_clause", "switch_body",
                     "enum_body"})
"""The nodes that bind their `let` and `const` declarations, and the functions and classes they declare, in a scope
of their own."""
_GENERIC = frozenset({"class_declaration", "abstract_class_declaration", "class", "interface_declaration",
                      "type_alias_declaration"})
"""The declarations that bind their type parameters, and a class expression its own name, in a scope of their own."""
_CLASSES = frozenset({"class_declaration", "abstract_class_declaration", "enum_declaration"})
"""The declarations that bind their name as a value and as a type in the block they are in, beside a namespace (see
_namespace)."""
_TYPES = frozenset({"interface_declaration", "type_alias_declaration"})
"""The declarations that bind their name as a type alone in the block they are in."""
_LITERALS = frozenset({"string", "number", "true", "false", "null", "undefined"})
"""The nodes of a literal written whole."""
_CHAINS = frozenset({"member_expression", "subscript_expression", "non_null_expression"})
"""The nodes a chain of members on a name is made of."""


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
            read = _parsed(name, path, text, parsers[1] if path[-1].endswith(TSX) else parsers[0], standard, places,
                           predefined)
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
        return _parsed("", (), text, self._loaded()[0], standard, predefined=predefined)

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
            places: _Places | None = None, predefined: frozenset[str] = frozenset()) -> SourceFile:
    source = _Text(text.removeprefix("\ufeff"))
    tree = parser.parse(source.data)
    error = _error(tree.root_node, source) if tree.root_node.has_error else None
    if error is not None:
        return SourceFile(name, path, (), error=error)
    nodes = list(_nodes(tree.root_node))
    reading = _Reading(source, standard, places)
    reading.walk(tree.root_node)
    read = reading.read(predefined)
    mentioned = _mentioned(nodes, source)
    return SourceFile(name, path, read.imports, _comments(tree.root_node, source), calls=read.calls, uses=read.uses,
                      parameter_calls=read.parameter_calls,
                      named=_named(nodes, source),
                      callbacks=read.callbacks, method_calls=read.method_calls,
                      unmentioned=frozenset(key for key, bound in reading.taken if bound not in mentioned),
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


def _calls_import(node: Any, source: _Text) -> bool:
    """Whether a call is of `import(...)` or of a bare `require(...)`."""
    callee = node.child_by_field_name("function")
    return callee is not None and (callee.type == "import" or (callee.type == "identifier"
                                                                and _written(callee, source) == "require"))


def _statement(node: Any, source: _Text, standard: frozenset[str], places: _Places | None,
               taken: list[tuple[tuple[int, str], str]], binds: list[tuple[str, _Path | None]]) -> list[Import]:
    """The imports one import or `export ... from` statement makes, noting each name it takes in taken, and in binds
    each name it binds with what it reaches (None for an import that cannot be followed)."""
    clause = next((child for child in node.named_children if child.type == "import_require_clause"), None)
    specifier = (clause or node).child_by_field_name("source")
    if specifier is None:
        return []
    line, last = _span(node, source)
    written = _written(specifier, source)[1:-1]
    module, relative, up, of_standard, unresolved = _target(written, standard, places)
    typed = _marked(node)
    base = _reached_by(written, module, relative, up, unresolved, places)
    if clause is not None:
        binds += [(_written(child, source), base) for child in clause.named_children if child.type == "identifier"]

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
                    binds += [(_written(child, source), base) for child in part.named_children
                              if child.type == "identifier"]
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
    if not exporting:
        binds += [(alias, None if base is None else _Path((*base.steps, name), base.bound + 1 if base.bound else 0))
                  for name, alias, _ in named]
    return found + whole


def _reached_by(written: str, module: tuple[str, ...], relative: bool, up: int, unresolved: bool,
                places: _Places | None) -> _Path | None:
    """What a module an import names reaches: a file of the app by its root's name and its steps below the root (or,
    for one written relative that climbs out of the root, its steps from the project folder), bound none of them since
    the import names none from the top; an outside module by its steps, each of them bound; None when it is
    unresolved."""
    if unresolved:
        return None
    if not written.startswith("."):
        return _Path(module, len(module))
    folder = places.folder if places is not None else ()
    return _Path((*folder[:len(folder) - up], *module) if relative else module, 0)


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


@dataclass(frozen=True)
class _Path:
    """What an import binds a name to: the steps it reaches, and how many of them the import names from the top."""
    steps: tuple[str, ...]
    bound: int


@dataclass(frozen=True)
class _Alias:
    """What a plain rebinding `const x = y` binds x to: whatever the bare name y reaches, read from the scope of x on."""
    name: str


class _Scope:
    """The names one scope binds, in each of its spaces, to what they reach (None: what no import binds, or a name
    bound twice to different things); how many times each is bound, which are its function's parameters and which of
    those are annotated as callables, and the name of the function whose scope it is."""

    def __init__(self, owner: str = ""):
        self.spaces: tuple[dict[str, _Path | _Alias | None], dict[str, _Path | _Alias | None]] = ({}, {})
        self.counts: dict[str, int] = {}
        self.parameters: set[str] = set()
        self.callables: set[str] = set()
        self.owner = owner

    def bind(self, name: str, value: _Path | _Alias | None, spaces: tuple[int, ...], parameter: bool = False) -> None:
        """Binds the name in each of the spaces; a second binding to something else makes it reach nothing."""
        for space in spaces:
            names = self.spaces[space]
            names[name] = value if names.get(name, value) == value else None
        self.counts[name] = self.counts.get(name, 0) + 1
        if parameter:
            self.parameters.add(name)

    def rebind(self, name: str) -> None:
        """Notes that an assignment rebinds the value the name holds, which then reaches nothing."""
        self.spaces[_VALUE][name] = None
        self.counts[name] = self.counts.get(name, 0) + 1

    def parameter(self, name: str) -> bool:
        """Whether the name is a parameter its function's signature alone binds."""
        return name in self.parameters and self.counts[name] == 1


@dataclass(frozen=True)
class _At:
    """Where the walk is: the scopes around it, innermost first; the scope a `let` or `const` binds in and the one a
    `var` or a parameter binds in; the function or method of the top level it is in ("" at the top level); whether
    `this` there is the object a method of a class is called on; and whether it is in a `declare`, which binds
    nothing."""
    chain: tuple[_Scope, ...]
    block: _Scope
    function: _Scope
    top: str = ""
    held: bool = False
    ambient: bool = False


@dataclass(frozen=True)
class _Read:
    """What the walk of a file read: its imports, and its uses, calls, method calls, parameter calls and callbacks."""
    imports: tuple[Import, ...]
    uses: tuple[Use, ...]
    calls: tuple[Call, ...]
    method_calls: tuple[MethodCall, ...]
    parameter_calls: tuple[ParameterCall, ...]
    callbacks: tuple[Callback, ...]


class _Reading:
    """One walk of a parsed file's tree, by a stack and never by recursion: the scopes it opens and the names each
    binds, every import, and every name read, call and assignment, each with the scopes around it, read once the
    whole file has bound its names (a declaration binds through its whole scope, before it as after it)."""

    def __init__(self, source: _Text, standard: frozenset[str], places: _Places | None):
        self.source, self.standard, self.places = source, standard, places
        self.module = _Scope()
        self.binders: set[int] = set()
        self.taken: list[tuple[tuple[int, str], str]] = []
        self.imports: list[Import | tuple[Any, tuple[_Scope, ...] | None]] = []
        self.events: list[tuple[Any, ...]] = []
        self.rebound: list[tuple[str, tuple[_Scope, ...]]] = []
        self.subjects: dict[int, tuple[Any, tuple[_Scope, ...]]] = {}

    def walk(self, root: Any) -> None:
        """Walks the tree from root, every node in the order of the text."""
        stack: list[tuple[Any, Any | None, _At]] = [(root, None, _At((self.module,), self.module, self.module))]
        while stack:
            node, parent, at = stack.pop()
            inner = self._visit(node, parent, at)
            if inner is not None:
                stack.extend((child, node, inner) for child in reversed(node.named_children))

    def _text(self, node: Any) -> str:
        return _written(node, self.source)

    def _visit(self, node: Any, parent: Any | None, at: _At) -> _At | None:
        """Reads one node, whose parent the walk hands it (tree-sitter finds a node's parent only by walking down from
        the root), and gives where the walk is in its children (None: they are not walked)."""
        kind = node.type
        if node.id in self.binders or kind in ("export_clause", "jsx_closing_element"):
            return None
        if kind == "import_statement" or (kind == "export_statement" and node.child_by_field_name("source") is not None):
            binds: list[tuple[str, _Path | None]] = []
            self.imports += _statement(node, self.source, self.standard, self.places, self.taken, binds)
            for name, path in binds:
                at.block.bind(name, path, _BOTH)
            return None
        if kind == "ambient_declaration":
            return replace(at, ambient=True)
        inner = self._opened(node, parent, at)
        self._declared(node, parent, at, inner)
        return self._read(node, parent, at, inner)

    def _opened(self, node: Any, parent: Any | None, at: _At) -> _At:
        """Where the walk is in a node's children: in a scope of its own when the node opens one."""
        kind = node.type
        if kind in _FUNCTIONS:
            scope = _Scope(self._owner(node, parent))
            method = kind == "method_definition" and parent is not None and parent.type == "class_body"
            name = node.child_by_field_name("name")
            top = at.top or (self._text(name) if name is not None and (kind in _DECLARED or method) else "")
            held = method or (at.held and kind not in _THIS and kind != "method_definition")
            return _At((scope, *at.chain), scope, scope, top, held, at.ambient)
        if kind in _BLOCKS or kind in _GENERIC:
            scope = _Scope()
            return replace(at, chain=(scope, *at.chain), block=scope if kind in _BLOCKS else at.block)
        if kind == "variable_declarator" and not at.top and len(at.chain) == 1:
            name, value = node.child_by_field_name("name"), node.child_by_field_name("value")
            if (name.type == "identifier" and value is not None and value.type in _EXPRESSIONS
                    and parent.children[0].type == "const"):
                return replace(at, top=self._text(name))
        return at

    def _owner(self, node: Any, parent: Any | None) -> str:
        """The name of a function: its own, else that of the variable it is the value of, else none."""
        name = node.child_by_field_name("name")
        if name is not None:
            return self._text(name)
        if node.type in _EXPRESSIONS and parent is not None and parent.type == "variable_declarator":
            declared = parent.child_by_field_name("name")
            if _child_is(parent, "value", node) and declared.type == "identifier":
                return self._text(declared)
        return _ANONYMOUS

    def _declared(self, node: Any, parent: Any | None, at: _At, inner: _At) -> None:
        """Binds the names a node declares in the scope it declares them in, and notes the names it assigns."""
        kind, field = node.type, node.child_by_field_name
        if kind == "variable_declarator":
            name, value = field("name"), field("value")
            lexical = parent is not None and parent.type == "lexical_declaration"
            alias = (_Alias(self._text(value)) if lexical and name.type == "identifier" and value is not None
                     and value.type == "identifier" else None)
            self._bind(name, at.block if lexical else at.function, at, alias)
        elif kind in ("required_parameter", "optional_parameter"):
            pattern = field("pattern")
            if pattern is not None:
                self._bind(pattern, at.function, at, parameter=True)
                if pattern.type == "identifier" and _callable(field("type"), self.source):
                    at.function.callables.add(self._text(pattern))
        elif kind == "arrow_function" and field("parameter") is not None:
            self._bind(field("parameter"), inner.function, at, parameter=True)
        elif kind == "catch_clause" and field("parameter") is not None:
            self._bind(field("parameter"), inner.block, at, parameter=False)
        elif kind == "for_in_statement":
            declaring = next((child.type for child in node.children if child.type in ("var", "let", "const")), None)
            if declaring is None:
                self._assigned(field("left"), at)
            else:
                self._bind(field("left"), at.function if declaring == "var" else inner.block, at)
        elif kind in _DECLARED or kind == "function_signature":
            self._bind(field("name"), at.block, at)
        elif kind in ("function_expression", "generator_function", "class") and field("name") is not None:
            self._bind(field("name"), inner.chain[0], at, spaces=_BOTH if kind == "class" else (_VALUE,), own=True)
        elif kind in _CLASSES or _namespace(node):
            self._bind(_leftmost(field("name")), at.block, at, spaces=_BOTH)
        elif kind in _TYPES:
            self._bind(field("name"), at.block, at, spaces=(_TYPE,))
        elif kind == "type_parameter":
            self._bind(field("name"), at.chain[0], at, spaces=(_TYPE,), own=True)
        elif kind == "enum_body":
            for member in node.named_children:
                self._bind(member if member.type == "property_identifier" else member.child_by_field_name("name"),
                           inner.block, at)
        elif kind == "import_alias":
            self._bind(node.named_children[0], at.block, at, spaces=_BOTH)
        elif kind in ("index_signature", "mapped_type_clause") and field("name") is not None:
            self.binders.add(field("name").id)
        elif kind in ("assignment_expression", "augmented_assignment_expression"):
            self._assigned(field("left"), at)
        elif kind == "update_expression":
            self._assigned(field("argument"), at)

    def _bind(self, pattern: Any, scope: _Scope, at: _At, value: _Path | _Alias | None = None,
              spaces: tuple[int, ...] = (_VALUE,), parameter: bool = False, own: bool = False) -> None:
        """Binds each name a pattern declares in the scope; in a `declare`, only a parameter or a node's own name is
        bound."""
        for name in _names(pattern):
            self.binders.add(name.id)
            if not at.ambient or parameter or own:
                scope.bind(self._text(name), value, spaces, parameter)

    def _assigned(self, pattern: Any, at: _At) -> None:
        """Notes each bare name an assignment rebinds, with the scopes around it."""
        for name in _names(pattern):
            self.binders.add(name.id)
            self.rebound.append((self._text(name), at.chain))

    def _read(self, node: Any, parent: Any | None, at: _At, inner: _At) -> _At | None:
        """Notes a name read, a chain of members on one, or a call, and gives where the walk is in the node's
        children (None: they are read already)."""
        kind = node.type
        if kind in ("identifier", "shorthand_property_identifier", "type_identifier"):
            self.events.append(("use", node, self._text(node), (), _TYPE if kind == "type_identifier" else _VALUE,
                                at.chain))
            return None
        if kind == "nested_type_identifier":
            base, attrs = _chain(node, self.source)
            if base.type == "identifier":
                self.events.append(("use", node, self._text(base), attrs, _TYPE, at.chain))
            return None
        if kind == "nested_identifier" and parent is not None and parent.type == "import_alias":
            base, attrs = _chain(node, self.source)
            self.events.append(("use", node, self._text(base), attrs, _VALUE, at.chain))
            return None
        if kind in ("jsx_opening_element", "jsx_self_closing_element"):
            name = node.child_by_field_name("name")
            if name is not None and name.type == "identifier" and not self._text(name)[:1].isupper():
                self.binders.add(name.id)
            return inner
        if kind in _CHAINS:
            if kind == "subscript_expression" and not _literal_index(node):
                base, attrs = _chain(node.child_by_field_name("object"), self.source)
                if base.type == "identifier":
                    self.events.append(("dynamic", node, self._text(base), attrs, at.chain))
            if parent is not None and _continues(parent, node):
                return inner
            base, attrs = _chain(node, self.source)
            if base.type == "identifier" and attrs:
                self.events.append(("use", node, self._text(base), attrs, _VALUE, at.chain))
                return None
            return inner
        if kind in ("call_expression", "new_expression"):
            self._called(node, at)
        return inner

    def _called(self, node: Any, at: _At) -> None:
        """Notes a call or a `new`, and the import a call of `import(...)` or of a bare `require(...)` may make; a
        tagged template is no call."""
        callee = node.child_by_field_name("function" if node.type == "call_expression" else "constructor")
        arguments = node.child_by_field_name("arguments")
        if node.type == "call_expression" and _calls_import(node, self.source):
            self.imports.append((node, at.chain if callee.type == "identifier" else None))
        if callee is None or callee.type == "import" or (arguments is not None and arguments.type == "template_string"):
            return
        values = tuple(child for child in arguments.named_children if child.type != "comment") if arguments else ()
        typed = node.child_by_field_name("type_arguments")
        types = tuple(child for child in typed.named_children if child.type != "comment") if typed else ()
        if values and values[0].type != "spread_element":
            self.subjects[callee.id] = (values[0], at.chain)
        self.events.append(("call", node, callee, values, types, at))

    def read(self, predefined: frozenset[str]) -> _Read:
        """What the walk read, each name looked up in the scopes around it once every scope has bound its names; a
        name no scope binds that is in predefined is read in the global namespace."""
        for name, chain in self.rebound:
            scope = next((scope for scope in chain if name in scope.spaces[_VALUE]), None)
            if scope is not None:
                scope.rebind(name)
        imports = tuple(item if isinstance(item, Import) else _call(item[0], self.source, self.standard, self.places)
                        for item in self.imports
                        if isinstance(item, Import) or item[1] is None or _find(item[1], "require", _VALUE) is None)
        uses: list[Use] = []
        calls: list[Call] = []
        methods: list[MethodCall] = []
        parameters: list[ParameterCall] = []
        callbacks: list[Callback] = []
        for event in self.events:
            line = self.source.place(event[1].start_byte)[0]
            if event[0] == "use":
                _, node, name, attrs, space, chain = event
                reached, bound = _reach(chain, name, attrs, space, predefined)
                if reached is not None:
                    subject = self.subjects.get(node.id)
                    uses.append(Use(line, reached, bound, self._ref(*subject) if subject is not None else None))
            elif event[0] == "dynamic":
                subject = _reach(event[4], event[2], event[3], _VALUE, frozenset())[0]
                if subject is not None:
                    uses.append(Use(line, _REFLECTED, 0, subject))
            else:
                self._call_read(line, *event[2:], calls, methods, parameters, callbacks)
        return _Read(imports, tuple(uses), tuple(calls), tuple(methods), tuple(parameters), tuple(callbacks))

    def _call_read(self, line: int, callee: Any, values: tuple[Any, ...], types: tuple[Any, ...], at: _At,
                   calls: list[Call], methods: list[MethodCall], parameters: list[ParameterCall],
                   callbacks: list[Callback]) -> None:
        """Reads one call: a Call when an import binds its callee, else a method call of a member, a parameter call
        of a parameter's member, or a callback of a parameter called by its bare name."""
        chain = at.chain
        func = self._ref(callee, chain)
        unpacked = any(value.type == "spread_element" for value in values)
        refs = tuple(self._ref(value, chain) for value in values if value.type != "spread_element")
        literals = _literals(values, self.source)
        typed = tuple(self._ref(value, chain, _TYPE) for value in types)
        if func is not None:
            calls.append(Call(line, func, refs, (), unpacked, (), literals, at.top, typed))
        elif callee.type == "member_expression":
            base = _chain(callee, self.source)[0]
            member, of = self._text(callee.child_by_field_name("property")), callee.child_by_field_name("object")
            methods.append(MethodCall(line, member, base.type == "this" and at.held, (), literals, at.top))
            if of.type == "identifier" and _parameter(chain, self._text(of)) is not None:
                parameters.append(ParameterCall(line, self._text(of), member, refs, (), unpacked, typed))
        elif callee.type == "identifier":
            scope = _parameter(chain, self._text(callee))
            if scope is not None:
                name = self._text(callee)
                callbacks.append(Callback(line, scope.owner, name, False, name in scope.callables))

    def _ref(self, node: Any, chain: tuple[_Scope, ...], space: int = _VALUE) -> tuple[str, ...] | None:
        """The path a name, or a chain of members on one, reaches through an import, else None."""
        base, attrs = _chain(node, self.source)
        if base.type not in ("identifier", "type_identifier"):
            return None
        return _reach(chain, self._text(base), attrs, space, frozenset())[0]


def _names(pattern: Any | None) -> Iterable[Any]:
    """Each bare name a pattern binds: itself when it is a name, and the names in a destructuring (a default's value
    and a property's key aside)."""
    stack = [pattern] if pattern is not None else []
    while stack:
        node = stack.pop()
        if node.type in ("identifier", "type_identifier", "property_identifier", "shorthand_property_identifier_pattern"):
            yield node
        elif node.type in ("object_pattern", "array_pattern", "rest_pattern"):
            stack.extend(reversed(node.named_children))
        elif node.type == "pair_pattern" or node.type in ("assignment_pattern", "object_assignment_pattern"):
            child = node.child_by_field_name("value" if node.type == "pair_pattern" else "left")
            if child is not None:
                stack.append(child)


def _namespace(node: Any) -> bool:
    """Whether a node declares a namespace, written `namespace` or, as before it, with the older keyword: a
    declaration with a name and a block for its body, and no parameters."""
    body = node.child_by_field_name("body")
    return (body is not None and body.type == "statement_block" and node.child_by_field_name("name") is not None
            and node.child_by_field_name("parameters") is None)


def _named(nodes: list[Any], source: _Text) -> frozenset[str]:
    """Every name the text mentions (see _NAMED), but the name a declaration declares (a function, class, method,
    interface, type alias, enum, namespace or member signature) and the names its parameters bind."""
    declared: set[int] = set()
    for node in nodes:
        name = node.child_by_field_name("name") if node.type in _NAMING or _namespace(node) else None
        if name is not None:
            declared.update(child.id for child in _nodes(name))
        elif node.type in ("required_parameter", "optional_parameter"):
            declared.update(name.id for name in _names(node.child_by_field_name("pattern")))
        elif node.type == "arrow_function" and node.child_by_field_name("parameter") is not None:
            declared.add(node.child_by_field_name("parameter").id)
    return frozenset(_written(node, source) for node in nodes if node.type in _NAMED and node.id not in declared)


def _leftmost(name: Any | None) -> Any | None:
    """The first name of a dotted name (`A` of `namespace A.B`), None for a module named by a string."""
    while name is not None and name.type == "nested_identifier":
        name = name.child_by_field_name("object")
    return name if name is not None and name.type == "identifier" else None


def _chain(node: Any, source: _Text) -> tuple[Any, tuple[str, ...]]:
    """The node a chain of members starts from, and the members read on it in order: `a.b`, `a["b"]`, `a!.b`, and the
    steps of a dotted type (`ns.T`)."""
    attrs: list[str] = []
    while True:
        if node.type in ("member_expression", "nested_identifier"):
            attrs.append(_written(node.child_by_field_name("property"), source))
            node = node.child_by_field_name("object")
        elif node.type == "nested_type_identifier":
            attrs.append(_written(node.child_by_field_name("name"), source))
            node = node.named_children[0]
        elif node.type == "subscript_expression" and _literal_index(node):
            attrs.append(_written(node.child_by_field_name("index"), source)[1:-1])
            node = node.child_by_field_name("object")
        elif node.type == "non_null_expression":
            node = node.named_children[0]
        else:
            return node, tuple(reversed(attrs))


def _literal_index(node: Any) -> bool:
    """Whether a subscript reads its member by a string written whole."""
    index = node.child_by_field_name("index")
    return index is not None and _whole_string(index)


def _whole_string(node: Any) -> bool:
    """Whether a node is a string, or a template with no substitution."""
    return node.type == "string" or (node.type == "template_string" and not any(
        child.type == "template_substitution" for child in node.named_children))


def _continues(parent: Any, node: Any) -> bool:
    """Whether the parent goes on with the chain of members node is."""
    return parent.type == "non_null_expression" or (
        (parent.type == "member_expression" or (parent.type == "subscript_expression" and _literal_index(parent)))
        and _child_is(parent, "object", node))


def _find(chain: tuple[_Scope, ...], name: str, space: int, start: int = 0) -> int | None:
    """The index of the innermost scope from start that binds the name in the space."""
    return next((index for index in range(start, len(chain)) if name in chain[index].spaces[space]), None)


def _reach(chain: tuple[_Scope, ...], name: str, attrs: tuple[str, ...], space: int,
           predefined: frozenset[str]) -> tuple[tuple[str, ...] | None, int]:
    """The path a name with the members read on it reaches, and how many of its steps the import binding it names from
    the top: through the innermost scope that binds it in the space, a plain rebinding followed from that scope on (a
    ring of them reaching nothing); a name no scope binds that is in predefined reaches the global namespace, bound
    none of its steps, globalThis itself being that namespace."""
    start, seen = 0, set()
    while True:
        index = _find(chain, name, space, start)
        if index is None:
            if name not in predefined:
                return None, 0
            return ((_GLOBAL, *attrs) if name == _GLOBAL else (_GLOBAL, name, *attrs)), 0
        value = chain[index].spaces[space][name]
        if not isinstance(value, _Alias):
            break
        if (index, name) in seen:
            return None, 0
        seen.add((index, name))
        name, start, space = value.name, index, _VALUE
    if value is None:
        return None, 0
    return (*value.steps, *attrs), value.bound


def _parameter(chain: tuple[_Scope, ...], name: str) -> _Scope | None:
    """The scope of the function whose parameter the name is, when the innermost scope binding it binds it so and
    nothing else does."""
    index = _find(chain, name, _VALUE)
    return chain[index] if index is not None and chain[index].parameter(name) else None


def _literals(values: tuple[Any, ...], source: _Text) -> tuple[tuple[int, str], ...]:
    """Each argument that is a literal, by its place from 0 and as written, up to the first one spread."""
    found: list[tuple[int, str]] = []
    for place, value in enumerate(values):
        if value.type == "spread_element":
            break
        signed = value.type == "unary_expression" and _written(value, source)[:1] in "-+" and (
            value.child_by_field_name("argument").type == "number")
        if value.type in _LITERALS or _whole_string(value) or signed:
            found.append((place, _written(value, source)))
    return tuple(found)


def _callable(annotation: Any | None, source: _Text) -> bool:
    """Whether a parameter's annotation says it is a callable: a function type written in place, or Function, alone,
    in parentheses or in a union."""
    stack = [annotation] if annotation is not None else []
    while stack:
        node = stack.pop()
        if node.type == "function_type" or (node.type == "type_identifier" and _written(node, source) == "Function"):
            return True
        if node.type in ("type_annotation", "union_type", "parenthesized_type"):
            stack.extend(node.named_children)
    return False
