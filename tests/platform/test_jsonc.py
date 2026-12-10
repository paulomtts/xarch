"""Reading JSON with comments and trailing commas into plain values, keeping what a string holds, and refusing a text
that is no JSON once they are dropped."""
import pytest

from xarch.platform.jsonc import JsoncReader


@pytest.mark.parametrize("text, document", [
    pytest.param('{"a": 1, // c\n "b": [1, 2,],}', {"a": 1, "b": [1, 2]}, id="a line comment and trailing commas"),
    pytest.param('/* x */ {"u": "http://x"}', {"u": "http://x"}, id="a block comment, and // inside a string kept"),
    pytest.param('{"s": "a /* b */ c", "t": ",}"}', {"s": "a /* b */ c", "t": ",}"},
                 id="markers and commas in strings kept"),
    pytest.param('{"q": "a\\" // b"}', {"q": 'a" // b'}, id="an escaped quote does not end the string"),
    pytest.param('\ufeff{"a": 1}', {"a": 1}, id="a leading byte-order mark dropped"),
    pytest.param('{"a": 1/**/, "b": 2}', {"a": 1, "b": 2}, id="a block comment between tokens"),
])
def test_jsonc_reads_into_plain_values(text, document):
    assert JsoncReader().read(text) == document


@pytest.mark.parametrize("text", ['{"a": }', "", '{"a": 1 /* open'])
def test_text_that_is_not_jsonc_raises_value_error(text):
    with pytest.raises(ValueError, match="Expecting"):
        JsoncReader().read(text)


def test_an_error_after_a_block_comment_of_several_lines_is_at_the_line_the_text_has_it_on():
    with pytest.raises(ValueError, match="line 3"):
        JsoncReader().read('{/* one\ntwo */\n "a": }')
