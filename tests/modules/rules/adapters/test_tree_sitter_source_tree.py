"""TreeSitterSourceTree on real files: whether a TypeScript file parses, how many lines it holds, and what it says when
its extra is not installed."""
import pytest

from tests.modules.rules.adapters.ts_files import STANDARD, read_ts
from xarch.kernel.source import Unparsable
from xarch.modules.rules.adapters.read_cache import ReadCache
from xarch.modules.rules.adapters.source_trees import SourceTrees
from xarch.modules.rules.adapters.tree_sitter_source_tree import TreeSitterSourceTree
from xarch.modules.rules.domain.errors import ReaderUnavailable
from xarch.platform.filesystem import FileSystem
from xarch.platform.jsonc import JsoncReader


def missing():
    raise ImportError("No module named 'tree_sitter'")


def without_extra() -> TreeSitterSourceTree:
    return TreeSitterSourceTree(FileSystem(), ReadCache(FileSystem()), JsoncReader(), grammars=missing)


def test_a_file_that_parses_holds_no_error_and_counts_its_lines(tmp_path):
    read = read_ts(tmp_path, {"src/a.ts": "const a = 1;\nexport {};"}, "a.ts")
    assert (read.error, read.lines) == (None, 2)


@pytest.mark.parametrize("text, error", [
    pytest.param("const x = 1 +;\n", Unparsable(1, 'unexpected "+"'), id="a token where none may be"),
    pytest.param("function f( {\n", Unparsable(1, 'unexpected "function"'), id="a list left open"),
    pytest.param("f(;\n", Unparsable(1, 'missing ")"'), id="a token the grammar expected"),
    pytest.param('const a = 1;\nlet x = "a" "b";\n', Unparsable(2, 'unexpected "\\"a\\""'),
                 id="a string found is quoted whole, its quotes escaped"),
])
def test_a_file_that_does_not_parse_says_where_and_what_was_found(tmp_path, text, error):
    assert read_ts(tmp_path, {"src/a.ts": text}, "a.ts").error == error


def test_a_file_that_is_not_utf8_holds_why_as_an_unreadable_error(tmp_path):
    assert read_ts(tmp_path, {"src/a.ts": b"const a = '\xff';\n"}, "a.ts").error == Unparsable(
        0, "not UTF-8 text (byte 0xff at offset 11 cannot be decoded)", unreadable=True)


def test_a_file_that_cannot_be_read_holds_why_as_an_unreadable_error(tmp_path):
    (tmp_path / "src" / "a.ts").mkdir(parents=True)
    error = read_ts(tmp_path, {}, "a.ts").error
    assert (error.line, error.message.startswith("cannot be read ("), error.unreadable) == (0, True, True)


def test_the_grammar_follows_the_file_s_ending(tmp_path):
    files = {"src/a.ts": "const n = <number>x;\n", "src/b.tsx": "const n = <number>x;\n",
             "src/c.tsx": "const e = <Foo bar={1} />;\n", "src/d.mts": "const n = <number>x;\n",
             "src/e.cts": "const n = <number>x;\n"}
    assert [read_ts(tmp_path, files, name).error is None for name in ("a.ts", "b.tsx", "c.tsx", "d.mts", "e.cts")] == [
        True, False, True, True, True]


def test_a_deep_expression_is_read_without_recursion(tmp_path):
    files = {"src/a.ts": "const x = " + " + ".join(["1"] * 5000) + ";\n",
             "src/b.ts": "const y = " + "(" * 1000 + "1" + ")" * 1000 + ";\n"}
    assert [read_ts(tmp_path, files, name).error for name in ("a.ts", "b.ts")] == [None, None]


def test_a_shebang_line_is_neither_an_error_nor_a_comment(tmp_path):
    read = read_ts(tmp_path, {"src/a.ts": "#!/usr/bin/env node\nconst a = 1;\n"}, "a.ts")
    assert (read.error, read.comments) == (None, ())


def test_a_file_is_named_by_its_path_below_the_root_s_folder(tmp_path):
    read = read_ts(tmp_path, {"src/core/a.ts": "export {};\n"}, "core/a.ts")
    assert (read.name, read.path) == ("src/core/a.ts", ("core", "a.ts"))


def test_without_its_extra_the_reader_says_how_to_install_it(tmp_path):
    with pytest.raises(ReaderUnavailable) as caught:
        without_extra().parsed("", frozenset(), private="", special="", language="typescript")
    assert str(caught.value) == (
        "the profile's language, typescript, needs its reader, which is not installed: install xarch with the extra, "
        "`uv tool install 'xarch[typescript] @ git+https://github.com/paulomtts/xarch'` or "
        "`pip install 'xarch[typescript] @ git+https://github.com/paulomtts/xarch'`")


def test_without_its_extra_a_read_of_files_is_refused_too(tmp_path):
    with pytest.raises(ReaderUnavailable):
        without_extra().read(tmp_path, [("a.ts",)], standard=frozenset(), private="", special="", language="typescript")


def test_listing_a_folder_needs_no_parser(tmp_path):
    (tmp_path / "a.ts").write_text("")
    (tmp_path / "b.js").write_text("")
    trees = SourceTrees(FileSystem(), {"typescript": without_extra()})
    assert trees.paths(tmp_path, (".ts", ".tsx", ".mts", ".cts")) == [("a.ts",)]


class Counting:
    """A parser that counts the texts it parses."""

    def __init__(self, parser):
        self.parser, self.parsed = parser, 0

    def parse(self, data):
        self.parsed += 1
        return self.parser.parse(data)


def counted(tmp_path, predefined: frozenset[str]) -> int:
    parsers = tuple(Counting(parser) for parser in TreeSitterSourceTree.grammars())
    reads = ReadCache(FileSystem(), tmp_path / "cache", tmp_path / "code")
    tree = TreeSitterSourceTree(FileSystem(), reads, JsoncReader(), grammars=lambda: parsers)
    found = tree.read(tmp_path / "src", [("a.ts",)], standard=STANDARD, private="", special="", language="typescript",
                      predefined=predefined)
    assert found[0].error is None
    return sum(parser.parsed for parser in parsers)


def test_a_file_read_again_the_same_way_is_not_parsed_again(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "code").mkdir()
    (tmp_path / "src" / "a.ts").write_text("const a = 1;\n")
    (tmp_path / "code" / "reader.py").write_text("")
    assert [counted(tmp_path, frozenset({"x"})), counted(tmp_path, frozenset({"x"})),
            counted(tmp_path, frozenset({"y"}))] == [1, 0, 1]


@pytest.mark.parametrize("text, exported", [
    pytest.param("export default function a() {}\n", (("default", "a"),), id="a named default declaration"),
    pytest.param("export default abstract class K {}\n", (("default", "K"),), id="a default class"),
    pytest.param("export default class {}\n", (("default", "default"),), id="an anonymous default"),
    pytest.param("const a = 1;\nexport default a;\n", (("default", "a"),), id="a default name"),
    pytest.param("function a() {}\nfunction c() {}\nexport { a as b, c, a as default };\n",
                 (("b", "a"), ("default", "a")), id="aliases, a name exported as itself left out"),
    pytest.param('export { a as b } from "./x.ts";\nexport function f() {}\n', (), id="a re-export and a plain export"),
])
def test_a_declaration_exported_under_another_name_than_its_own_says_so(tmp_path, text, exported):
    assert read_ts(tmp_path, {"src/a.ts": text}, "a.ts").exported == exported
