"""In-memory implementation of spec's ExampleReader port. Not an adapter: a test double only."""
from __future__ import annotations

from xarch.kernel.source import CommentSpan, Import, Unparsable


class FakeExampleReader:
    """Satisfies spec's ExampleReader: what each text given imports, or where it does not parse, and where the comments
    of each text given lie, recording the language each is handed (languages); any other text imports nothing and holds no comment."""

    def __init__(self, reads: dict[str, tuple[Import, ...] | Unparsable] | None = None,
                 comments: dict[str, tuple[CommentSpan, ...] | Unparsable] | None = None):
        self._reads = dict(reads or {})
        self._comments = dict(comments or {})
        self.languages: list[str] = []

    def imports(self, text: str, language: str) -> tuple[Import, ...] | Unparsable:
        self.languages.append(language)
        return self._reads.get(text, ())

    def comments(self, text: str, language: str) -> tuple[CommentSpan, ...] | Unparsable:
        self.languages.append(language)
        return self._comments.get(text, ())
