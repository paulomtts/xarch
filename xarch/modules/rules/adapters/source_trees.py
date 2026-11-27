"""SourceTree for every language xarch reads: it lists, looks up and reads files itself, whatever the language, and
hands each read and each parse to the reader of the language the profile names."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path

from xarch.modules.rules.application.ports.source_tree import SourceTree
from xarch.modules.rules.domain.errors import ReaderUnavailable
from xarch.modules.rules.domain.parsed import SourceFile
from xarch.platform.filesystem import FileSystem


class SourceTrees:
    """The files below a root answered from the file system; a read or a parse answered by the reader of the language
    it is asked for, or refused when xarch has none."""

    def __init__(self, fs: FileSystem, readers: Mapping[str, SourceTree]):
        self._fs, self._readers = fs, readers

    def absent(self, roots: Iterable[Path]) -> list[Path]:
        return [root for root in roots if not self._fs.is_dir(root)]

    def paths(self, root: Path, extensions: tuple[str, ...]) -> list[tuple[str, ...]]:
        return sorted({f.relative_to(root).parts for extension in extensions for f in self._fs.files(root, f"*{extension}")})

    def existing(self, paths: Iterable[Path]) -> frozenset[Path]:
        return frozenset(path for path in paths if self._fs.exists(path))

    def text(self, path: Path) -> str | None:
        return self._fs.read_text(path) if self._fs.is_file(path) else None

    def resolved(self, folder: Path, path: Path) -> Path:
        return self._fs.real(folder / path)

    def read(self, root: Path, paths: list[tuple[str, ...]], *args, language: str = "", **kwargs) -> list[SourceFile]:
        return self._reader(language).read(root, paths, *args, language=language, **kwargs)

    def parsed(self, text: str, standard: frozenset[str], *, language: str = "", **kwargs) -> SourceFile:
        return self._reader(language).parsed(text, standard, language=language, **kwargs)

    def _reader(self, language: str) -> SourceTree:
        if language not in self._readers:
            raise ReaderUnavailable(language, f"has no reader: xarch reads {', '.join(sorted(self._readers))}")
        return self._readers[language]
