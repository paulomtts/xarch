"""SourceTree on the local filesystem for TypeScript: lists the files whose name ends in one of the endings it is
given, and parses one with tree-sitter's TypeScript grammars, never running it. tree-sitter comes with the extra
xarch[typescript], and is imported only when a file is first read or a text first parsed: listing files needs no
parser, and a reader whose extra is not installed refuses the read, saying how to install it.

A file is read as UTF-8; one that is not UTF-8, or cannot be read, holds why as its unreadable error, worded as every
reader words it. A leading byte-order mark is dropped before the text is parsed, and counts for nothing. A file whose
name ends in .tsx is parsed with the grammar of TSX, which reads JSX elements (and refuses `<T>x`, a cast written so);
every other ending (.ts, .mts, .cts), and a text in no file, with the grammar of TypeScript.

The text's lines are the editor's: a line ends at a line feed, a carriage return and line feed, or a carriage return
alone, and the last line counts though no break ends it (file.lines). A column is counted in characters from 0, never
in tree-sitter's bytes.

A file that does not parse holds as its error the first node tree-sitter marks as an error or as missing, in the order
of the text, at its line from 1: `unexpected "<text>"`, the text of the error node's first token, or `missing
"<kind>"`, the kind of token the grammar expected there. tree-sitter's grammar accepts some text the compiler refuses,
since it is not the compiler's parser (syntax is partial). A file that does not parse holds nothing else.

A comment is each comment node of the tree: its text as written, where it lies (from its first character to past its
last, its last line given when it ends on another), and its marker: `/**` for a doc comment, one opening `/**` with
more than the closing after it (so that `/**/` and `/***/` are block comments), `/*` for any other block, and `//`
for a line comment. Text inside a string or a template literal is never a comment, nor is the shebang line (`#!`).

Every walk of the tree is iterative, by tree-sitter's cursor, so that a deeply nested expression never exhausts
Python's stack.

With a cache folder and the folder of the reader's own code, each file read is kept there, keyed as FsSourceTree keys
it, with the names the language binds without an import too, and with the versions of tree-sitter and its grammars in
the code's digest: a file read again whose text is the same, read the same way, by the same code, is not parsed again.
"""
from __future__ import annotations

import bisect
import re
from collections.abc import Callable, Iterable
from importlib import metadata
from pathlib import Path
from typing import Any

from xarch.kernel.source import Unparsable
from xarch.modules.rules.adapters.read_cache import ReadCache
from xarch.modules.rules.domain.errors import ReaderUnavailable
from xarch.modules.rules.domain.parsed import Comment, SourceFile
from xarch.platform.filesystem import FileSystem
from xarch.profile_values.language import InterfaceMark, RecordMark
from xarch.profile_values.testing import TableForm, TestForm

MISSING = ("needs its reader, which is not installed: install xarch with the extra, "
           "`uv tool install 'xarch[typescript]'` or `pip install 'xarch[typescript]'`")
"""Why a TypeScript profile is refused when the extra that brings tree-sitter is not installed."""
TSX = ".tsx"
"""The ending of a file parsed with the grammar of TSX."""
_BREAK = re.compile(r"\r\n|\r|\n")
"""What ends a line, as an editor reads it."""


def _grammars() -> tuple[Any, Any]:
    """A parser of TypeScript and one of TSX, imported only now: ImportError when the extra is not installed."""
    from tree_sitter import Language, Parser
    from tree_sitter_typescript import language_tsx, language_typescript
    return Parser(Language(language_typescript())), Parser(Language(language_tsx()))


class TreeSitterSourceTree:
    """The TypeScript files below a root, listed, then read parsed by tree-sitter; with a cache folder and the folder
    of the reader's own code, what is read is kept there as FsSourceTree keeps it."""

    LANGUAGE = "typescript"

    def __init__(self, fs: FileSystem, reads: ReadCache, grammars: Callable[[], tuple[Any, Any]] = _grammars):
        self._fs, self._reads, self._grammars = fs, reads, grammars
        self._parsers: tuple[Any, Any] | None = None
        self._version: str | None = None

    def absent(self, roots: Iterable[Path]) -> list[Path]:
        return [root for root in roots if not self._fs.is_dir(root)]

    def paths(self, root: Path, extensions: tuple[str, ...]) -> list[tuple[str, ...]]:
        return sorted({f.relative_to(root).parts for extension in extensions for f in self._fs.files(root, f"*{extension}")})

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
        store = self._reads.store_of(self.LANGUAGE, root, handed)
        stored = self._reads.kept(store, self.version())
        fresh: dict[tuple[str, ...], tuple[str, tuple[tuple[tuple[str, ...], bool], ...], SourceFile]] = {}
        found: list[SourceFile] = []
        for path in paths:
            text = self._reads.read_text(root, path)
            if isinstance(text, SourceFile):
                found.append(text)
                continue
            entry = stored.get(path)
            if self._reads.entry_is_fresh(entry, text, lambda steps: False):
                fresh[path] = entry
            else:
                parser = parsers[1] if path[-1].endswith(TSX) else parsers[0]
                fresh[path] = (self._reads.text_digest(text), (),
                               _parsed(self._reads.name_of(root, path), path, text, parser))
            found.append(fresh[path][2])
        if store is not None and fresh != stored:
            self._reads.keep(store, self.version(), fresh)
        return found

    def version(self) -> str:
        """A digest of the reader's own code, every source file below its folder by path and content, and of the
        versions of tree-sitter and its grammars."""
        if self._version is None:
            self._version = self._reads.code_digest("*.py", (
                f"tree-sitter {metadata.version('tree-sitter')}",
                f"tree-sitter-typescript {metadata.version('tree-sitter-typescript')}"))
        return self._version

    def existing(self, paths: Iterable[Path]) -> frozenset[Path]:
        return frozenset(path for path in paths if self._fs.exists(path))

    def text(self, path: Path) -> str | None:
        return self._fs.read_text(path) if self._fs.is_file(path) else None

    def parsed(self, text: str, standard: frozenset[str], *, private: str, special: str,
               immutable: tuple[RecordMark, ...] = (), interface: tuple[InterfaceMark, ...] = (), language: str = "",
               predefined: frozenset[str] = frozenset()) -> SourceFile:
        return _parsed("", (), text, self._loaded()[0])

    def resolved(self, folder: Path, path: Path) -> Path:
        return self._fs.real(folder / path)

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


def _parsed(name: str, path: tuple[str, ...], text: str, parser: Any) -> SourceFile:
    source = _Text(text.removeprefix("﻿"))
    tree = parser.parse(source.data)
    error = _error(tree.root_node, source) if tree.root_node.has_error else None
    if error is not None:
        return SourceFile(name, path, (), error=error)
    return SourceFile(name, path, (), _comments(tree.root_node, source), lines=source.lines())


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
    """The first node marked as an error or as missing, in the order of the text, as the file's error."""
    for node in _nodes(root):
        if node.is_missing:
            return Unparsable(source.place(node.start_byte)[0], f'missing "{node.type}"')
        if node.is_error:
            leaf = node
            while leaf.child_count:
                leaf = leaf.children[0]
            written = source.data[leaf.start_byte:leaf.end_byte].decode("utf-8", errors="replace")
            found = next((line.strip() for line in written.splitlines() if line.strip()), leaf.type)
            return Unparsable(source.place(node.start_byte)[0], f'unexpected "{found}"')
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
