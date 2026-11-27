"""TreeSitterSourceTree's comments: each with its marker and where it lies, its columns counted in characters on the
lines an editor shows."""
import pytest

from tests.modules.rules.adapters.ts_files import parsed_ts, read_ts
from xarch.kernel.source import CommentSpan
from xarch.modules.rules.domain.parsed import Comment


@pytest.mark.parametrize("text, comments", [
    pytest.param("const a = 1; // note\n", (Comment(1, "// note", 13, 20, 0, "//", False),), id="a line comment"),
    pytest.param("/* a\n b */\nx;\n", (Comment(1, "/* a\n b */", 0, 5, 2, "/*", False),), id="a block over two lines"),
    pytest.param("/** Doc. */\nfunction f() {}\n", (Comment(1, "/** Doc. */", 0, 11, 0, "/**", True),), id="a doc comment"),
    pytest.param("/**/\n", (Comment(1, "/**/", 0, 4, 0, "/*", False),), id="an empty block is no doc comment"),
    pytest.param("/***/\n", (Comment(1, "/***/", 0, 5, 0, "/*", False),), id="nor is one of a star alone"),
    pytest.param("const s = `// not one`;\nconst t = \"/* nor */\";\n", (), id="text in a template or a string is none"),
])
def test_each_comment_is_read_with_its_marker_and_where_it_lies(tmp_path, text, comments):
    assert read_ts(tmp_path, {"src/a.ts": text}, "a.ts").comments == comments


@pytest.mark.parametrize("text, comment", [
    pytest.param('const s = "é"; // x\n', Comment(1, "// x", 15, 19, 0, "//", False), id="characters, not bytes"),
    pytest.param("x;\r\n// a\r\n", Comment(2, "// a", 0, 4, 0, "//", False), id="CRLF line endings"),
    pytest.param("\ufeffconst a = 1; // x\n", Comment(1, "// x", 13, 17, 0, "//", False), id="a byte-order mark"),
])
def test_columns_are_characters_and_lines_are_the_editor_s(tmp_path, text, comment):
    assert read_ts(tmp_path, {"src/a.ts": text.encode("utf-8")}, "a.ts").comments == (comment,)


def test_a_text_in_no_file_is_read_for_its_comments():
    assert [c.span for c in parsed_ts("// a\n").comments] == [CommentSpan(1, 0, 4)]
