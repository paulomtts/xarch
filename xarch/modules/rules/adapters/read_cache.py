"""What the readers share of keeping the files they read: the file of a cache that keeps them, named by the reader's
language as well as by the root and how it reads, so that two readers never read back each other's entries; the
digest of a reader's own code; what a store keeps and how it is written; how a file is read as text, with the error
that holds why when it cannot be; whether a kept entry still stands for the file; and the read of files that ties
these together, each reader handing it only how it parses a text."""
import hashlib
import pickle
from collections.abc import Callable
from pathlib import Path

from xarch.kernel.source import Unparsable
from xarch.modules.rules.domain.parsed import SourceFile
from xarch.platform.filesystem import FileSystem

Looked = tuple[tuple[tuple[str, ...], bool | str | None], ...]
"""What a parse looked up on disk, below the root or the root's folder as the reader's own look-up names it: each
place, by its steps, and whether a file or a folder was there; or each file it read beside the file parsed (a setting
of the project that decides what its imports name), by its steps, and the digest of its text, None when it was not
there."""
Parse = Callable[[str, tuple[str, ...], str], tuple[SourceFile, Looked]]
"""How a reader parses a file's text: given how the file is shown, its path below the root and its text, the file
read and what it looked up on disk."""


def _nowhere(steps: tuple[str, ...]) -> bool:
    """Whether a place is there, for a reader that looks nothing up: never asked, since its entries hold no place."""
    return False


def _unread(steps: tuple[str, ...]) -> str | None:
    """The digest of a file read beside the file parsed, for a reader that reads none: never asked, since its entries
    hold no such file."""
    return None


class ReadCache:
    """The cache folder a reader keeps the files it reads in, and the reader's own code its entries are keyed by; a
    reader with no folder or no code keeps nothing."""

    def __init__(self, fs: FileSystem, cache: Path | None = None, code: Path | None = None):
        self._fs, self._cache, self._code = fs, cache, code

    def read(self, language: str, root: Path, paths: list[tuple[str, ...]], handed: tuple, version: str, parse: Parse,
             exists: Callable[[tuple[str, ...]], bool] = _nowhere,
             digest: Callable[[tuple[str, ...]], str | None] = _unread) -> list[SourceFile]:
        """Each file at paths below root, read as text and parsed by parse, in order; one that is not UTF-8, or
        cannot be read, as a file holding why. The entries are kept in the store of the language, root and handed,
        written by that version of the reader's code: a file whose kept entry is fresh, by its text, by what exists
        says of each place its parse looked up and by what digest says of each file it read beside it, is not parsed
        again, and the store is written only when what it keeps changed."""
        store = self.store_of(language, root, handed)
        stored = self.kept(store, version)
        fresh: dict[tuple[str, ...], tuple[str, Looked, SourceFile]] = {}
        found: list[SourceFile] = []
        for path in paths:
            text = self.read_text(root, path)
            if isinstance(text, SourceFile):
                found.append(text)
                continue
            entry = stored.get(path)
            if self.entry_is_fresh(entry, text, exists, digest):
                fresh[path] = entry
            else:
                read, looked = parse(self.name_of(root, path), path, text)
                fresh[path] = (self.text_digest(text), looked, read)
            found.append(fresh[path][2])
        if store is not None and fresh != stored:
            self.keep(store, version, fresh)
        return found

    def store_of(self, language: str, root: Path, handed: tuple) -> Path | None:
        """The file of the cache that keeps the files of that language read below root the way handed says, or None
        with no cache or no code of the reader to name what wrote it."""
        if self._cache is None or self._code is None:
            return None
        key = hashlib.sha256(repr((language, str(root), handed)).encode("utf-8")).hexdigest()[:32]
        return self._cache / f"{key}.pickle"

    def code_digest(self, pattern: str, more: tuple[str, ...] = ()) -> str:
        """A digest of the reader's own code: every file below its folder that the pattern names, by path and content,
        then each of more."""
        digest = hashlib.sha256()
        for file in self._fs.files(self._code, pattern) if self._code is not None else []:
            digest.update(file.relative_to(self._code).as_posix().encode("utf-8") + b"\0")
            digest.update(self._fs.read_bytes(file) + b"\0")
        for extra in more:
            digest.update(extra.encode("utf-8") + b"\0")
        return digest.hexdigest()

    def kept(self, store: Path | None, version: str) -> dict:
        """What the store keeps, read by the reader's code as it is now; nothing when there is no store, when it
        cannot be read, or when other code wrote it."""
        if store is None:
            return {}
        try:
            stored, files = pickle.loads(self._fs.read_bytes(store))
        except Exception:
            return {}
        return files if stored == version and isinstance(files, dict) else {}

    def keep(self, store: Path, version: str, files: dict) -> None:
        """Write what the store keeps, the files read with the version of the code that read them; a store that
        cannot be written is left as it was."""
        try:
            self._fs.replace_bytes(store, pickle.dumps((version, files), protocol=pickle.HIGHEST_PROTOCOL))
        except OSError:
            return

    def read_text(self, root: Path, path: tuple[str, ...]) -> str | SourceFile:
        """The file below root as UTF-8 text; one that is not UTF-8, or cannot be read, as a file holding why as its
        unreadable error."""
        name = self.name_of(root, path)
        try:
            return self._fs.read_text(root.joinpath(*path))
        except UnicodeDecodeError as e:
            return SourceFile(name, path, (), error=Unparsable(
                0, f"not UTF-8 text (byte {e.object[e.start]:#04x} at offset {e.start} cannot be decoded)",
                unreadable=True))
        except OSError as e:
            return SourceFile(name, path, (), error=Unparsable(0, f"cannot be read ({e.strerror or e})", unreadable=True))

    def name_of(self, root: Path, path: tuple[str, ...]) -> str:
        """How the file at path below root is shown: its path below the root's folder, the root's name first."""
        return root.joinpath(*path).relative_to(root.parent).as_posix()

    def text_digest(self, text: str) -> str:
        """A digest of the text a file was read as, by which a kept entry is known to stand for it."""
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def entry_is_fresh(self, entry: tuple | None, text: str, exists: Callable[[tuple[str, ...]], bool],
                       digest: Callable[[tuple[str, ...]], str | None] = _unread) -> bool:
        """Whether a kept entry (the text's digest, what its imports found on disk, the file read) stands for the
        text: the same text, every place its imports looked up still found, or not found, as it was, and every file
        read beside it holding the same text, or still not there."""
        return entry is not None and entry[0] == self.text_digest(text) and all(
            (exists(steps) if isinstance(there, bool) else digest(steps)) == there for steps, there in entry[1])
