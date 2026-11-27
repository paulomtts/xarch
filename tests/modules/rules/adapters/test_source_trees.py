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


def test_the_files_below_a_root_are_listed_whatever_the_language(tmp_path):
    (tmp_path / "a.x").write_text("")
    assert (trees().paths(tmp_path, (".x",)), trees().absent([tmp_path, tmp_path / "no"])) == ([("a.x",)], [tmp_path / "no"])


def test_a_text_and_a_resolved_path_answer_whatever_the_language(tmp_path):
    (tmp_path / "a.x").write_text("hi")
    found = (trees().text(tmp_path / "a.x"), trees().text(tmp_path / "no"), trees().existing([tmp_path, tmp_path / "no"]))
    assert found == ("hi", None, frozenset([tmp_path])) and trees().resolved(tmp_path, "a.x") == tmp_path / "a.x"
