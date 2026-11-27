from xarch.modules.rules.adapters.read_cache import ReadCache
from xarch.modules.rules.domain.parsed import SourceFile
from xarch.platform.filesystem import FileSystem

CACHE = ReadCache(FileSystem())


def test_a_store_is_named_by_the_language_so_two_readers_never_share_one(tmp_path):
    one = ReadCache(FileSystem(), tmp_path / "c", tmp_path / "code").store_of("python", tmp_path / "app", ())
    other = ReadCache(FileSystem(), tmp_path / "c", tmp_path / "code").store_of("pascal", tmp_path / "app", ())
    assert one != other and one.parent == other.parent == tmp_path / "c"


def test_no_cache_folder_or_no_code_keeps_nothing(tmp_path):
    no_cache = ReadCache(FileSystem(), None, tmp_path)
    no_code = ReadCache(FileSystem(), tmp_path, None)
    assert (no_cache.store_of("python", tmp_path, ()), no_code.store_of("python", tmp_path, ())) == (None, None)


def test_what_is_kept_is_read_back_by_the_same_version_only(tmp_path):
    store = tmp_path / "s.pickle"
    CACHE.keep(store, "v1", {("a.py",): 1})
    assert (CACHE.kept(store, "v1"), CACHE.kept(store, "v2"), CACHE.kept(None, "v1")) == ({("a.py",): 1}, {}, {})


def test_a_store_that_cannot_be_read_is_empty_and_one_that_cannot_be_written_is_not_written(tmp_path):
    (tmp_path / "s.pickle").write_bytes(b"not kept")
    (tmp_path / "taken").write_text("a file")
    CACHE.keep(tmp_path / "taken" / "s.pickle", "v", {})
    assert CACHE.kept(tmp_path / "s.pickle", "v") == {}
    assert not (tmp_path / "taken" / "s.pickle").exists()


def test_the_digest_of_the_code_changes_with_a_file_and_with_what_is_added(tmp_path):
    (tmp_path / "r.py").write_text("A = 1\n")
    first = ReadCache(FileSystem(), None, tmp_path).code_digest("*.py")
    assert ReadCache(FileSystem(), None, tmp_path).code_digest("*.py", ("tree-sitter 0.27",)) != first
    (tmp_path / "r.py").write_text("A = 2\n")
    assert ReadCache(FileSystem(), None, tmp_path).code_digest("*.py") != first


def test_a_file_that_is_not_utf_8_or_cannot_be_read_holds_why_as_an_unreadable_error(tmp_path):
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "bad.ts").write_bytes(b"\xff\xfe")
    (tmp_path / "app" / "dir.ts").mkdir()
    bad = CACHE.read_text(tmp_path / "app", ("bad.ts",))
    folder = CACHE.read_text(tmp_path / "app", ("dir.ts",))
    assert isinstance(bad, SourceFile) and isinstance(folder, SourceFile)
    assert bad.name == "app/bad.ts" and bad.error.unreadable
    assert bad.error.message == "not UTF-8 text (byte 0xff at offset 0 cannot be decoded)"
    assert folder.error.unreadable and folder.error.message.startswith("cannot be read (")


def test_a_file_that_reads_gives_its_text(tmp_path):
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "a.ts").write_text("x\n")
    assert CACHE.read_text(tmp_path / "app", ("a.ts",)) == "x\n"


def test_a_file_is_named_by_its_path_below_the_root_s_folder(tmp_path):
    assert CACHE.name_of(tmp_path / "app", ("core", "a.x")) == "app/core/a.x"


def test_an_entry_is_fresh_when_its_text_and_what_its_imports_found_are_the_same():
    entry = (CACHE.text_digest("x"), ((("a",), True),), None)
    assert CACHE.entry_is_fresh(entry, "x", lambda steps: True)
    assert not CACHE.entry_is_fresh(entry, "y", lambda steps: True)
    assert not CACHE.entry_is_fresh(entry, "x", lambda steps: False)
    assert not CACHE.entry_is_fresh(None, "x", lambda steps: True)


def test_an_entry_is_fresh_when_every_file_read_beside_it_holds_the_same_text_or_is_still_not_there():
    entry = (CACHE.text_digest("x"), ((("tsconfig.json",), "d1"), (("src", "tsconfig.json"), None)), None)
    there = {("tsconfig.json",): "d1"}
    assert CACHE.entry_is_fresh(entry, "x", lambda steps: False, there.get)
    assert not CACHE.entry_is_fresh(entry, "x", lambda steps: False, {**there, ("src", "tsconfig.json"): "d2"}.get)
    assert not CACHE.entry_is_fresh(entry, "x", lambda steps: False, {("tsconfig.json",): "d3"}.get)
