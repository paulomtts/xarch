"""TreeSitterSourceTree with a cache folder: a file read again, unchanged, is not parsed again and is read the same; an
edit of a settings file that governs it, another version of tree-sitter or its grammars, reads it afresh; and
FsSourceTree, keeping its files in the same folder, never reads back the TypeScript reader's entries, nor it
FsSourceTree's."""
import json
import sys

from tests.modules.rules.adapters.ts_files import STANDARD
from xarch.modules.rules.adapters.fs_source_tree import FsSourceTree
from xarch.modules.rules.adapters.read_cache import ReadCache
from xarch.modules.rules.adapters.tree_sitter_source_tree import TreeSitterSourceTree
from xarch.platform.filesystem import FileSystem
from xarch.platform.jsonc import JsoncReader

FILES = {"src/a.ts": 'import { m } from "@x/m";\n', "src/core/m.ts": "export const m = 1;\n",
         "src/b/m.ts": "export const m = 2;\n", "src/c.py": "import os\n"}
"""A project whose file a.ts imports through an alias, and a Python file beside it."""
PATHS = [("a.ts",), ("core", "m.ts")]


class Counting:
    """A parser that counts the texts it parses."""

    def __init__(self, parser):
        self.parser, self.parsed = parser, 0

    def parse(self, data):
        self.parsed += 1
        return self.parser.parse(data)


def project(tmp_path, target: str = "src/core/*"):
    for name, text in {**FILES, "tsconfig.json": json.dumps({"compilerOptions": {"paths": {"@x/*": [target]}}})}.items():
        (tmp_path / "p" / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "p" / name).write_text(text)
    (tmp_path / "code").mkdir(exist_ok=True)
    (tmp_path / "code" / "reader.py").write_text("READER = 1\n")


def read(tmp_path):
    """What the reader reads of PATHS with the cache folder, and how many texts it parsed."""
    parsers = tuple(Counting(parser) for parser in TreeSitterSourceTree.grammars())
    reads = ReadCache(FileSystem(), tmp_path / "cache", tmp_path / "code")
    tree = TreeSitterSourceTree(FileSystem(), reads, JsoncReader(), grammars=lambda: parsers)
    found = tree.read(tmp_path / "p" / "src", PATHS, standard=STANDARD, private="", special="", language="typescript")
    return found, sum(parser.parsed for parser in parsers)


def test_a_second_read_of_unchanged_files_parses_none_and_reads_the_same(tmp_path):
    project(tmp_path)
    first, parsed = read(tmp_path)
    second, again = read(tmp_path)
    assert (parsed, again, second) == (2, 0, first)


def test_an_edited_tsconfig_reads_the_files_it_governs_afresh(tmp_path):
    project(tmp_path)
    read(tmp_path)
    project(tmp_path, "src/b/*")
    found, _ = read(tmp_path)
    assert found[0].imports[0].module == ("src", "b", "m")


def test_a_tsconfig_added_reads_the_files_it_governs_afresh(tmp_path):
    project(tmp_path)
    (tmp_path / "p" / "tsconfig.json").unlink()
    assert read(tmp_path)[0][0].imports[0].module == ("@x/m",)
    project(tmp_path)
    assert read(tmp_path)[0][0].imports[0].module == ("src", "core", "m")


def test_a_tsconfig_removed_reads_the_files_it_governed_afresh(tmp_path):
    project(tmp_path)
    read(tmp_path)
    (tmp_path / "p" / "tsconfig.json").unlink()
    found, parsed = read(tmp_path)
    assert (parsed, found[0].imports[0].module) == (2, ("@x/m",))


def test_a_nearer_tsconfig_added_reads_afresh_only_the_files_below_it(tmp_path):
    project(tmp_path)
    first, _ = read(tmp_path)
    (tmp_path / "p" / "src" / "core" / "tsconfig.json").write_text("{}")
    found, parsed = read(tmp_path)
    assert (parsed, found[0]) == (1, first[0])


def test_the_two_readers_keep_their_entries_apart_in_one_cache_folder(tmp_path):
    project(tmp_path)
    reads = ReadCache(FileSystem(), tmp_path / "cache", tmp_path / "code")
    python = FsSourceTree(FileSystem(), reads)
    typescript = TreeSitterSourceTree(FileSystem(), reads, JsoncReader())
    root = tmp_path / "p" / "src"

    def both():
        return (python.read(root, [("c.py",)], standard=frozenset(sys.stdlib_module_names), private="_", special="__"),
                typescript.read(root, [("a.ts",)], standard=STANDARD, private="", special=""))

    first = both()
    assert both() == first
    assert ([i.module for i in first[0][0].imports], [i.module for i in first[1][0].imports]) == (
        [("os",)], [("src", "core", "m")])


def test_another_grammar_version_reads_every_file_afresh(tmp_path, monkeypatch):
    project(tmp_path)
    read(tmp_path)
    assert read(tmp_path)[1] == 0
    monkeypatch.setattr("xarch.modules.rules.adapters.tree_sitter_source_tree.metadata.version",
                        lambda name: "0.0.0")
    assert read(tmp_path)[1] == 2
