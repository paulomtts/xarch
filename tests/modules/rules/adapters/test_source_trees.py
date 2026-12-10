from pathlib import Path

import pytest

from xarch.modules.rules.adapters.source_trees import SourceTrees
from xarch.modules.rules.domain.errors import ReaderUnavailable
from xarch.modules.rules.domain.parsed import SourceFile
from xarch.platform.filesystem import FileSystem


class Named:
    """A reader of one language that answers with a file named for it."""

    def __init__(self, language: str):
        self.language = language

    def read(self, root, paths, *args, **kwargs):
        return [SourceFile(self.language, path, ()) for path in paths]

    def parsed(self, text, standard, **kwargs):
        return SourceFile(self.language, (), ())


def trees() -> SourceTrees:
    return SourceTrees(FileSystem(), {"python": Named("python"), "pascal": Named("pascal")})


@pytest.mark.parametrize("language, name", [pytest.param("pascal", "pascal", id="one language"),
                                            pytest.param("python", "python", id="the other")])
def test_a_read_and_a_parse_go_to_the_reader_of_the_language_named(tmp_path, language, name):
    found = trees().read(tmp_path, [("a.x",)], standard=frozenset(), private="", special="", language=language)
    parsed = trees().parsed("", frozenset(), private="", special="", language=language)
    assert [f.name for f in found] + [parsed.name] == [name, name]


def test_a_language_with_no_reader_is_refused_naming_those_xarch_reads(tmp_path):
    message = r"^the profile's language, cobol, has no reader: xarch reads pascal, python$"
    with pytest.raises(ReaderUnavailable, match=message):
        trees().read(tmp_path, [], standard=frozenset(), private="", special="", language="cobol")


def test_a_read_or_a_parse_that_names_no_language_fails_loudly(tmp_path):
    with pytest.raises(TypeError, match="language"):
        trees().read(tmp_path, [], standard=frozenset(), private="", special="")
    with pytest.raises(TypeError, match="language"):
        trees().parsed("", frozenset(), private="", special="")


def test_the_files_below_a_root_are_listed_whatever_the_language(tmp_path):
    (tmp_path / "a.x").write_text("")
    assert (trees().paths(tmp_path, (".x",)), trees().absent([tmp_path, tmp_path / "no"])) == ([("a.x",)], [tmp_path / "no"])


def test_a_text_and_a_resolved_path_answer_whatever_the_language(tmp_path):
    (tmp_path / "a.x").write_text("hi")
    found = (trees().text(tmp_path / "a.x"), trees().text(tmp_path / "no"), trees().existing([tmp_path, tmp_path / "no"]))
    assert found == ("hi", None, frozenset([tmp_path])) and trees().resolved(tmp_path, "a.x") == tmp_path / "a.x"


def files() -> SourceTrees:
    return SourceTrees(FileSystem(), {})


def test_a_file_or_a_folder_exists_and_a_path_that_is_not_there_does_not(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "x.py").write_text("")
    assert files().existing([tmp_path / "a", tmp_path / "a" / "x.py", tmp_path / "b"]) == {tmp_path / "a",
                                                                                          tmp_path / "a" / "x.py"}


def test_a_root_that_is_no_folder_is_absent_in_the_order_given(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "f.py").write_text("")
    assert files().absent([tmp_path / "f.py", tmp_path / "a", tmp_path / "b"]) == [tmp_path / "f.py", tmp_path / "b"]


@pytest.mark.parametrize("make, listed", [
    pytest.param(lambda root: (root / "a.py").write_text(""), [("a.py",)], id="a file ending in .py is listed"),
    pytest.param(lambda root: (root / "__main__.py").mkdir(), [], id="a folder whose name ends in .py is not a source file"),
    pytest.param(lambda root: (root / "pkg" / "x.py").mkdir(parents=True), [],
                 id="nor is one below a folder, and its folder is not read as a file either"),
    pytest.param(lambda root: (root / "gone.py").symlink_to(root / "nowhere"), [],
                 id="a link that points at nothing is not a source file"),
])
def test_only_files_are_listed_as_source(tmp_path, make, listed):
    make(tmp_path)
    assert files().paths(tmp_path, (".py",)) == listed


def test_the_files_listed_are_those_whose_name_ends_in_the_extension_given(tmp_path):
    (tmp_path / "a.py").write_text("")
    (tmp_path / "b.pas").write_text("")
    assert files().paths(tmp_path, (".pas",)) == [("b.pas",)]


def test_the_files_listed_are_those_whose_name_ends_in_one_of_the_endings_given_each_once(tmp_path):
    (tmp_path / "b").mkdir()
    for name in ("x.d.ts", "a.ts", "b/c.tsx", "d.js"):
        (tmp_path / name).write_text("")
    assert files().paths(tmp_path, (".ts", ".tsx", ".d.ts")) == [("a.ts",), ("b", "c.tsx"), ("x.d.ts",)]


def test_a_path_is_resolved_from_the_folder_given_with_its_links_followed(tmp_path):
    (tmp_path / "real").mkdir()
    (tmp_path / "link").symlink_to(tmp_path / "real")
    assert files().resolved(tmp_path, Path("link")) == tmp_path / "real"
