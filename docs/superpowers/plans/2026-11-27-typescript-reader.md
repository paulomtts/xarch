# TypeScript Reader Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `language: typescript` makes `xarch check`, `where`, `profile check` and `profile explain` read `.ts`, `.tsx`, `.mts` and `.cts` files through a tree-sitter reader that fills the same neutral facts the Python reader fills, with a `node-test` testing preset and a real profile for pjx-ls.

**Architecture:** Every service hands the reader the profile's language name and the names it binds without an import; a language-free dispatcher (`rules/adapters/source_trees.py`) hands each call to the reader whose `LANGUAGE` matches, and wiring builds one reader per language. The new adapter `rules/adapters/tree_sitter_source_tree.py` is the only file that imports tree-sitter (lazily, behind the extra `xarch[typescript]`), shares the read cache with the Python reader, and resolves imports through tsconfig and package.json itself, with JSONC parsed by `platform/jsonc.py`. The engine changes only where it assumed Python's shape (B1, B5, D5, D6, F1).

**Tech Stack:** Python 3.13, uv, pytest, ruff, PyYAML, `tree-sitter` and `tree-sitter-typescript` from PyPI (optional extra and dev group).

**Spec:** `/home/mtts/Code/xarch/docs/superpowers/specs/2026-11-26-typescript-reader-design.md` (cited below as "spec §n"; its line numbers cite xarch at 17895023, which is this branch's base).

## Global Constraints

- "`tree-sitter` 0.27, `tree-sitter-typescript` 0.23 from PyPI, optional extra `xarch[typescript]`"; `[project.optional-dependencies] typescript = ["tree-sitter>=0.27", "tree-sitter-typescript>=0.23"]`; "The dev group adds the same two, so the whole suite runs in CI"; "The lock is updated."
- "**No type checker.** No inference, no overload resolution, no following a type through generics. A fact that needs types is graded `partial` or left out."
- "**No Node and no TypeScript compiler.** Nothing of the app runs. The only files read under `node_modules` are a tsconfig that an `extends` names by package."
- "**No project references, no `rootDirs`, no `moduleSuffixes`, no `typesVersions`, no package `exports` of outside packages.**" An import they would resolve "finds no file and is listed `unresolved`".
- "**No JavaScript files.** `.js` and `.mjs` files are not read. An import written `./x.js` is mapped to `./x.ts` under NodeNext rules, but a `.js` source file is not."
- "**No xarch review on TypeScript apps.**" "Nothing in this scope enables it or tests it." "**No bundled TypeScript profile** ... and no `xarch init`/`xarch new` template for TypeScript." "**No xarch settings from `package.json`.**"
- Anti-goal: "**Python assumptions in the TypeScript reader.** It must not copy the `ast` reader's choices where TypeScript differs: a `self` parameter, an underscore marking a private name, `__init__`, dotted module names, keyword arguments."
- Anti-goal: "**TypeScript assumptions leaking back** into the engine, spec or the Python reader. Examples: a `node:` prefix outside the reader, a `/` path separator read as a module step outside the reader, an `index` file named in code."
- Anti-goal: "**tree-sitter outside the reader adapter.** Only the new adapter imports `tree_sitter` or `tree_sitter_typescript`. The seam test enforces this."
- Anti-goal: "**`exact` where it is not.** A fact that misses a case the syntax allows is `partial`, with a note naming the case."
- "No breaking change for Python profiles. If the builder finds one, it goes under Breaking changes first, as the changelog test requires."
- The pjx-ls profile: "Write it to `/home/mtts/Code/pjx-ls/architecture.yaml` and leave it uncommitted." Nothing else in `/home/mtts/Code/pjx-ls` is written.
- The pjx-ls findings json "is **written by hand from section 6.3 and reviewed line by line against the source**, never dumped from the code under test".
- Missing-extra test: "injected through its constructor, so no `sys.modules` patching and no `pytest.importorskip`, which the pytest preset counts as a skip".
- Repo rules every task keeps (from `ruff.toml` and `architecture.yaml`): no `#` comments in `xarch/` code (`no-comments`), absolute imports only (TID252), lines up to 140, a public function says its return type, no `.resolve()`/`.absolute()`/`os.path.abspath`/`os.path.realpath` in adapters or services (`never: ambient`), every new file of `xarch/` reached by a unit test in its mirrored folder (`dead-code.untested`), a class in `adapters/` is built only in `bootstrap/` (`holds.classes.built_by`), and an adapter file imports `platform/` or a contract (`imports.must`).
- `tests/architecture/test_language_seam.py` passes after every task.
- The plan's test snippets compress rows: a `...` body means "the same arrange and act as the test above, then the assertion the row or the trailing note gives", and a trailing `# ...` note or `# Review Focus n` marker is for the reader of the plan only. The tests as written carry no `#` comment, put each statement on its own line and bind no lambda to a name (ruff's `E` set and xarch's own `no-comments` read `tests/` too).

**Gate** (CI's commands, `.github/workflows/ci.yml`; run from `/home/mtts/Code/xarch`). Every task's last verification step runs:

```bash
uv run ruff check && uv run pytest -q && uv run xarch check && uv run xarch check --strict && uv run xarch profile check architecture.yaml
```

Expected: ruff `All checks passed!`, pytest all passed (no skips added), the three xarch commands exit 0.

**Commits:** one per task, in the repo's style (`git log`): one or more long sentences saying what now holds and what the user sees, then a blank line and `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Each task gives its message.

## Review Focus

1. **Text as an editor shows it** (CRLF line endings, a byte-order mark, non-ASCII characters before a comment): lines and comment columns are the editor's, columns counted in characters, not tree-sitter's bytes. Pinned in Task 7 (`test_columns_are_characters_and_lines_are_the_editor_s`).
2. **A `.ts` file that is not UTF-8 or cannot be read**: it holds an unreadable error worded as the Python reader words it, and the check goes on. Pinned in Task 7 (`test_a_file_that_is_not_utf8_holds_why_as_an_unreadable_error`).
3. **Generated code: a very long or deeply nested expression**: read without `RecursionError`. Pinned in Task 7 (`test_a_deep_expression_is_read_without_recursion`) and Task 9 (`test_uses_are_found_in_a_deep_expression`).
4. **The grammar follows the ending**: `<number>x` is a cast in `.ts` and JSX is read in `.tsx`, so neither is a syntax error in its own file. Pinned in Task 7 (`test_the_grammar_follows_the_file_s_ending`).
5. **`"."` and `".."` as specifiers** (and `"./"`): they name the folder's `index.ts`, the same record a Python `from . import x` gives. Pinned in Task 8 (`test_a_dot_specifier_names_the_folder_s_index_file`).

---

## File Structure

Created:

- `xarch/modules/rules/adapters/read_cache.py`: the read cache both readers share (A5), as functions (a class here would have to be built by bootstrap).
- `xarch/modules/rules/adapters/source_trees.py`: `SourceTrees`, the language-free `SourceTree` that hands `read`/`parsed` to the reader of the language named (A1, spec §7).
- `xarch/modules/rules/adapters/tree_sitter_source_tree.py`: `TreeSitterSourceTree` (`LANGUAGE = "typescript"`), the whole TypeScript reader, one seam file, its module docstring specifying every fact as `fs_source_tree.py:1-160` does.
- `xarch/platform/jsonc.py`: `JsoncReader`.
- `xarch/architectures/presets/language/typescript.yaml`, `xarch/architectures/presets/testing/node-test.yaml`.
- Tests: `tests/modules/rules/adapters/test_read_cache.py`, `test_source_trees.py`, `ts_files.py` (shared helper), `test_tree_sitter_source_tree.py`, `_comments.py`, `_imports.py`, `_scopes.py`, `_classes.py`, `_functions.py`, `_settings.py`, `_tests.py`, `_cache.py`, `test_reader_parity.py`; `tests/modules/rules/application/test_language_handed.py`; `tests/platform/test_jsonc.py`; `tests/bootstrap/test_typescript_language.py`, `test_typescript_app.py`, `test_typescript_settings.py`, `recorded.py`, `test_recorded_typescript_corpus.py`; `tests/bootstrap/corpora/pjx-ls-3fb8a9c.tar.xz`, `.yaml`, `.json`.
- `/home/mtts/Code/pjx-ls/architecture.yaml` (uncommitted).

Modified: `xarch/profile_values/language.py`, `xarch/profile_values/testing.py`, `xarch/modules/rules/application/ports/source_tree.py`, the six services that call it, `rules/application/controller.py`, `rules/domain/errors.py`, `rules/adapters/fs_source_tree.py`, `rules/application/logic/written.py`, `rules/application/logic/where.py`, `kernel/logic/source.py`, `spec/application/ports/example_reader.py`, `spec/application/services/architecture.py`, `spec/application/services/publishing.py`, `spec/application/logic/language_file.py`, `spec/application/logic/profile_checks.py`, `spec/application/logic/file_types.py`, `architectures/presets/format/file_types.yaml`, `bootstrap/wiring.py`, `pyproject.toml`, `uv.lock`, `architecture.yaml`, `tests/fakes/filesystem.py`, `tests/fakes/example_reader.py`, `tests/architecture/test_language_seam.py`, `tests/bootstrap/test_recorded_corpora.py`, `README.md`, `CHANGELOG.md`.

Decisions this plan makes that the spec leaves to the builder or that the repo forces (each repeated where it applies):

- The handed set of names bound without an import is called `predefined`, not `builtins` (spec A2/A3): `builtins` is Python's `namespace` in `python.yaml`, so the seam guard forbids it as an identifier everywhere outside the seam, and the spec's name would need about ten new `EXEMPT` entries.
- `SourceTrees` takes the `FileSystem` and answers `absent`, `paths`, `existing`, `text` and `resolved` itself, instead of "the first reader by name" (spec §7): it then meets `adapters.imports.must` (an adapter imports `platform/`), and no answer depends on which readers are installed.
- The read cache is `read_cache.py`, a module of functions; each reader passes the glob of xarch's own code (`"*.py"`) from inside its seam file, so no ending is written outside the seam.
- The reader is one file. The Python reader ignores the handed `predefined` set (Python behavior unchanged).
- `docs.example_notes` is **not** extended with the new adapter (spec §7 last bullet): a note needs a file in `docs/examples/`, which changes the examples `xarch review calibrate` holds xarch's profile to. See the hand-off note.

---

### Task 1: The reader is handed the language's name and the names it binds without an import

Spec A2, A3, A4. Python behavior unchanged.

**Files:**
- Modify: `xarch/profile_values/language.py:129-181` (`CheckedLanguage`: two fields at the end, docstring)
- Modify: `xarch/modules/spec/application/services/architecture.py:62-71,157-159,194-206`
- Modify: `xarch/modules/spec/application/ports/example_reader.py:11-18`
- Modify: `xarch/modules/spec/application/services/publishing.py:88-93`
- Modify: `xarch/modules/rules/application/ports/source_tree.py:23-55`
- Modify: `xarch/modules/rules/adapters/fs_source_tree.py:223-226,302-304` (accept both keywords, read neither)
- Modify: `xarch/modules/rules/application/services/source_check.py:94-101`, `holding.py:27-42`, `sources.py:52-53`, `asking.py:26-28`, `examples.py:67-68`, `source_reading.py` (whole)
- Modify: `xarch/modules/rules/application/controller.py:151-172` (`ReaderController`)
- Modify: `tests/fakes/filesystem.py:17-78` (`FakeSourceTree`), `tests/fakes/example_reader.py`, `tests/modules/spec/application/builders.py:24-33`
- Modify: `tests/modules/spec/application/test_language.py` (the `CheckedLanguage(...)` equalities), `tests/modules/rules/application/test_standard_handed.py:71-76`
- Create: `tests/modules/rules/application/test_language_handed.py`
- Test: `tests/modules/spec/application/test_examples.py`

**Interfaces:**
- Produces: `CheckedLanguage.name: str = ""` and `CheckedLanguage.predefined: frozenset[str] = frozenset()`, added after `worked` so no positional construction shifts.
- Produces (port, `source_tree.py`): `read(self, root, paths, tables=(), immutable=(), interface=(), *, standard, private, special, declared=(), globals=(), language: str = "", predefined: frozenset[str] = frozenset()) -> list[SourceFile]` and `parsed(self, text, standard, *, private, special, immutable=(), interface=(), language: str = "", predefined: frozenset[str] = frozenset()) -> SourceFile`. Docstring: `language` is the profile's language by name, which a reader of one language ignores; `predefined` are the names the language binds without an import.
- Produces: `ExampleReader.imports(text: str, language: str)`, `.comments(text: str, language: str)`; `ArchitectureService.imports(text: str, language: str) -> tuple[Import, ...]`, `.comments(text: str, language: str) -> tuple[CommentSpan, ...]`; `ReaderController.imports(text: str, language: str)`, `.comments(text: str, language: str)`; `SourceReadService.imports(text: str, language: str)`, `.comments(text: str, language: str)`.
- Produces (fakes): `FakeSourceTree.languages: list[str]` and `FakeSourceTree.predefined: list[frozenset[str]]`, one entry per `read`/`parsed`, in call order; `FakeExampleReader.languages: list[str]`, one per `imports`/`comments`; `spec_controller(..., reader: FakeExampleReader | None = None)`.

- [ ] **Step 1: Write the failing tests**

`tests/modules/rules/application/test_language_handed.py`, modelled on `test_standard_handed.py` (same `tree()`, `ROOT`, `TESTS`, `DOMAIN`, `PARSED`, controller and command values):

```python
"""Use case: every service that reads the app's code hands the reader the profile's language by name and the names it
binds without an import, so that the reader of that language reads it; the reading of a text for spec hands the
language spec names and no such names."""
PREDEFINED = frozenset({"writeln"})
LANGUAGE = replace(PYTHON, name="pascal", predefined=PREDEFINED)

def test_the_check_hands_them_for_the_app_and_for_the_tests():
    ...check_app as in test_standard_handed...
    assert (found.languages, found.predefined) == (["pascal", "pascal"], [PREDEFINED, PREDEFINED])

def test_the_holds_question_hands_them_for_the_files_given_and_for_the_other_files_of_the_app():
    assert (found.languages, found.predefined) == (["pascal", "pascal"], [PREDEFINED, PREDEFINED])

def test_the_sources_read_for_a_module_that_reads_the_app_s_code_hand_them():
    assert (found.languages, found.predefined) == (["pascal"], [PREDEFINED])

def test_an_eval_s_facts_are_read_with_them():
    assert (found.languages, found.predefined) == (["pascal"], [PREDEFINED])

def test_the_examples_of_a_profile_s_own_checks_and_evals_are_read_with_them():
    assert (found.languages, found.predefined) == (["pascal"] * 4, [PREDEFINED] * 4)

def test_a_text_read_for_spec_hands_the_language_spec_names_and_no_predefined_names():
    reader = ReaderController(SourceReadService(found))
    reader.imports("nothing", "pascal")
    reader.comments("nothing", "pascal")
    assert (found.languages, found.predefined) == (["pascal", "pascal"], [frozenset(), frozenset()])
```

In `tests/modules/spec/application/test_language.py` add:

```python
def test_the_checks_read_the_language_s_name_and_the_names_it_binds_without_an_import():
    assert (view(BASE | {"language": "pascal"}, {"pascal": PASCAL}).name,
            view(BASE | {"language": "pascal"}, {"pascal": PASCAL}).predefined) == ("pascal", frozenset({"writeln"}))
    assert view(BASE | {"language": "pascal"}, {"pascal": LISTED}).predefined == frozenset({"fetch"})
```

and add `name=...` and `predefined=frozenset({"writeln"})` to the existing `CheckedLanguage(...)` equalities in that file (`name="pascal"` or `"python"`, as each profile names it or falls to the first by name; the `{}` row stays `CheckedLanguage()`).

In `tests/modules/spec/application/test_examples.py` add:

```python
def test_each_example_is_read_by_the_reader_of_the_language_the_profile_names():
    reader = FakeExampleReader()
    spec, _ = spec_controller(files={"mine.yaml": MINE}, texts=FILES, reader=reader)
    assert isinstance(spec.examples("mine.yaml"), ExamplesRead)
    assert reader.languages == ["python"] * 6
```

In `test_standard_handed.py:73-75` pass `"pascal"` as the second argument of `imports` and `comments`.

- [ ] **Step 2: Run them to see them fail**

Run: `uv run pytest tests/modules/rules/application/test_language_handed.py tests/modules/spec/application/test_language.py tests/modules/spec/application/test_examples.py tests/modules/rules/application/test_standard_handed.py -q`
Expected: FAIL, `AttributeError: 'FakeSourceTree' object has no attribute 'languages'` and `TypeError: ... unexpected keyword argument 'name'`.

- [ ] **Step 3: Implement**

- `CheckedLanguage`: the two fields; docstring adds "name, how a profile names the language; predefined, the names it binds without an import, which the reader is handed (spec fills both)".
- `ArchitectureService._named`: `checked=replace(language.checked, standard_modules=standard, name=language.name, predefined=bound)`.
- `ArchitectureService.imports/comments(text, language)` pass `language` to the reader; `_reads` passes `architecture.language.name`.
- `PublishingService.examples(profile)`: `language = self._architectures.load(profile).language.name`, passed to both calls.
- Every service call of `read`/`parsed` adds `language=<the CheckedLanguage>.name, predefined=<the CheckedLanguage>.predefined`; `SourceReadService` passes `language=language` and no `predefined`.
- `FsSourceTree.read/parsed` take both keywords and read neither (docstring: "it reads one language, and knows the names it binds from the interpreter").
- The fakes record as their Interfaces say.

- [ ] **Step 4: Run the tests and the seam guard**

Run: `uv run pytest tests/modules/rules/application tests/modules/spec/application tests/architecture/test_language_seam.py -q`
Expected: PASS.

- [ ] **Step 5: Changelog**

`CHANGELOG.md` `## [Unreleased]`, new `### Added` with: "- The reader of a profile's language is handed the language's name and the names it binds without an import (from its data file's `standard.builtins`, or the interpreter), so that a language whose reader cannot ask its own runtime reads them too. Python's reader reads its own, and nothing it finds changes."

- [ ] **Step 6: Gate, then commit**

Run the Gate. Expected as stated there.

```bash
git add -A xarch tests CHANGELOG.md
git commit -m "$(cat <<'EOF'
Every service that reads the app's code, and spec when it reads a profile's examples, hands the reader the profile's language by name and the names it binds without an import (CheckedLanguage.name and CheckedLanguage.predefined, which spec fills beside the standard modules), so that a reader per language can be chosen and a reader that cannot ask its own runtime knows them; the Python reader reads neither and finds what it found before.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 2: A read cache both readers share, keyed by language

Spec A5 (the shared part; the settings digest comes in Task 13).

**Files:**
- Create: `xarch/modules/rules/adapters/read_cache.py`
- Modify: `xarch/modules/rules/adapters/fs_source_tree.py:207-294` (`LANGUAGE`, `_store`, `_kept`, `_keep`, `version` delegate)
- Test: `tests/modules/rules/adapters/test_read_cache.py`; `tests/modules/rules/adapters/test_fs_source_tree_cache.py` stays unchanged and green

**Interfaces:**
- Produces (module functions, `read_cache.py`):
  - `store_of(cache: Path | None, code: Path | None, language: str, root: Path, handed: tuple) -> Path | None`: `cache / f"{sha256(repr((language, str(root), handed)))[:32]}.pickle"`, None when cache or code is None.
  - `code_digest(fs: FileSystem, code: Path | None, pattern: str, more: tuple[str, ...] = ()) -> str`: the digest `FsSourceTree.version` computes today over `fs.files(code, pattern)`, then each of `more` with a `\0` after it.
  - `kept(fs: FileSystem, store: Path | None, version: str) -> dict`: what the store keeps when its version is `version`, `{}` otherwise or on any error.
  - `keep(fs: FileSystem, store: Path, version: str, files: dict) -> None`: written with `fs.replace_bytes`, an `OSError` swallowed.
- Produces: `FsSourceTree.LANGUAGE = "python"`; `FsSourceTree.version()` keeps its signature and returns `code_digest(self._fs, self._code, "*.py")`, computed once.

- [ ] **Step 1: Write the failing test** `tests/modules/rules/adapters/test_read_cache.py` (real `FileSystem`, `tmp_path`):

```python
def test_a_store_is_named_by_the_language_so_two_readers_never_share_one(tmp_path):
    one = store_of(tmp_path / "c", tmp_path / "code", "python", tmp_path / "app", ())
    other = store_of(tmp_path / "c", tmp_path / "code", "pascal", tmp_path / "app", ())
    assert one != other and one.parent == other.parent == tmp_path / "c"

def test_no_cache_folder_or_no_code_keeps_nothing(tmp_path):
    assert (store_of(None, tmp_path, "python", tmp_path, ()), store_of(tmp_path, None, "python", tmp_path, ())) == (None, None)

def test_what_is_kept_is_read_back_by_the_same_version_only(tmp_path):
    store = tmp_path / "s.pickle"
    keep(FileSystem(), store, "v1", {("a.py",): 1})
    assert (kept(FileSystem(), store, "v1"), kept(FileSystem(), store, "v2"), kept(FileSystem(), None, "v1")) == (
        {("a.py",): 1}, {}, {})

def test_a_store_that_cannot_be_read_is_empty_and_one_that_cannot_be_written_is_not_written(tmp_path):
    (tmp_path / "s.pickle").write_bytes(b"not kept")
    (tmp_path / "taken").write_text("a file")
    keep(FileSystem(), tmp_path / "taken" / "s.pickle", "v", {})
    assert kept(FileSystem(), tmp_path / "s.pickle", "v") == {}

def test_the_digest_of_the_code_changes_with_a_file_and_with_what_is_added(tmp_path):
    (tmp_path / "r.py").write_text("A = 1\n")
    first = code_digest(FileSystem(), tmp_path, "*.py")
    assert code_digest(FileSystem(), tmp_path, "*.py", ("tree-sitter 0.27",)) != first
    (tmp_path / "r.py").write_text("A = 2\n")
    assert code_digest(FileSystem(), tmp_path, "*.py") != first
```

- [ ] **Step 2: Run it to see it fail**

Run: `uv run pytest tests/modules/rules/adapters/test_read_cache.py -q`
Expected: FAIL, `ModuleNotFoundError: No module named 'xarch.modules.rules.adapters.read_cache'`.

- [ ] **Step 3: Implement `read_cache.py` and make `FsSourceTree` call it** (its `_store`, `_kept`, `_keep` become calls of these with `self.LANGUAGE`; the `"*.py"` literal stays in `fs_source_tree.py`).

- [ ] **Step 4: Run the cache tests and the seam guard**

Run: `uv run pytest tests/modules/rules/adapters/test_read_cache.py tests/modules/rules/adapters/test_fs_source_tree_cache.py tests/architecture/test_language_seam.py -q`
Expected: PASS.

- [ ] **Step 5: Gate, then commit**

```bash
git add xarch/modules/rules/adapters tests/modules/rules/adapters/test_read_cache.py
git commit -m "$(cat <<'EOF'
The reader's cache of what it read is a module of its own beside the readers (rules/adapters/read_cache.py), its entries named by the reader's language as well as by the root and how it reads, so that a second reader can keep what it reads in the same folder without ever reading back the Python reader's entries; what the Python reader keeps and when it reads a file afresh are unchanged.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 3: A reader per language, chosen by the language the profile names

Spec A1, §7 (dispatcher, `ReaderUnavailable`, the seam test that every language has a reader).

**Files:**
- Modify: `xarch/modules/rules/domain/errors.py` (new `ReaderUnavailable`)
- Create: `xarch/modules/rules/adapters/source_trees.py`
- Modify: `xarch/bootstrap/wiring.py:69-73,97-135,180-195`
- Modify: `tests/architecture/test_language_seam.py` (new test)
- Test: `tests/modules/rules/adapters/test_source_trees.py`

**Interfaces:**
- Consumes: Task 1's port signatures; `FsSourceTree.LANGUAGE`.
- Produces: `class ReaderUnavailable(DomainError)`, `__init__(self, language: str, hint: str)`, message `f"the profile's language, {language}, {hint}"`, attributes `language`, `hint`.
- Produces: `class SourceTrees` (implements `SourceTree`), `__init__(self, fs: FileSystem, readers: Mapping[str, SourceTree])`. `absent`, `paths`, `existing`, `text`, `resolved` answer through `fs` (same bodies as `FsSourceTree`'s); `read`/`parsed` go to `readers[language]`, an unknown one raising `ReaderUnavailable(language, f"has no reader: xarch reads {', '.join(sorted(readers))}")`.
- Produces (wiring): `READERS = (FsSourceTree,)` (each class has `LANGUAGE`), `_trees(fs: FileSystem, cache: Path | None) -> SourceTrees` building `{reader.LANGUAGE: reader(fs, cache, CODE) for reader in READERS}`; `_build_reader`, `_build_spec`, `_build_rules` take a `SourceTree`; `_build_architectures` uses `_trees(fs, None)`; `build_controllers` uses `_trees(fs, _cache(environment))`. `READER` is removed; the new docstring names no language.

- [ ] **Step 1: Write the failing tests**

`tests/modules/rules/adapters/test_source_trees.py` (unit; a local stand-in reader, no import from `tests/fakes`):

```python
class Named:
    """A reader of one language that answers with a file named for it."""
    def __init__(self, language: str): self.language = language
    def read(self, root, paths, *args, **kwargs): return [SourceFile(self.language, path, ()) for path in paths]
    def parsed(self, text, standard, **kwargs): return SourceFile(self.language, (), ())

def trees() -> SourceTrees:
    return SourceTrees(FileSystem(), {"python": Named("python"), "pascal": Named("pascal")})

@pytest.mark.parametrize("language, name", [pytest.param("pascal", "pascal", id="one language"),
                                            pytest.param("python", "python", id="the other")])
def test_a_read_and_a_parse_go_to_the_reader_of_the_language_named(tmp_path, language, name):
    found = trees().read(tmp_path, [("a.x",)], standard=frozenset(), private="", special="", language=language)
    parsed = trees().parsed("", frozenset(), private="", special="", language=language)
    assert [f.name for f in found] + [parsed.name] == [name, name]

def test_a_language_with_no_reader_is_refused_naming_those_xarch_reads(tmp_path):
    with pytest.raises(ReaderUnavailable, match=r"^the profile's language, cobol, has no reader: xarch reads pascal, python$"):
        trees().read(tmp_path, [], standard=frozenset(), private="", special="", language="cobol")

def test_the_files_below_a_root_are_listed_whatever_the_language(tmp_path):
    (tmp_path / "a.x").write_text("")
    assert (trees().paths(tmp_path, (".x",)), trees().absent([tmp_path, tmp_path / "no"])) == ([("a.x",)], [tmp_path / "no"])
```

In `tests/architecture/test_language_seam.py` add:

```python
def test_every_language_xarch_ships_names_a_reader():
    assert LANGUAGES and {path.stem for path in LANGUAGES} <= {reader.LANGUAGE for reader in wiring.READERS}
```

(with `from xarch.bootstrap import wiring`).

- [ ] **Step 2: Run them to see them fail**

Run: `uv run pytest tests/modules/rules/adapters/test_source_trees.py tests/architecture/test_language_seam.py -q`
Expected: FAIL, `ModuleNotFoundError: ... source_trees` and `AttributeError: module 'xarch.bootstrap.wiring' has no attribute 'READERS'`.

- [ ] **Step 3: Implement** `ReaderUnavailable`, `SourceTrees`, and the wiring as the Interfaces say.

- [ ] **Step 4: Run the tests, the wired suite and the seam guard**

Run: `uv run pytest tests/modules/rules/adapters/test_source_trees.py tests/bootstrap tests/architecture -q`
Expected: PASS.

- [ ] **Step 5: Gate, then commit**

```bash
git add xarch tests
git commit -m "$(cat <<'EOF'
Wiring builds a reader per language (READERS, each reader naming the language it reads in its own class), and a language-free SourceTrees hands each read and parse to the reader of the language the profile names, so that a second language needs only its reader in that tuple; a profile whose language has no reader is refused with ReaderUnavailable, which says which languages xarch reads, and the language seam test fails when a language's data file ships without a reader.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 4: A relative import of a whole module, and a test form's title and body counted from the end

Spec B1, F1.

**Files:**
- Modify: `xarch/kernel/logic/source.py:12`
- Modify: `xarch/modules/spec/application/logic/profile_checks.py:527-542,776-777`
- Modify: `xarch/profile_values/testing.py:30-36` (`Place` docstring)
- Test: `tests/kernel/logic/test_source.py`, `tests/modules/spec/application/logic/test_profile_parsing_tests.py:211-213`

**Interfaces:**
- Produces: `_place(value, where, problems, language, signed: bool = False) -> Place | None` in `profile_checks.py`: with `signed`, a whole number below 0 is a position too (`True`/`False` still are not). `_call_form` passes `signed=True` for `title` and `body`; table forms keep `signed=False`.
- Produces: `Place.position` may be negative for a test form's title and body, `-1` being the last argument.

- [ ] **Step 1: Write the failing tests**

`tests/kernel/logic/test_source.py`, two rows in the existing table:

```python
pytest.param(Import(1, ("x",), None, relative=True), FOLDER, [(("modules", "docs", "domain", "x"), None)],
             id="a relative import that takes the module whole, from its own folder"),
pytest.param(Import(1, ("contract",), None, relative=True, up=1), FOLDER, [(("modules", "docs", "contract"), None)],
             id="a relative import that takes the module whole, one folder up"),
```

`tests/modules/spec/application/logic/test_profile_parsing_tests.py`: the row `id="a bad title place"` (line 211) writes `{"position": True}` instead of `-1`, expected text unchanged; add:

```python
def test_a_call_form_counts_a_negative_position_from_the_end():
    framework = parsed(declaring([CALL_FORM | {"body": {"position": -1}}]), languages=BRACED).framework
    assert framework.declared == (DeclaredForm(call=(("it",),), title=Place(0), body=Place(-1)),)
```

`tests/modules/spec/application/logic/test_testing.py:527` (a table's negative `rows` position refused) stays as it is.

- [ ] **Step 2: Run them to see them fail**

Run: `uv run pytest tests/kernel/logic/test_source.py tests/modules/spec/application/logic/test_profile_parsing_tests.py -q`
Expected: FAIL: the two new rows give `[]`; the negative body is refused with `must be {position: <n>, keyword: <name>} ...`.

- [ ] **Step 3: Implement**: `if imp.relative:` at `source.py:12`; `signed` as the Interfaces say.

- [ ] **Step 4: Run the tests and the seam guard**

Run: `uv run pytest tests/kernel tests/modules/spec tests/architecture/test_language_seam.py -q`
Expected: PASS.

- [ ] **Step 5: README and changelog**

README, after the sentence ending "...holds the test's `title` and its `body`" (line 316): "A call form's `title` and `body` may be counted from the end with a negative `position` (`-1`, the last argument), for a framework whose options sit between the title and the body; a table form's positions count from 0 only." CHANGELOG `Added`: "- A test form's `title` and `body` take a negative `position`, counted from the end (`body: {position: -1}`)." and a new `### Fixed`: "- A relative import that takes a module whole (`names` none) is read from the importing file's folder, as one that takes names is; no reader of Python writes one, so no Python finding changes."

- [ ] **Step 6: Gate, then commit**

```bash
git add xarch tests README.md CHANGELOG.md
git commit -m "$(cat <<'EOF'
A relative import that takes its module whole is followed from the importing file's folder, as one that takes names already was (no Python import is written so, so nothing a Python profile finds changes), and a call form of testing.declared may place its title and its body by a negative position counted from the end, so that a framework that writes options between them (test(name, options, fn)) declares its body as the last argument; a table form still counts from 0 only.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 5: `importing` may write the file's path, `{path}`

Spec B5.

**Files:**
- Modify: `xarch/modules/spec/application/logic/language_file.py:56-57,129,209`
- Modify: `xarch/modules/rules/application/logic/written.py:18,75-98`
- Modify: `xarch/profile_values/language.py:147-149` (docstring of `importing`)
- Test: `tests/modules/spec/application/logic/test_language_file.py:121-124`, `tests/modules/rules/application/logic/test_written.py`

**Interfaces:**
- Produces: `_IMPORTING` accepts one line holding `{name}` and one of `{dotted}` and `{path}`; its problem reads `importing: must be a line holding {name} and one of {dotted} and {path}`.
- Produces: `_tokens_filled(text: str, language: CheckedLanguage, path: str = "") -> str`, `path` being the example file's own path below the app, tokens filled, written with `/`. `{path}` is the importing file's relative path to the file `%import <dotted> <name>%` names: the dotted name split at `.`, its first step (the app) dropped, `./` when the target lies in the file's own folder or below it, else one `../` per folder climbed, then the target's remaining steps joined by `/`, then `language.extension`. Every template is filled with the one-pass `_fill`, never `str.format`. `_filled` passes each pair's filled path.

- [ ] **Step 1: Write the failing tests**

`test_written.py`, beside the table at lines 116-127:

```python
TS = 'import { {name} } from "{path}";'

@pytest.mark.parametrize("path, text, importing, written_out", [
    pytest.param("documents/use%extension%", "%import app.documents.rules trim%\n", TS,
                 'import { trim } from "./rules.ts";\n', id="a file of its own folder"),
    pytest.param("web/routes/x%extension%", "%import app.documents.rules trim%\n", TS,
                 'import { trim } from "../../documents/rules.ts";\n', id="a file two folders up and across"),
    pytest.param("x%extension%", "%import app.documents.rules trim%\n", TS,
                 'import { trim } from "./documents/rules.ts";\n', id="a file below its own folder"),
    pytest.param("documents/use%extension%", "%import app.documents.rules trim%\n", "from {dotted} import {name}",
                 "from app.documents.rules import trim\n", id="the dotted form is written as before"),
])
def test_the_import_token_writes_the_path_from_the_example_s_own_file(path, text, importing, written_out):
    language = CheckedLanguage(extensions=(".ts",), importing=importing)
    rule = Rule("no-todo", Scope(), ("comment",), MAY_NOT, EXISTING, SAID)
    (shown,) = written_own((OwnCheck(rule, ((path, text),), ()),), language).values()
    assert shown.flagged[0][1] == written_out
```

`test_language_file.py`: the two rows at 121-123 expect `importing: must be a line holding {name} and one of {dotted} and {path}`; add a row `{"importing": 'import { {name} } from "{path}";'}` that loads with `checked.importing` equal to it, and one `{"importing": "import {path}"}` refused with the new text.

- [ ] **Step 2: Run them to see them fail**

Run: `uv run pytest tests/modules/rules/application/logic/test_written.py tests/modules/spec/application/logic/test_language_file.py -q`
Expected: FAIL: `KeyError`/`ValueError` from `str.format` on the literal braces, and the old problem text.

- [ ] **Step 3: Implement** as the Interfaces say.

- [ ] **Step 4: Run the tests and the seam guard**

Run: `uv run pytest tests/modules/rules tests/modules/spec tests/architecture/test_language_seam.py -q`
Expected: PASS.

- [ ] **Step 5: README and changelog**

README, in the `language` paragraph where `worked` is described (line 290): "`importing` is how a file imports a name from another file of the app, `{name}` with `{dotted}` (the file's dotted path, `from {dotted} import {name}` for Python) or `{path}` (the file's path from the importing file, `./` or `../` first and the language's first ending last)." CHANGELOG `Added`: "- A language's `importing` may write `{path}`, the imported file's path from the importing one, instead of `{dotted}`; its other text is kept as written, braces included."

- [ ] **Step 6: Gate, then commit**

```bash
git add xarch tests README.md CHANGELOG.md
git commit -m "$(cat <<'EOF'
A language's data file may write importing with {path}, the imported file's path from the example file that imports it (./ or ../ steps, the file's steps, the language's first ending), instead of {dotted}, and every template is filled in one pass, so that a template holding literal braces (import { {name} } from "{path}";) is written as it is; Python's from {dotted} import {name} reads as before.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 6: The docs name a quoted file of another shipped language by that language

Spec D5, the logic part (the `.ts` line of `file_types.yaml` is dropped in Task 7, when `typescript.yaml` exists).

**Files:**
- Modify: `xarch/modules/spec/application/logic/file_types.py`
- Modify: `xarch/modules/spec/application/services/architecture.py:89-100,175-179`
- Test: `tests/modules/spec/application/logic/test_file_types.py`

**Interfaces:**
- Produces: `with_languages(types: Mapping[str, FileType], languages: Mapping[str, Language], app: str) -> dict[str, FileType]`: `types`, then for each language whose `name` is not `app`, each of its `checked.extensions` as `FileType(language.name, language.checked.comment)`, a language's ending taking the place of the data file's.
- Produces: `ArchitectureService._file_types(app: str) -> dict[str, FileType]`, the data file read once as now; `docs()` passes `architecture.language.name`.

- [ ] **Step 1: Write the failing test**

```python
PY = Language("python", CheckedLanguage(extensions=(".py",), comments=(CommentForm(LINE, "#"),)))
TS = Language("typescript", CheckedLanguage(extensions=(".ts", ".tsx"), comments=(CommentForm(LINE, "//"),)))

@pytest.mark.parametrize("app, found", [
    pytest.param("python", {".sql": FileType(comment="--"), ".ts": FileType("typescript", "//"),
                            ".tsx": FileType("typescript", "//")}, id="the other language's endings, by its name"),
    pytest.param("typescript", {".sql": FileType(comment="--"), ".py": FileType("python", "#")},
                 id="never the app's own"),
])
def test_the_endings_of_each_shipped_language_but_the_app_s_are_named_by_that_language(app, found):
    assert with_languages({".sql": FileType(comment="--")}, {"python": PY, "typescript": TS}, app) == found

def test_a_language_s_ending_takes_the_place_of_the_data_file_s():
    assert with_languages({".ts": FileType("old", "#")}, {"typescript": TS}, "python")[".ts"] == FileType("typescript", "//")
```

- [ ] **Step 2: Run it to see it fail**

Run: `uv run pytest tests/modules/spec/application/logic/test_file_types.py -q`
Expected: FAIL, `ImportError: cannot import name 'with_languages'`.

- [ ] **Step 3: Implement** as the Interfaces say.

- [ ] **Step 4: Run the spec suite, the docs wired tests and the seam guard**

Run: `uv run pytest tests/modules/spec tests/bootstrap/test_docs.py tests/bootstrap/test_docs_templates.py tests/architecture/test_language_seam.py -q`
Expected: PASS (only Python ships, so no output changes).

- [ ] **Step 5: Gate, then commit**

```bash
git add xarch tests
git commit -m "$(cat <<'EOF'
The docs name a quoted file of another language xarch ships by that language, fenced with its name and its header written after its first comment marker, as its own data file gives them, ahead of what file_types.yaml says of the same ending; with Python the only language shipped, no generated page changes.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 7: TypeScript is a language xarch ships: its data file, the extra, and the reader's shell

Spec §5.1, §7 (extra, missing-extra message, packaging, xarch's own profile), §4.1, E1, E2, E3, E8, D5 (the yaml line), D6, and the `file`, `file.lines`, `syntax`, `comment`, `comment.doc` facts.

**Files:**
- Create: `xarch/architectures/presets/language/typescript.yaml`
- Create: `xarch/modules/rules/adapters/tree_sitter_source_tree.py`
- Modify: `xarch/bootstrap/wiring.py` (`READERS = (FsSourceTree, TreeSitterSourceTree)`)
- Modify: `pyproject.toml`, `uv.lock`, `architecture.yaml:111`
- Modify: `xarch/architectures/presets/format/file_types.yaml:9` (drop `.ts`), `tests/modules/spec/application/logic/test_file_types.py:13-18`
- Modify: `xarch/modules/rules/application/logic/where.py:108`
- Modify: `tests/architecture/test_language_seam.py:68-74,125-168,224-237,296-302,479-493`
- Create: `tests/modules/rules/adapters/ts_files.py`, `test_tree_sitter_source_tree.py`, `test_tree_sitter_source_tree_comments.py`, `tests/bootstrap/test_typescript_language.py`

**Interfaces:**
- Consumes: Tasks 1-6.
- Produces: `class TreeSitterSourceTree` with `LANGUAGE = "typescript"`, `__init__(self, fs: FileSystem, cache: Path | None = None, code: Path | None = None, grammars: Callable[[], tuple[Any, Any]] = _grammars)`, the `SourceTree` methods with Task 1's signatures, and `version(self) -> str` = `code_digest(fs, code, "*.py", (f"tree-sitter {metadata.version('tree-sitter')}", f"tree-sitter-typescript {metadata.version('tree-sitter-typescript')}"))`. `_grammars()` imports `tree_sitter` and `tree_sitter_typescript` inside its body and returns `(Parser(Language(language_typescript())), Parser(Language(language_tsx())))`; it is called at the first `read`/`parsed`, and an `ImportError` becomes `ReaderUnavailable("typescript", MISSING)` with `MISSING = "needs its reader, which is not installed: install xarch with the extra, `uv tool install 'xarch[typescript]'` or `pip install 'xarch[typescript]'`"`. `.tsx` files use the second parser, `.ts`/`.mts`/`.cts` the first.
- Produces: an error is `Unparsable(line, message)` at the first `ERROR` or `MISSING` node in document order, line from 1; message `unexpected "<text of the ERROR node's first leaf>"` or `missing "<the MISSING node's type>"`. A file that is not UTF-8 or cannot be read gives the Python reader's two messages, `unreadable=True`. A leading byte-order mark is dropped before parsing. Columns are characters. Every walk of the tree is iterative (a cursor or an explicit stack). `read` keeps what it read through `read_cache` exactly as `FsSourceTree.read` does, its `handed` key holding `predefined` as well as what the Python reader's holds.
- Produces (helper `tests/modules/rules/adapters/ts_files.py`): `DATA` (typescript.yaml as a dict), `STANDARD = frozenset(DATA["standard"]["modules"])`, `PREDEFINED = frozenset(DATA["standard"]["builtins"])`, `IMMUTABLE = (RecordMark(fields="readonly"), RecordMark(type=("globalThis", "Readonly")))`, `INTERFACE = (InterfaceMark(keyword="interface"),)`, `read_ts(project: Path, files: dict[str, str | bytes], path: str, root: str = "src", **more) -> SourceFile` (writes every file below `project`, reads `path`, given below `root`, with the handed values above and `language="typescript"`; `more` passes `declared`, `tables`, `globals`), `parsed_ts(text: str) -> SourceFile`.
- Produces: `typescript.yaml` exactly as spec §5.1 but its `supplies` holds only `file: exact`, `file.lines: exact`, `syntax: {partial: ...}` (spec's text), `comment: exact`, `comment.doc: exact`; Tasks 8-14 add the rest. Its header comment follows `python.yaml`'s, one paragraph per key, and says what the reader adds (the project settings it reads, `index` files, `node:` normalisation, interfaces of fields only, `Reflect.get`).

- [ ] **Step 1: Add the data file and the dependency, and watch the guard fail**

Write `typescript.yaml` (as the Interfaces say). In `pyproject.toml` add `[project.optional-dependencies] typescript = ["tree-sitter>=0.27", "tree-sitter-typescript>=0.23"]` and the same two to `[dependency-groups] dev`. Run `uv lock && uv sync`.

If `uv lock` finds no `tree-sitter>=0.27`, stop and report it to the user (the spec's probe ran on 0.25.2); do not lower the floor on your own.

Run: `uv run pytest tests/architecture/test_language_seam.py -q`
Expected: FAIL in exactly these ways: `test_every_language_xarch_ships_names_a_reader` (no reader of typescript); `KeyError: 'private'` in `ticked_pattern`; the words `index` and `interface` reported in many files and in `keys.yaml`; `('modules/rules/application/logic/where.py', '//')`; `('modules/rules/domain/parsed.py', 'import')`; `('file_types.yaml', '.ts')` and `typescript`. Anything else found is a leak to fix in the file named, not to exempt.

- [ ] **Step 2: Write the failing reader tests**

`test_tree_sitter_source_tree.py`:

```python
def test_a_file_that_parses_holds_no_error_and_counts_its_lines(tmp_path):
    assert (read_ts(tmp_path, {"src/a.ts": "const a = 1;\nexport {};"}, "a.ts").error,
            read_ts(tmp_path, {"src/a.ts": "const a = 1;\nexport {};"}, "a.ts").lines) == (None, 2)

@pytest.mark.parametrize("text", ["const x = 1 +;\n", "function f( {\n"])
def test_a_file_that_does_not_parse_says_where_and_what_was_found(tmp_path, text):
    error = read_ts(tmp_path, {"src/a.ts": text}, "a.ts").error
    assert error.line == 1 and re.fullmatch(r'(unexpected|missing) "[^"\n]+"', error.message)

def test_a_file_that_is_not_utf8_holds_why_as_an_unreadable_error(tmp_path):  # Review Focus 2
    assert read_ts(tmp_path, {"src/a.ts": b"const a = '\xff';\n"}, "a.ts").error == Unparsable(
        0, "not UTF-8 text (byte 0xff at offset 11 cannot be decoded)", unreadable=True)

def test_the_grammar_follows_the_file_s_ending(tmp_path):  # Review Focus 4
    files = {"src/a.ts": "const n = <number>x;\n", "src/b.tsx": "const n = <number>x;\n",
             "src/c.tsx": "const e = <Foo bar={1} />;\n"}
    assert [read_ts(tmp_path, files, name).error is None for name in ("a.ts", "b.tsx", "c.tsx")] == [True, False, True]

def test_a_deep_expression_is_read_without_recursion(tmp_path):  # Review Focus 3
    files = {"src/a.ts": "const x = " + " + ".join(["1"] * 5000) + ";\n", "src/b.ts": "const y = " + "(" * 1000 + "1" + ")" * 1000 + ";\n"}
    assert [read_ts(tmp_path, files, name).error for name in ("a.ts", "b.ts")] == [None, None]

def test_a_shebang_line_is_neither_an_error_nor_a_comment(tmp_path):
    read = read_ts(tmp_path, {"src/a.ts": "#!/usr/bin/env node\nconst a = 1;\n"}, "a.ts")
    assert (read.error, read.comments) == (None, ())

def test_without_its_extra_the_reader_says_how_to_install_it(tmp_path):
    def missing(): raise ImportError("No module named 'tree_sitter'")
    tree = TreeSitterSourceTree(FileSystem(), grammars=missing)
    with pytest.raises(ReaderUnavailable) as caught:
        tree.parsed("", frozenset(), private="", special="", language="typescript")
    assert str(caught.value) == ("the profile's language, typescript, needs its reader, which is not installed: install "
                                 "xarch with the extra, `uv tool install 'xarch[typescript]'` or `pip install 'xarch[typescript]'`")

def test_listing_a_folder_needs_no_parser(tmp_path):
    (tmp_path / "a.ts").write_text("")
    (tmp_path / "b.js").write_text("")
    def missing(): raise ImportError("x")
    assert TreeSitterSourceTree(FileSystem(), grammars=missing).paths(tmp_path, (".ts", ".tsx", ".mts", ".cts")) == [("a.ts",)]
```

`test_tree_sitter_source_tree_comments.py` (one table, `plain_tables`):

```python
@pytest.mark.parametrize("text, comments", [
    pytest.param("const a = 1; // note\n", (Comment(1, "// note", 13, 20, 0, "//", False),), id="a line comment"),
    pytest.param("/* a\n b */\nx;\n", (Comment(1, "/* a\n b */", 0, 5, 2, "/*", False),), id="a block over two lines"),
    pytest.param("/** Doc. */\nfunction f() {}\n", (Comment(1, "/** Doc. */", 0, 11, 0, "/**", True),), id="a doc comment"),
    pytest.param("/**/\n", (Comment(1, "/**/", 0, 4, 0, "/*", False),), id="an empty block is no doc comment"),
    pytest.param("const s = `// not one`;\nconst t = \"/* nor */\";\n", (), id="text in a template or a string is none"),
])
def test_each_comment_is_read_with_its_marker_and_where_it_lies(tmp_path, text, comments):
    assert read_ts(tmp_path, {"src/a.ts": text}, "a.ts").comments == comments

@pytest.mark.parametrize("text, comment", [  # Review Focus 1
    pytest.param('const s = "é"; // x\n', Comment(1, "// x", 15, 19, 0, "//", False), id="characters, not bytes"),
    pytest.param("x;\r\n// a\r\n", Comment(2, "// a", 0, 4, 0, "//", False), id="CRLF line endings"),
    pytest.param("﻿const a = 1; // x\n", Comment(1, "// x", 13, 17, 0, "//", False), id="a byte-order mark"),
])
def test_columns_are_characters_and_lines_are_the_editor_s(tmp_path, text, comment):
    assert read_ts(tmp_path, {"src/a.ts": text.encode("utf-8")}, "a.ts").comments == (comment,)

def test_a_text_in_no_file_is_read_for_its_comments():
    assert [c.span for c in parsed_ts("// a\n").comments] == [CommentSpan(1, 0, 4)]
```

`tests/bootstrap/test_typescript_language.py` (wired):

```python
def test_typescript_is_a_language_a_profile_may_name(tmp_path):
    (tmp_path / "p.yaml").write_text("name: p\nlanguage: typescript\nparts:\n  core/: {role: the rules}\n")
    view = build_controllers().spec.profile(str(tmp_path / "p.yaml"))
    assert (view.language.name, view.language.extensions, view.language.member) == (
        "typescript", (".ts", ".tsx", ".mts", ".cts"), "#")

def test_a_profile_that_names_no_language_is_read_as_python(tmp_path):
    (tmp_path / "p.yaml").write_text("name: p\nparts:\n  core/: {role: the rules}\n")
    assert build_controllers().spec.profile(str(tmp_path / "p.yaml")).language.name == "python"
```

(`spec.profile` answers `ProfileView | ProfileRefused`; each test first asserts `isinstance(view, ProfileView)`.)

- [ ] **Step 3: Run them to see them fail**

Run: `uv run pytest tests/modules/rules/adapters/test_tree_sitter_source_tree.py tests/modules/rules/adapters/test_tree_sitter_source_tree_comments.py tests/bootstrap/test_typescript_language.py -q`
Expected: FAIL, `ModuleNotFoundError: ... tree_sitter_source_tree`.

- [ ] **Step 4: Implement the shell, wiring and xarch's own profile**

The adapter as the Interfaces say, its module docstring specifying the facts it supplies so far. `wiring.READERS = (FsSourceTree, TreeSitterSourceTree)`. `architecture.yaml:111`: `libraries: [ast, tokenize, tree_sitter, tree_sitter_typescript]` (not under `reserved`, spec §7).

- [ ] **Step 5: Fix the guard and what it finds**

In `test_language_seam.py`:
- `READING_SOURCE` adds `"tree_sitter", "tree_sitter_typescript"`; `READERS` adds `"modules/rules/adapters/tree_sitter_source_tree.py": ({"tree_sitter", "tree_sitter_typescript"}, "the seam: the SourceTree adapter of TypeScript, the only file that imports its grammar")`; `SEAM` adds the same path.
- `FORMAT_WORDS: dict[str, str] = {"interface": "the fact class.interface, the port's parameter and the format's word for a port: a word of the format, not one language's keyword", "index": "xarch's prose (a problem names an entry by its index from 0); the ending pattern still finds a file that stands for a folder"}` beside `IDENTIFIER_FREE`; `language_words` removes them from the words and the identifier names. New helper `given_words(language: Path) -> set[str]` (the stems, steps and keywords before that removal) and test `test_every_format_word_is_one_some_language_gives`: `assert sorted(set(FORMAT_WORDS) - set().union(*(given_words(language) for language in LANGUAGES))) == []`.
- `ticked_pattern`: the `private` alternative only when the data file gives `private`, and the `importing` alternative only when it gives `importing`, `(?!)` otherwise.
- `test_the_guard_reads_the_words_of_a_test_only_language`: the brace row expects `{"Brace", "globalThis", "node:module", "createRequire"}`.
- New test: `test_the_guard_reads_a_language_that_gives_no_private_prefix_and_no_importing(tmp_path)`: `engine.py` holding `'"""A name `_x` and `// note`."""\n'`, `ticked_leaks(tmp_path, ("engine.py",), ticked_pattern(brace))` finds `["//"]`.
- `EXEMPT` adds `("modules/rules/domain/parsed.py", "import")` with the reason of the `"from"` entry.

Then: `where.py:108` writes the folder as `"/".join((tests, *(step for step in folder if step))) + "/"` (same text for every input, no `"//"` literal); `file_types.yaml` drops the `.ts` line, and `test_file_types.py:16` drops `".ts": FileType("typescript", "//")`.

- [ ] **Step 6: Run the new tests, the seam guard and the docs tests**

Run: `uv run pytest tests/modules/rules/adapters tests/bootstrap/test_typescript_language.py tests/architecture tests/modules/spec/application/logic/test_file_types.py tests/bootstrap/test_docs.py -q`
Expected: PASS.

- [ ] **Step 7: README and changelog**

README Install block adds the line `uv tool install 'xarch[typescript] @ git+https://github.com/paulomtts/xarch'   # with the TypeScript reader`; README line 268 becomes "`language` names the language of the app: `python`, the default, or `typescript`, whose reader comes with the extra `xarch[typescript]` (without it, a TypeScript profile is refused with the command that installs it)." CHANGELOG `Added`: "- `language: typescript`: a reader of `.ts`, `.tsx`, `.mts` and `.cts` files built on tree-sitter, installed with the extra `xarch[typescript]`; without the extra a TypeScript profile is refused, saying how to install it." and a new `### Changed`: "- `file_types.yaml` no longer lists `.ts`: TypeScript's own data file names it, so the docs of a Python app still fence a quoted `.ts` file as `typescript`."

- [ ] **Step 8: Gate, then commit**

```bash
git add -A xarch tests pyproject.toml uv.lock architecture.yaml README.md CHANGELOG.md
git commit -m "$(cat <<'EOF'
TypeScript is a language xarch ships: its data file (presets/language/typescript.yaml), a reader built on tree-sitter behind the optional extra xarch[typescript] (rules/adapters/tree_sitter_source_tree.py, which alone imports the grammar, lazily, and which refuses a TypeScript profile with the install command when the extra is missing), and so far the facts file, file.lines, syntax (partial) and comment; the language seam guard holds xarch's source to TypeScript's words too, with interface and index kept as words of the format, file_types.yaml leaves .ts to TypeScript's own file, and where.py no longer writes a comment marker of the new language.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 8: The reader's module names and imports

Spec §4.2 (without project settings, Task 13), B3, B4, B6, B7, C3, the `import.*` rows of §4.5, and the masking check of §3.7.

**Files:**
- Modify: `xarch/modules/rules/adapters/tree_sitter_source_tree.py`, `xarch/architectures/presets/language/typescript.yaml` (`supplies`: `import`, `import.relative`, `import.standard`, `import.type_only` partial with the spec's text, `import.aliases`, `import.resolved`, `import.mentioned`)
- Test: `tests/modules/rules/adapters/test_tree_sitter_source_tree_imports.py`; `tests/modules/review/application/logic/test_masking.py` (rows)

**Interfaces:**
- Produces: the `Import` records of spec §4.2, as the rows below give them. A relative specifier is resolved on the file system in the order of §4.2 (as written; `.js`/`.jsx`/`.mjs`/`.cjs` to `.ts`/`.tsx`/`.mts`/`.cts`; `+.ts`, `+.tsx`, `+.d.ts`, `/index.ts`, `/index.tsx`), each answer noted for the cache as `_Where.exists` does. Steps are `module_steps` of the target. Path arithmetic is done on steps (`.` and `..` taken as written), never with `.resolve()`. `withheld` is always empty. A bare specifier is an outside package (settings come in Task 13), its first step `node:<name>` when `node:<name>` is in `standard`, a scope and a name joined for `@scope/pkg`, then each `/` segment a step; a `#` specifier is `unresolved=True`.

- [ ] **Step 1: Write the failing tests** (`tmp_path` holds `src/vscode/x.ts` reading, and `src/vscode/config.ts`, `src/core/manifest.ts`, `src/core/index.ts`, `src/core/view.tsx`, `src/core/types.d.ts`, `src/index.ts`, `test/core/a.test.ts`):

```python
@pytest.mark.parametrize("specifier, module, relative, up, unresolved", [
    pytest.param("./config.ts", ("config",), True, 0, False, id="a sibling as written"),
    pytest.param("../core/manifest.ts", ("core", "manifest"), True, 1, False, id="one folder up and down"),
    pytest.param("./config.js", ("config",), True, 0, False, id="NodeNext's .js names the .ts"),
    pytest.param("../core/view.jsx", ("core", "view"), True, 1, False, id=".jsx names the .tsx"),
    pytest.param("./config", ("config",), True, 0, False, id="no ending"),
    pytest.param("../core/types", ("core", "types.d"), True, 1, False, id="a declaration file"),
    pytest.param("../core", ("core",), True, 1, False, id="a folder by its index file"),
    pytest.param("../core/index.ts", ("core",), True, 1, False, id="the index file stands for its folder"),
    pytest.param("./gone.ts", ("gone",), True, 0, True, id="no file is unresolved"),
])
def test_a_relative_specifier_names_the_file_it_finds(tmp_path, specifier, module, relative, up, unresolved):
    (imported,) = read_ts(tmp_path, FILES | {"src/vscode/x.ts": f'import {{ a }} from "{specifier}";\n'}, "vscode/x.ts").imports
    assert imported == Import(1, module, ("a",), relative, up, written=specifier, unresolved=unresolved)

@pytest.mark.parametrize("file, specifier, expected", [  # Review Focus 5
    pytest.param("core/x.ts", ".", Import(1, (), ("a",), True, 0, written="."), id="this folder's index"),
    pytest.param("core/x.ts", "./", Import(1, (), ("a",), True, 0, written="./"), id="with a slash"),
    pytest.param("core/x.ts", "..", Import(1, (), ("a",), True, 1, written=".."), id="the folder above's index"),
])
def test_a_dot_specifier_names_the_folder_s_index_file(tmp_path, file, specifier, expected): ...

def test_a_test_reaches_the_app_from_the_project_folder(tmp_path):
    files = FILES | {"test/core/a.test.ts": 'import { m } from "../../src/core/manifest.ts";\n'}
    assert read_ts(tmp_path, files, "core/a.test.ts", root="test").imports == (
        Import(1, ("src", "core", "manifest"), ("m",), written="../../src/core/manifest.ts"),)

def test_an_import_above_the_project_folder_is_unresolved(tmp_path):
    (imported,) = read_ts(tmp_path, FILES | {"test/a.test.ts": 'import { x } from "../../outside/x.ts";\n'}, "a.test.ts", root="test").imports
    assert (imported.relative, imported.up, imported.unresolved, imported.module) == (True, 2, True, ("outside", "x"))

@pytest.mark.parametrize("specifier, module, standard", [
    pytest.param("vscode", ("vscode",), False, id="a package"),
    pytest.param("node:fs", ("node:fs",), True, id="a node: builtin"),
    pytest.param("fs", ("node:fs",), True, id="a bare builtin written as node:"),
    pytest.param("fs/promises", ("node:fs", "promises"), True, id="a builtin's subpath"),
    pytest.param("@scope/pkg/sub", ("@scope/pkg", "sub"), False, id="a scoped package and its subpath"),
])
def test_a_bare_specifier_is_its_package_then_its_subpath(tmp_path, specifier, module, standard): ...
    # assert imported == Import(1, module, ("a",), standard=standard, written=specifier)

@pytest.mark.parametrize("text, imports", [
    pytest.param('import x from "m";', (Import(1, ("m",), ("default",), written="m", aliases=(("default", "x"),)),), id="default"),
    pytest.param('import { a, b as c } from "m";', (Import(1, ("m",), ("a", "b"), written="m", aliases=(("b", "c"),)),), id="named"),
    pytest.param('import * as ns from "m";', (Import(1, ("m",), None, written="m"),), id="namespace"),
    pytest.param('import "m";', (Import(1, ("m",), None, written="m"),), id="for its effect"),
    pytest.param('import x = require("m");', (Import(1, ("m",), None, written="m"),), id="import-equals"),
    pytest.param('export { a } from "m";', (Import(1, ("m",), ("a",), written="m"),), id="a re-export"),
    pytest.param('export * from "m";', (Import(1, ("m",), ("*",), written="m", every=True),), id="a star re-export"),
    pytest.param('export * as ns from "m";', (Import(1, ("m",), None, written="m"),), id="a namespace re-export"),
    pytest.param('const m = await import("m");', (Import(1, ("m",), None, written="m"),), id="a literal import()"),
    pytest.param("import(name);", (Import(1, (), None, written="import(name)", unresolved=True),), id="a computed import()"),
    pytest.param("require(name);", (Import(1, (), None, written="require(name)", unresolved=True),), id="a computed require"),
    pytest.param('const fs = require("node:fs");', (Import(1, ("node:fs",), None, standard=True, written="node:fs"),), id="require unbound"),
    pytest.param('function f(require) { require("m"); }', (), id="a require a scope binds is no import"),
    pytest.param('import type { X } from "m";', (Import(1, ("m",), ("X",), written="m", type_only=True),), id="import type"),
    pytest.param('export type { X } from "m";', (Import(1, ("m",), ("X",), written="m", type_only=True),), id="export type"),
    pytest.param('import { type A, B } from "m";', (Import(1, ("m",), ("B",), written="m"),
                                                    Import(1, ("m",), ("A",), written="m", type_only=True)), id="one name marked type"),
    pytest.param('import { type A, type B } from "m";', (Import(1, ("m",), ("A", "B"), written="m", type_only=True),), id="every name marked"),
    pytest.param('import {\n  a,\n  b,\n} from "m";', (Import(1, ("m",), ("a", "b"), written="m", last=4),), id="over lines"),
    pytest.param('import { a } from "#internal";', (Import(1, ("#internal",), ("a",), written="#internal", unresolved=True),), id="a # specifier with no package.json"),
])
def test_each_statement_that_imports_gives_its_import(tmp_path, text, imports): ...

@pytest.mark.parametrize("text, unmentioned", [
    pytest.param('import { a, b } from "m";\na();\n', {(1, "b")}, id="a name never mentioned"),
    pytest.param('import { a } from "m";\nexport { a };\n', {(1, "a")}, id="a name only re-exported"),
    pytest.param('import type { T } from "m";\nlet x: T;\n', set(), id="a type mention counts"),
])
def test_an_import_s_names_are_mentioned_or_not(tmp_path, text, unmentioned): ...

def test_a_text_in_no_file_reads_its_relative_imports_as_unresolved():
    assert parsed_ts('import { a } from "./x.ts";\n').imports[0].unresolved is True
```

`test_masking.py`, rows:

```python
pytest.param('import { m } from "../core/manifest.ts";\n',
             (Import(1, ("core", "manifest"), ("m",), True, 1, written="../core/manifest.ts"),), "src",
             'import { m } from "<masked>";\n', id="a relative specifier of TypeScript"),
pytest.param('import { m } from "../../src/core/manifest.ts";\n',
             (Import(1, ("src", "core", "manifest"), ("m",), written="../../src/core/manifest.ts"),), "src",
             'import { m } from "<masked>";\n', id="a test's import of the app"),
```

- [ ] **Step 2: Run them to see them fail**

Run: `uv run pytest tests/modules/rules/adapters/test_tree_sitter_source_tree_imports.py tests/modules/review/application/logic/test_masking.py -q`
Expected: FAIL (`imports == ()`); the masking rows may already pass, which pins §3.7.

- [ ] **Step 3: Implement**, extending the module docstring with the imports section.

- [ ] **Step 4: Run the reader's tests and the seam guard**

Run: `uv run pytest tests/modules/rules/adapters tests/modules/review tests/architecture/test_language_seam.py -q`
Expected: PASS.

- [ ] **Step 5: Gate, then commit**

```bash
git add xarch tests
git commit -m "$(cat <<'EOF'
The TypeScript reader reads every statement that imports (import in each form, import-equals, export ... from, import() and an unbound require() of a literal), names a relative import's file as NodeNext and bundlers find it (as written, .js to .ts, no ending, index.ts for a folder), a test's import of the app from the project folder, a bare builtin as its node: form, and lists a computed import(), a missing file and a # specifier as unresolved; type-marked names are a second, type-only import.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 9: The reader's scopes, uses and calls

Spec §4.3 and the rows `use`, `call`, `call.positional`, `call.type_arguments`, `call.function`, `method_call`, `parameter_call`, `callback` (partial), `named` of §4.5.

**Files:**
- Modify: `tree_sitter_source_tree.py`, `typescript.yaml` (`supplies` adds those rows; `callback` with the spec's partial text)
- Test: `tests/modules/rules/adapters/test_tree_sitter_source_tree_scopes.py`

**Interfaces:**
- Produces: `Use`, `Call`, `MethodCall`, `ParameterCall`, `Callback` records, `SourceFile.named`, as the Python reader fills them (`parsed.py:47-122`), with: a name the import binds reaching `(<root's name>, *file steps, name)` for the app and `(<package>, *steps, name)` outside; `bound` as `Use` says (0 for a relative import); a name no scope binds that is in `predefined` reaching `("globalThis", name, *attributes)`, bound 0; `Call.keywords` always `()`; `Call.function` the outermost top-level function or method name.

- [ ] **Step 1: Write the failing tests** (one table per record kind; each row is a text in `src/a.ts` beside `src/lane.ts`, `src/store.ts`, `src/foo.tsx`; read with `PREDEFINED`):

```python
def test_a_local_process_is_never_the_global_one(tmp_path):
    text = 'import { spawn } from "node:child_process";\nexport function run() {\n  const process = spawn("x");\n  process.kill();\n}\n'
    uses = read_ts(tmp_path, {"src/a.ts": text}, "a.ts").uses
    assert Use(3, ("node:child_process", "spawn"), 2) in uses and not [u for u in uses if u.name[:2] == ("globalThis", "process")]

def test_a_type_and_a_value_of_one_name_are_read_each_in_its_space(tmp_path):
    text = 'import { X } from "m";\ninterface X { a: number }\nlet v: X;\nexport const w = X;\n'
    assert [u for u in read_ts(tmp_path, {"src/a.ts": text}, "a.ts").uses if u.name == ("m", "X")] == [Use(4, ("m", "X"), 2)]

@pytest.mark.parametrize("text, use", [
    pytest.param("export function f() { return process.env.X; }", Use(1, ("globalThis", "process", "env", "X"), 0), id="a global"),
    pytest.param("const t = Date.now();", Use(1, ("globalThis", "Date", "now"), 0), id="a global's member"),
    pytest.param("const e = globalThis.process.env;", Use(1, ("globalThis", "process", "env"), 0), id="through globalThis"),
    pytest.param('import * as vscode from "vscode";\nvscode.window.show();', Use(2, ("vscode", "window", "show"), 1), id="a namespace import"),
    pytest.param('import * as vscode from "vscode";\nvscode["window"].x;', Use(2, ("vscode", "window", "x"), 1), id="a literal index"),
    pytest.param('import { now } from "m";\nconst clock = now;\nclock();', Use(3, ("m", "now"), 2), id="a plain rebinding"),
    pytest.param('import { Foo } from "./foo.tsx";\nconst e = <Foo />;', Use(2, ("src", "foo", "Foo"), 0), id="a JSX element"),
    pytest.param('import * as cp from "node:child_process";\ncp[name]();',
                 Use(2, ("globalThis", "Reflect", "get"), 0, ("node:child_process",)), id="a computed member"),
])
def test_a_name_reaches_what_binds_it(tmp_path, text, use): ...   # file is src/a.tsx for the JSX row

@pytest.mark.parametrize("text, never", [
    pytest.param('import { a } from "m";\nfunction f() { { const a = 1; a; } }', ("m", "a"), id="a block's own binding"),
    pytest.param('import * as vscode from "vscode";\nconst { window } = vscode;\nwindow.show();', ("vscode", "window", "show"), id="destructuring"),
    pytest.param('import { e } from "m";\ntry {} catch (e) { e; }', ("m", "e"), id="a catch parameter"),
    pytest.param('import { f } from "m";\nfunction g() { f(); function f() {} }', ("m", "f"), id="a hoisted declaration"),
    pytest.param('import { v } from "m";\nfunction g() { v; var v = 1; }', ("m", "v"), id="a hoisted var"),
])
def test_a_name_another_binding_shadows_is_no_use(tmp_path, text, never):
    assert not [u for u in read_ts(tmp_path, {"src/a.ts": text}, "a.ts").uses if u.name == never]

def test_uses_are_found_in_a_deep_expression(tmp_path):  # Review Focus 3
    text = 'import { a } from "m";\nconst x = ' + " + ".join(["a"] * 5000) + ";\n"
    assert len(read_ts(tmp_path, {"src/a.ts": text}, "a.ts").uses) == 5000

@pytest.mark.parametrize("text, call", [
    pytest.param('import { spawn } from "node:child_process";\nspawn("python", ["-m"], { a: 1 });',
                 Call(2, ("node:child_process", "spawn"), (None, None, None), literals=((0, '"python"'),)), id="a call"),
    pytest.param('import { Lane } from "./lane.ts";\nnew Lane(1);', Call(2, ("src", "lane", "Lane"), (None,), literals=((0, "1"),)), id="new"),
    pytest.param('import { mock } from "m";\nimport type { Store } from "./store.ts";\nmock<Store, number>();',
                 Call(3, ("m", "mock"), types=(("src", "store", "Store"), None)), id="type arguments"),
    pytest.param('import { f } from "m";\nf("a", \'b\', `c`, `${x}`, 1, -2, true, false, null, undefined);',
                 Call(2, ("m", "f"), (None,) * 10, literals=((0, '"a"'), (1, "'b'"), (2, "`c`"), (4, "1"), (5, "-2"), (6, "true"),
                                                             (7, "false"), (8, "null"), (9, "undefined"))), id="literals as written"),
    pytest.param('import { g } from "m";\nexport const run = () => { g(); };', Call(2, ("m", "g"), function="run"), id="in a top-level arrow"),
    pytest.param('import { g } from "m";\nclass A { m() { g(); } }', Call(2, ("m", "g"), function="m"), id="in a method"),
    pytest.param('import { tag } from "m";\ntag`x`;', None, id="a tagged template is no call"),
])
def test_a_call_whose_callee_an_import_binds(tmp_path, text, call): ...  # `None`: calls == ()

def test_this_holds_a_method_s_calls_through_arrows_but_not_nested_functions(tmp_path):
    text = "class A {\n  m() {\n    this.repo.get(1);\n    const f = () => this.x();\n    function g() { this.y(); }\n  }\n}\n"
    assert [(c.name, c.held) for c in read_ts(tmp_path, {"src/a.ts": text}, "a.ts").method_calls] == [
        ("get", True), ("x", True), ("y", False)]

@pytest.mark.parametrize("text, found", [
    pytest.param("export function f(p: P) { p.read(); }", (ParameterCall(1, "p", "read"),), id="a parameter's method"),
    pytest.param("export function f(p: P) { p = q; p.read(); }", (), id="a rebound parameter is not read"),
])
def test_a_parameter_s_method_call(tmp_path, text, found): ...

@pytest.mark.parametrize("text, callback", [
    pytest.param("function f(cb: (x: number) => void) { cb(1); }", Callback(1, "f", "cb", False, True), id="a function type"),
    pytest.param("function h(fn: Function) { fn(); }", Callback(1, "h", "fn", False, True), id="Function"),
    pytest.param("type Spawn = () => void;\nfunction g(s: Spawn) { s(); }", Callback(2, "g", "s", False, False),
                 id="an alias is not read as callable: the partial grade's miss"),
])
def test_a_call_of_a_parameter_by_its_bare_name(tmp_path, text, callback): ...
```

- [ ] **Step 2: Run them to see them fail**

Run: `uv run pytest tests/modules/rules/adapters/test_tree_sitter_source_tree_scopes.py -q`
Expected: FAIL (no uses, no calls).

- [ ] **Step 3: Implement** the scope chain of §4.3 (block, function/arrow/method with hoisting, class body for its members only, namespace/enum body, module; a type space and a value space per scope; `const x = y`/`let x = y` followed when nothing else binds `x`), extending the docstring.

- [ ] **Step 4: Run the reader's tests and the seam guard**

Run: `uv run pytest tests/modules/rules/adapters tests/architecture/test_language_seam.py -q`
Expected: PASS.

- [ ] **Step 5: Gate, then commit**

```bash
git add xarch tests
git commit -m "$(cat <<'EOF'
The TypeScript reader reads each name in the scope TypeScript gives it (blocks, functions with their hoisted declarations, class bodies for their own members, types apart from values), so that a local const process is never the global process, and records every use, call (new included, with its literal arguments and its type arguments), method call held through this, parameter call and callback the checks read; a member read by a computed name of an import is a call of globalThis#Reflect.get, which the enforcement lists as dynamic, and callback is partial because a callable alias or interface is not read as one.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 10: The reader's classes, unions, constants, public names and pieces

Spec §4.5 rows `class` to `class.record`, `union`, `module_functions`, `constant`, `public`, `piece`, and the interface rule below the table.

**Files:**
- Modify: `tree_sitter_source_tree.py`, `typescript.yaml` (`supplies` adds those rows)
- Test: `tests/modules/rules/adapters/test_tree_sitter_source_tree_classes.py`

**Interfaces:**
- Produces: `Class`, `Union`, `Constant`, `Piece` records and `SourceFile.module_functions`, read as the rows below say; `Class.interface` true only for an `interface` declaring a method or a call signature; the marks read from the handed `immutable` and `interface`.

- [ ] **Step 1: Write the failing tests** (each text is `src/a.ts` beside `src/base.ts`; assertions name the fields the row is about):

```python
@pytest.mark.parametrize("text, name, fields, expected", [
    pytest.param('import { Base } from "./base.ts";\nexport class S extends Base implements Port, Other {}', "S",
                 ("bases", "base_names", "public"), ((("src", "base", "Base"), ("Port",), ("Other",)), ("Base", "Port", "Other"), True),
                 id="extends then implements, each followed through its import or kept as written"),
    pytest.param("class B<T> extends Base<T> {}", "B", ("base_names", "public"), (("Base",), False), id="generics dropped, not exported"),
    pytest.param("export default class {}", "default", ("public",), (True,), id="an anonymous default class"),
    pytest.param("export interface Port { read(): string; }", "Port", ("interface", "record", "methods"),
                 (True, False, (Method(1, "read", "string"),)), id="an interface with a method is a port"),
    pytest.param("export interface Shape { a: number; b: string }", "Shape", ("interface", "record", "fields", "types"),
                 (False, True, ("a", "b"), ("number", "string")), id="an interface of fields is a record"),
    pytest.param("interface Run { (x: number): void }", "Run", ("interface",), (True,), id="a call signature is a port"),
    pytest.param("export type Opts = { a: number; readonly b: string };", "Opts", ("record", "fields"), (True, ("a", "b")), id="an object type"),
    pytest.param("export type R = Readonly<{ a: number }>;", "R", ("immutable",), (True,), id="Readonly<...>"),
    pytest.param("class P { constructor(private readonly x: X, public y: number) {} }", "P", ("fields", "types", "immutable"),
                 (("x", "y"), ("X", "number"), False), id="parameter properties"),
    pytest.param("class Q { readonly a: number; constructor(readonly b: string) {} }", "Q", ("immutable", "record"), (True, True),
                 id="every field readonly, no method but the constructor"),
    pytest.param("class N {}", "N", ("immutable",), (False,), id="no field is not immutable"),
    pytest.param("class S { static n: number = 1; m = new Map(); a: string; constructor() { this.z = 1; } }", "S",
                 ("fields", "attributes"), (("a",), ("n", "m", "a", "z")), id="static and unannotated are attributes only"),
    pytest.param("class A { constructor() {} get v(): number { return 1; } m(): void {} #p() {} }", "A", ("methods",),
                 ((Method(1, "constructor", None), Method(1, "v", "number"), Method(1, "m", "void"), Method(1, "#p", None)),), id="methods"),
    pytest.param("export class BlockError extends Error {}", "BlockError", ("exception",), (True,), id="a builtin error"),
    pytest.param("class E extends Error {}\nclass F extends E {}", "F", ("exception",), (True,), id="a class earlier that is one"),
    pytest.param('import { Error } from "m";\nclass X extends Error {}', "X", ("exception",), (False,), id="an Error the module binds"),
])
def test_a_class_is_read_as_its_declaration_says(tmp_path, text, name, fields, expected): ...

def test_an_enum_is_a_constant_not_a_class(tmp_path): ...  # "export enum E { X }": classes == (), constants[0].name == "E"

@pytest.mark.parametrize("text, unions", [
    pytest.param("export type Kind = Alpha | Beta;", (Union(1, "Kind", ("Alpha", "Beta")),), id="a union of types"),
    pytest.param('type L = "a" | "b";', (), id="a union of literals is none"),
])
def test_a_union(tmp_path, text, unions): ...

def test_the_top_level_binds_constants_and_functions(tmp_path):
    text = ("export const A = 1, B = 2;\nlet c = x;\nexport enum E { X }\nexport default 3;\nconst { d, e } = o;\n"
            "const fn = () => 1;\nexport function f(x: string): void;\nexport function f(x: any): void {}\nfunction g() {}\nexport { g };\n")
    read = read_ts(tmp_path, {"src/a.ts": text}, "a.ts")
    assert [(k.name, k.public) for k in read.constants] == [("A", True), ("B", True), ("c", False), ("E", True),
                                                            ("default", True), ("d", False), ("e", False)]
    assert read.module_functions == ("fn", "f", "g")
    assert [(f.name, f.public) for f in read.functions] == [("fn", False), ("f", True), ("g", True)]

def test_pieces_are_the_top_level_declarations_and_the_methods_of_classes(tmp_path):
    text = "export function f() {\n}\nclass A {\n  m() {\n  }\n}\ninterface P { a: number }\n"
    assert read_ts(tmp_path, {"src/a.ts": text}, "a.ts").pieces == (
        Piece(FUNCTION, "f", 1, 2), Piece(CLASS, "A", 3, 6), Piece(METHOD, "m", 4, 5, "A"), Piece(CLASS, "P", 7, 7))
```

- [ ] **Step 2: Run them to see them fail**

Run: `uv run pytest tests/modules/rules/adapters/test_tree_sitter_source_tree_classes.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement**, extending the docstring (including why an interface of fields only is no interface, spec §4.5).

- [ ] **Step 4: Run the reader's tests and the seam guard**

Run: `uv run pytest tests/modules/rules/adapters tests/architecture/test_language_seam.py -q`
Expected: PASS.

- [ ] **Step 5: Gate, then commit**

```bash
git add xarch tests
git commit -m "$(cat <<'EOF'
The TypeScript reader reads classes, interfaces and object types as classes (bases in extends-then-implements order, methods, attributes, typed fields with parameter properties, immutability by readonly or Readonly, exceptions by a builtin error base), counts an interface as a port only when it declares a method or a call signature and as a record otherwise, and reads unions of types, top-level constants and enums, which names export makes public, and the pieces of a file with their line spans.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 11: The reader's functions

Spec §4.5 rows `function` to `function.named` (tables come in Task 14).

**Files:**
- Modify: `tree_sitter_source_tree.py`, `typescript.yaml` (`supplies` adds those rows; `function.asserts` with the spec's partial text)
- Test: `tests/modules/rules/adapters/test_tree_sitter_source_tree_functions.py`

**Interfaces:**
- Produces: `Function` records for top-level function declarations (overloads merged at the first signature's line, the body the implementation's), a top-level `const f = <arrow or function expression>`, and the methods, accessors and method signatures of top-level classes, interfaces and object types (owner = the class), as the Python reader lists them (`fs_source_tree.py:505-516`). `forwards` is `".".join(callee)` (`this.repo.get`); a rest argument passed on is written `...args` in `SoleCall.args`.

- [ ] **Step 1: Write the failing tests**:

```python
def test_a_function_s_signature_parameters_and_return(tmp_path):
    text = "export function f(a: number, b = 2, c?: string, ...rest: T[]): Promise<void> {\n  if (a) {\n    return;\n  }\n}\n"
    (f,) = read_ts(tmp_path, {"src/a.ts": text}, "a.ts").functions
    assert (f.signature, f.parameters, f.returns, f.returns_named, f.blocks, f.statements, f.public, f.owner) == (
        Signature(("a", "b", "c"), star="rest"),
        (Parameter("a", "number"), Parameter("b", "", True), Parameter("c", "string", True), Parameter("rest", "T[]")),
        "Promise<void>", frozenset({"Promise"}), ((2, "if"),), 2, True, "")

def test_a_method_has_this_first_and_forwards_to_a_chain_of_this(tmp_path):
    text = "class A {\n  m(x: number, ...args: T[]): void { this.repo.get(x, ...args); }\n  static s(y) { return y; }\n}\n"
    m, s = read_ts(tmp_path, {"src/a.ts": text}, "a.ts").functions
    assert (m.owner, m.signature.positional, m.parameters[0], m.forwards, s.signature.positional) == (
        "A", ("this", "x"), Parameter("this"), "this.repo.get", ("y",))

def test_a_this_pseudo_parameter_is_dropped(tmp_path): ...  # "function f(this: Window, a: number) {}": positional == ("a",)

def test_bodies_that_differ_only_in_local_names_comments_and_types_share_a_shape(tmp_path):
    text = ("function a(x) { return x + 1; }\nfunction b(y) { return y + 1; }\n"
            "function c(y) { return y + 2; }\nfunction d(z: number): number { /* c */ return z + 1; }\n")
    a, b, c, d = read_ts(tmp_path, {"src/a.ts": text}, "a.ts").functions
    assert a.shape and a.shape == b.shape == d.shape != c.shape

@pytest.mark.parametrize("text, statements, inert, sole_call", [
    pytest.param('function f() { "use strict"; ; return 1; }', 3, 2, None, id="directives and empty statements are inert"),
    pytest.param("const f = () => 1;", 1, 0, None, id="an expression body is one statement"),
    pytest.param('import { g } from "m";\nconst f = async (x) => await g(x);', 1, 0, SoleCall(("g",), ("x",)), id="a sole awaited call"),
])
def test_statements_and_a_sole_call(tmp_path, text, statements, inert, sole_call): ...

def test_blocks_by_keyword_and_choices(tmp_path):
    text = ("function f(xs, o, a, b, c, d, e) {\n  for (const x of xs) {}\n  for (const k in o) {}\n  for (;;) {}\n  while (a) {}\n"
            "  do {} while (b);\n  switch (c) {}\n  try {} catch {}\n  if (d) {} else if (e) {}\n  const v = a ? b : c && d;\n}\n")
    (f,) = read_ts(tmp_path, {"src/a.ts": text}, "a.ts").functions
    assert (f.blocks, f.expressions) == (((2, "for"), (3, "for"), (4, "for"), (5, "while"), (6, "do"), (7, "switch"),
                                          (8, "try"), (9, "if"), (9, "if")), ((10, "?"),))

@pytest.mark.parametrize("text, asserts", [
    pytest.param('import assert from "node:assert/strict";\nfunction t() { assert.equal(1, 1); }', True, id="node:assert/strict"),
    pytest.param('import { strictEqual } from "node:assert";\nfunction t() { strictEqual(1, 1); }', True, id="node:assert by name"),
    pytest.param('import { expect } from "chai";\nfunction t() { expect(1); }', False, id="an assertion library is not: the partial grade's miss"),
])
def test_a_call_of_node_assert_is_an_assert(tmp_path, text, asserts): ...

def test_overloads_are_one_function_and_interface_methods_have_empty_bodies(tmp_path):
    text = "export function f(x: string): void;\nexport function f(x: any): void { g(); }\ninterface P { read(): string; }\n"
    f, read = read_ts(tmp_path, {"src/a.ts": text}, "a.ts").functions
    assert ((f.name, f.line, f.statements), (read.name, read.owner, read.statements)) == (("f", 1, 1), ("read", "P", 0))

def test_mentions_named_and_decorated(tmp_path):
    text = "class K {\n  @log\n  m(a: A): B { return c(d); }\n}\n"
    (m,) = read_ts(tmp_path, {"src/a.ts": text}, "a.ts").functions
    assert m.decorated and m.mentions == frozenset({"c", "d"}) and {"A", "B", "c", "d", "log"} <= m.named
```

- [ ] **Step 2: Run them to see them fail**

Run: `uv run pytest tests/modules/rules/adapters/test_tree_sitter_source_tree_functions.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement** (the shape fingerprint: the body's tree with comments and type annotations dropped and locals numbered in order of appearance, keeping callees, attribute names, literals, `async` and the parameter count; prefixed so no TypeScript fingerprint can equal a Python one), extending the docstring.

- [ ] **Step 4: Run the reader's tests and the seam guard**

Run: `uv run pytest tests/modules/rules/adapters tests/architecture/test_language_seam.py -q`
Expected: PASS.

- [ ] **Step 5: Gate, then commit**

```bash
git add xarch tests
git commit -m "$(cat <<'EOF'
The TypeScript reader reads functions as the checks need them: top-level declarations with overloads as one, a top-level const bound to an arrow, and the methods of classes and interfaces, each with its signature (this first for a method, a rest parameter as star), parameters, return annotation, statements and inert ones, blocks and choices, a shape that ignores local names, comments and types, its sole call, what it forwards to on this, and asserts read as calls of node:assert, which is partial because an assertion library is not read.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 12: A JSONC reader in `platform/`

Spec A6 (the JSONC part).

**Files:**
- Create: `xarch/platform/jsonc.py`
- Test: `tests/platform/test_jsonc.py`

**Interfaces:**
- Produces: `class JsoncReader` with `read(self, text: str) -> Any`: the document with `//` and `/* */` comments outside strings and trailing commas before `}` or `]` dropped, then `json.loads`; raises `ValueError` for text that is no JSON then.

- [ ] **Step 1: Write the failing test** (modelled on `tests/platform/test_toml.py`):

```python
@pytest.mark.parametrize("text, document", [
    pytest.param('{"a": 1, // c\n "b": [1, 2,],}', {"a": 1, "b": [1, 2]}, id="a line comment and trailing commas"),
    pytest.param('/* x */ {"u": "http://x"}', {"u": "http://x"}, id="a block comment, and // inside a string kept"),
    pytest.param('{"s": "a /* b */ c", "t": ",}"}', {"s": "a /* b */ c", "t": ",}"}, id="markers and commas in strings kept"),
    pytest.param('{"q": "a\\" // b"}', {"q": 'a" // b'}, id="an escaped quote does not end the string"),
])
def test_jsonc_reads_into_plain_values(text, document):
    assert JsoncReader().read(text) == document

@pytest.mark.parametrize("text", ['{"a": }', "", '{"a": 1 /* open'])
def test_text_that_is_not_jsonc_raises_value_error(text):
    with pytest.raises(ValueError):
        JsoncReader().read(text)
```

- [ ] **Step 2: Run it to see it fail**

Run: `uv run pytest tests/platform/test_jsonc.py -q`
Expected: FAIL, `ModuleNotFoundError: No module named 'xarch.platform.jsonc'`.

- [ ] **Step 3: Implement** with one scan over the text that tracks whether it is in a string.

- [ ] **Step 4: Run it and the seam guard**

Run: `uv run pytest tests/platform/test_jsonc.py tests/architecture/test_language_seam.py -q`
Expected: PASS.

- [ ] **Step 5: Gate, then commit**

```bash
git add xarch/platform/jsonc.py tests/platform/test_jsonc.py
git commit -m "$(cat <<'EOF'
platform/jsonc.py reads JSON with comments and trailing commas (the form tsconfig.json is written in) into plain values, keeping comment markers and commas inside strings, and raises ValueError for anything that is no JSON once they are dropped; it knows no module.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 13: The reader follows imports through tsconfig and package.json

Spec §4.4, A6, A5 (the settings digest).

**Files:**
- Modify: `tree_sitter_source_tree.py` (settings found and read through `self._fs` and `JsoncReader`, below `root.parent` only, but a package `extends` under `node_modules`)
- Test: `tests/modules/rules/adapters/test_tree_sitter_source_tree_settings.py`, `tests/modules/rules/adapters/test_tree_sitter_source_tree_cache.py`, `tests/bootstrap/test_typescript_settings.py`

**Interfaces:**
- Consumes: `JsoncReader.read(text) -> Any` (Task 12); the relative resolution of Task 8.
- Produces: a bare specifier tried, in order, against `paths`, `baseUrl`, a `#` specifier against package.json `imports`, the nearest package.json's own `name` against its `exports`, then taken for a package. A match that finds a file: `Import(module=<steps from the project folder>, relative=False)`; a match that finds none, or an unfollowable `extends` chain (then every bare, non-standard specifier of the files it governs): `unresolved=True`, module as written. The cache entry's record of what the file system answered also holds `(settings file path, sha256 of its text)` for every settings file read for that file. No port, profile key or `SourceFile` field changes.

- [ ] **Step 1: Write the failing tests** (each row writes the files given into `tmp_path / "p"`, reads `src/a.ts` holding `import { m } from "<specifier>";`, and asserts `(module, relative, unresolved)`; `src/core/m.ts`, `src/b/m.ts` and `src/other/m.ts` exist):

```python
def TS(options: dict) -> str:
    return json.dumps({"compilerOptions": options})

@pytest.mark.parametrize("files, specifier, expected", [
    pytest.param({"tsconfig.json": TS({"paths": {"@core/*": ["src/core/*"]}})}, "@core/m", (("src", "core", "m"), False, False), id="paths"),
    pytest.param({"tsconfig.json": '{"extends": "./base.json"}', "base.json": TS({"paths": {"@core/*": ["src/core/*"]}})},
                 "@core/m", (("src", "core", "m"), False, False), id="extends, with or without .json"),
    pytest.param({"tsconfig.json": '{"extends": ["./a.json", "./b.json"]}', "a.json": TS({"paths": {"@x/*": ["src/core/*"]}}),
                  "b.json": TS({"paths": {"@x/*": ["src/b/*"]}})}, "@x/m", (("src", "b", "m"), False, False), id="a later base overrides"),
    pytest.param({"tsconfig.json": '{"extends": "./base.json", "compilerOptions": {"paths": {"@a/*": ["src/core/*"]}}}',
                  "base.json": TS({"paths": {"@b/*": ["src/core/*"]}})}, "@b/m", (("@b/m",), False, False), id="paths replaced whole"),
    pytest.param({"tsconfig.json": '{"extends": "./config/base.json"}', "config/base.json": TS({"baseUrl": "..", "paths": {"~/*": ["src/*"]}})},
                 "~/core/m", (("src", "core", "m"), False, False), id="baseUrl read from the config that writes it"),
    pytest.param({"tsconfig.json": '{"extends": "./config/base.json"}', "config/base.json": TS({"paths": {"~/*": ["../src/*"]}})},
                 "~/core/m", (("src", "core", "m"), False, False), id="paths read from their config's folder"),
    pytest.param({"tsconfig.json": TS({"paths": {"@/*": ["src/*"], "@/core/*": ["src/other/*"]}})}, "@/core/m",
                 (("src", "other", "m"), False, False), id="the longest prefix"),
    pytest.param({"tsconfig.json": TS({"paths": {"@/core/m": ["src/b/m.ts"], "@/core/*": ["src/core/*"]}})}, "@/core/m",
                 (("src", "b", "m"), False, False), id="an exact key over a pattern"),
    pytest.param({"tsconfig.json": TS({"paths": {"@x/*": ["src/missing/*", "src/core/*"]}})}, "@x/m",
                 (("src", "core", "m"), False, False), id="the first target that finds a file"),
    pytest.param({"tsconfig.json": TS({"paths": {"@x/*": ["src/missing/*"]}})}, "@x/m", (("@x/m",), False, True), id="a match with no file"),
    pytest.param({"tsconfig.json": TS({"baseUrl": "src"})}, "core/m", (("src", "core", "m"), False, False), id="baseUrl alone"),
    pytest.param({"package.json": '{"imports": {"#core/*": {"types": "./src/core/*.ts", "default": "./dist/core/*.js"}}}'},
                 "#core/m", (("src", "core", "m"), False, False), id="imports: types first"),
    pytest.param({"package.json": '{"imports": {"#d": {"import": "./src/b/m.ts", "node": "./src/core/m.ts"}}}'},
                 "#d", (("src", "b", "m"), False, False), id="imports: import before node"),
    pytest.param({"package.json": '{"imports": {"#d": "./dist/d.js"}}'}, "#d", (("#d",), False, True), id="built output is unresolved"),
    pytest.param({"package.json": '{"imports": {"#e": "./src/core/m.ts"}}'}, "#d", (("#d",), False, True), id="no key matches"),
    pytest.param({"package.json": '{"name": "pjx", "exports": {".": "./src/index.ts", "./core": "./src/core/m.ts"}}'},
                 "pjx/core", (("src", "core", "m"), False, False), id="a self-reference through exports"),
    pytest.param({"tsconfig.json": '{"extends": "./missing.json"}'}, "vscode", (("vscode",), False, True), id="an unfollowable chain"),
    pytest.param({"tsconfig.json": '{"extends": "./a.json"}', "a.json": '{"extends": "./tsconfig.json"}'}, "vscode",
                 (("vscode",), False, True), id="a cycle"),
    pytest.param({"tsconfig.json": '{"extends": "@tsconfig/node22/tsconfig.json"}',
                  "node_modules/@tsconfig/node22/tsconfig.json": TS({"paths": {"@x/*": ["src/core/*"]}})},
                 "@x/m", (("src", "core", "m"), False, False), id="a package extends found in node_modules"),
    pytest.param({"tsconfig.json": '{"extends": "@tsconfig/node22"}'}, "vscode", (("vscode",), False, True), id="a package extends absent"),
    pytest.param({"tsconfig.json": '{ // c\n "compilerOptions": {"paths": {"@core/*": ["src/core/*",],},}, }'}, "@core/m",
                 (("src", "core", "m"), False, False), id="JSONC"),
    pytest.param({"src/tsconfig.json": TS({"paths": {"@core/*": ["core/*"]}}), "tsconfig.json": TS({})}, "@core/m",
                 (("src", "core", "m"), False, False), id="the nearest tsconfig governs"),
])
def test_a_bare_specifier_is_resolved_as_tsc_resolves_it(tmp_path, files, specifier, expected): ...

def test_a_tsconfig_above_the_project_folder_is_never_read(tmp_path):
    (tmp_path / "tsconfig.json").write_text(TS({"paths": {"@core/*": ["p/src/core/*"]}}))
    # project folder tmp_path / "p": "@core/m" -> (("@core/m",), False, False)

def test_an_unfollowable_chain_leaves_standard_and_relative_imports_as_they_are(tmp_path): ...
    # tsconfig extends "./missing.json"; 'import "node:fs"; import { c } from "./core/m.ts";' -> standard True and resolved

def test_a_text_in_no_file_reads_no_settings(tmp_path): ...
    # parsed_ts('import { m } from "@core/m";').imports[0].module == ("@core/m",)
```

`test_tree_sitter_source_tree_cache.py`, modelled on `test_fs_source_tree_cache.py` (count `Parser.parse` calls through an injected `grammars` that wraps the real parsers, so no monkeypatching of tree-sitter):

```python
def test_a_second_read_of_unchanged_files_parses_none_and_reads_the_same(tmp_path): ...
def test_an_edited_tsconfig_reads_the_files_it_governs_afresh(tmp_path):
    # read with paths "@x/*" -> src/core/*, edit tsconfig to src/b/*, read again: the import's module is ("src", "b", "m")
def test_the_two_readers_keep_their_entries_apart_in_one_cache_folder(tmp_path):
    # FsSourceTree and TreeSitterSourceTree read the same root with one cache folder: each reads back its own entries
def test_another_grammar_version_reads_every_file_afresh(tmp_path): ...  # version() includes both installed versions
```

`tests/bootstrap/test_typescript_settings.py` (wired, through `app_check` of `tests/bootstrap/project.py`), profile `name: s`, `language: typescript`, parts `core/` (`imports: {may: []}`) and `vscode/` (`imports: {may: [parts.core]}`):

```python
def test_a_paths_alias_across_parts_is_found_at_the_alias_line(tmp_path): ...
    # src/core/a.ts line 2 'import { v } from "@app/vscode/v";' with paths "@app/*": ["src/*"] -> ("src/core/a.ts", 2, "may-import")
def test_paths_written_in_an_extended_base_are_followed(tmp_path): ...
def test_an_extends_of_a_package_present_is_followed_and_one_absent_lists_every_bare_import_unresolved(tmp_path): ...
def test_a_hash_import_to_source_is_followed_and_one_to_built_output_is_unresolved(tmp_path): ...
def test_a_self_reference_by_package_name_is_followed(tmp_path): ...
def test_jsonc_settings_with_comments_and_trailing_commas_are_read(tmp_path): ...
def test_an_edited_tsconfig_is_read_afresh_through_the_cache(tmp_path, monkeypatch):
    # XARCH_CACHE_DIR set to tmp_path / "cache" via build_controllers(environment=...); the second check sees the new target
```

Each wired assertion is on `(v.file, v.line, v.rule)` of the violations or on `[(u.file, u.line) for u in enforcement.unresolved]`.

- [ ] **Step 2: Run them to see them fail**

Run: `uv run pytest tests/modules/rules/adapters/test_tree_sitter_source_tree_settings.py tests/modules/rules/adapters/test_tree_sitter_source_tree_cache.py tests/bootstrap/test_typescript_settings.py -q`
Expected: FAIL (bare specifiers read as packages; the edited tsconfig not read afresh).

- [ ] **Step 3: Implement** as the Interfaces say, with the docstring's settings section (which tsconfig governs, `extends`, `baseUrl`/`paths`, `imports`, self-reference, what stays unresolved and why the grade is still exact).

- [ ] **Step 4: Run the reader's tests, the wired settings tests and the seam guard**

Run: `uv run pytest tests/modules/rules/adapters tests/bootstrap/test_typescript_settings.py tests/architecture/test_language_seam.py -q`
Expected: PASS.

- [ ] **Step 5: README and changelog**

README, `language` section: a paragraph "How the TypeScript reader follows an import": relative with `.js` → `.ts`, no ending, `index.ts`; a test's import of the app from the project folder; then the nearest `tsconfig.json` (no higher than the project folder; `extends` as a string or a list, relative or a package in `node_modules`; `baseUrl`; `paths`, longest prefix, exact key first, first target that exists) and the nearest `package.json`'s `imports` (conditions `types`, `import`, `node`, `default`) and its own `name` through `exports`; what stays `unresolved` (spec §4.4's four bullets). CHANGELOG: extend the TypeScript `Added` entry with "It follows imports through tsconfig `extends`, `baseUrl` and `paths` and package.json `imports` and self-reference, and lists every import it cannot follow as tsc would as `unresolved`."

- [ ] **Step 6: Gate, then commit**

```bash
git add xarch tests README.md CHANGELOG.md
git commit -m "$(cat <<'EOF'
The TypeScript reader follows a bare import through the project's own settings as tsc does (the nearest tsconfig.json with its extends chain, baseUrl and paths, the nearest package.json's imports and its own name through exports), read inside the adapter with no port change, and lists as unresolved every import those settings match but cannot follow and every bare import of a file whose extends chain cannot be followed, never reading one as a package; an edited settings file reads the files it governs afresh through the cache.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 14: `testing: node-test`, tests declared by a call, and loop tables

Spec §5.2, the rows `test.function`, `test.call`, `function.tables.loop` of §4.5.

**Files:**
- Create: `xarch/architectures/presets/testing/node-test.yaml` (spec §5.2 verbatim)
- Modify: `tree_sitter_source_tree.py`, `typescript.yaml` (`supplies` adds `function.tables.loop`, `test.function`, `test.call`; it now equals spec §5.1's list)
- Test: `tests/modules/rules/adapters/test_tree_sitter_source_tree_tests.py`, `tests/bootstrap/test_typescript_language.py`

**Interfaces:**
- Consumes: `Place.position` negative (Task 4).
- Produces: `SourceFile.tests`: a call, at any depth, of a name a `call` form lists, the title the argument at `title` (its text when a plain or substitution-free string, `titled` True; else name `""`, `titled` False), the body the function at `body` (a negative position counted from the end), read as a `Function` as Task 11 reads one; `t.test(...)` (a parameter's method) is no test. A function form's tests as the Python reader's. A loop table as spec §4.5's `function.tables.loop` row. Helper `NODE_TEST = TestForm(call=(("node:test", "test"), ("node:test", "it"), ("node:test", "default"), ...), title=Place(0), body=Place(-1))` in `ts_files.py`, built from the preset file.

- [ ] **Step 1: Write the failing tests**:

```python
@pytest.mark.parametrize("text, tests", [
    pytest.param('import { test } from "node:test";\ntest("adds", () => {});', [(2, "adds", 0, True)], id="a test"),
    pytest.param('import { test } from "node:test";\ntest("x", { skip: true }, async () => {});', [(2, "x", 0, True)], id="options before the body"),
    pytest.param('import { it } from "node:test";\nfor (const c of cases) { it(`golden: ${c}`, () => {}); }', [(2, "", 0, False)], id="a title with a substitution"),
    pytest.param('import { describe, test } from "node:test";\ndescribe("g", () => { test("inner", () => {}); });', [(2, "inner", 0, True)], id="describe declares none"),
    pytest.param('import { test } from "node:test";\ntest("o", (t) => { t.test("sub", () => {}); });', [(2, "o", 0, True)], id="a context's test is none"),
    pytest.param('import test from "node:test";\ntest("d", () => {});', [(2, "d", 0, True)], id="the default export"),
    pytest.param('import { test } from "node:test";\ntest.skip("s", () => {});', [(2, "s", 0, True)], id="test.skip"),
])
def test_a_test_is_declared_by_a_call_of_the_framework(tmp_path, text, tests):
    found = read_ts(tmp_path, {"test/a.test.ts": text}, "a.test.ts", root="test", declared=(NODE_TEST,)).tests
    assert [(t.line, t.name, t.form, t.titled) for t in found] == tests

def test_the_body_is_the_last_argument_read_as_a_function(tmp_path):
    text = 'import { test } from "node:test";\nimport assert from "node:assert/strict";\ntest("x", {}, () => { assert.equal(1, 1); });\n'
    (found,) = read_ts(tmp_path, {"test/a.test.ts": text}, "a.test.ts", root="test", declared=(NODE_TEST,)).tests
    assert found.body.asserts and found.body.statements == 1

@pytest.mark.parametrize("text, tables", [
    pytest.param('import { test } from "node:test";\nconst CASES = [["a", go(1)], ["b", go(2)]];\n'
                 'test("t", () => {\n  for (const [name, when] of CASES) {}\n});',
                 (Table(4, ("name", "when"), (Row(2, True, "a", (None, "go")), Row(2, True, "b", (None, "go"))), form=0, runs=4),),
                 id="a loop over a top-level const of rows"),
    pytest.param('import { test } from "node:test";\ntest("t", () => {\n  for (const [a, b] of [[1, 2]]) {}\n});',
                 (Table(3, ("a", "b"), (Row(3, True, "1", (None, None)),), form=0, runs=3),), id="a loop over an array written in it"),
    pytest.param('import { test } from "node:test";\ntest("t", () => {\n  const cases = [["a", 1]];\n  for (const [n, v] of cases) {}\n});',
                 (), id="a local const is no table"),
])
def test_a_loop_of_the_test_s_body_is_a_table(tmp_path, text, tables): ...  # tables=(LOOP,) as TableForm("bound", None, (), RowId(position=0), loop=True)
```

`tests/bootstrap/test_typescript_language.py`, add:

```python
def test_node_test_is_read_under_typescript_and_refused_under_python(tmp_path):
    # profile "language: typescript\ntesting: node-test" loads; with "language: python" spec.check_profile refuses it at
    # "testing.declared.0.call" (assert that address is in the problem's text)

def test_the_typescript_reader_s_grades_are_those_its_design_gives():
    supplies = yaml.safe_load(TYPESCRIPT.read_text(encoding="utf-8"))["supplies"]
    assert supplies == SPEC_SUPPLIES   # the 58-entry mapping of spec §5.1 written out in the test, the four partial texts included
```

- [ ] **Step 2: Run them to see them fail**

Run: `uv run pytest tests/modules/rules/adapters/test_tree_sitter_source_tree_tests.py tests/bootstrap/test_typescript_language.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement**, extending the docstring.

- [ ] **Step 4: Run the reader's tests, the presets' wired tests and the seam guard**

Run: `uv run pytest tests/modules/rules/adapters tests/bootstrap tests/architecture/test_language_seam.py -q`
Expected: PASS.

- [ ] **Step 5: README and changelog**

README: where `testing: pytest` is described (line 326), "`testing: node-test` names Node's runner (`presets/testing/node-test.yaml`): tests are calls of `test` or `it` from `node:test`, the title first and the body last, and its tables are loops of a test's body over an array literal or a top-level const; it needs a language that reads `test.call`, which TypeScript does." The paragraph at line 356 gains "The call form of a test is now read by a real reader too, TypeScript's." CHANGELOG `Added`: "- `testing: node-test`, a preset for Node's own test runner."

- [ ] **Step 6: Gate, then commit**

```bash
git add xarch tests README.md CHANGELOG.md
git commit -m "$(cat <<'EOF'
testing: node-test names Node's runner as a preset (tests are calls of test or it from node:test, the title first and the body last so that an options object between them is no body, .skip and .todo counted as skips, tables as loops of a test's body), and the TypeScript reader reads tests declared by a call at any depth and loop tables, so that its data file now grades every fact its design gives; under Python the preset is refused at testing.declared.0.call.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 15: Small TypeScript projects end to end, and the two readers' parity

Spec §8 (wired `test_typescript_app.py`, unit `test_reader_parity.py`), B2's pin, the `libraries` rule on `module=()`.

**Files:**
- Create: `tests/bootstrap/test_typescript_app.py`, `tests/modules/rules/adapters/test_reader_parity.py`
- Modify (only if a test finds a bug): `tree_sitter_source_tree.py`; README line for B2.

**Interfaces:**
- Consumes: `app_check`, `write` of `tests/bootstrap/project.py`; `build_controllers().rules.locate(Locate(path, cwd, app, profile, tests))`.

- [ ] **Step 1: Write the tests**

`test_typescript_app.py`, one project per test in `tmp_path` (`src/`, `test/`, profile `t.yaml` with `language: typescript`, `testing: node-test`, parts `core/`, `vscode/`, `extension.ts`, tier `unit`), each asserting `(file, line, rule)` triples:

```python
def test_an_import_a_part_may_not_make_is_found(tmp_path): ...            # core/a.ts imports ../vscode/v.ts -> may-import
def test_an_outside_package_a_part_does_not_list_is_found(tmp_path): ...  # core/a.ts imports vscode, core libraries [] -> libraries
def test_a_global_a_part_may_never_use_is_found_and_a_local_one_is_not(tmp_path): ...  # Date.now() -> never-use; local const process -> none
def test_a_test_in_no_tier_is_found(tmp_path): ...                         # test/stray.test.ts -> tiers
def test_a_part_imported_only_as_a_package_is_reached_through_its_index_file(tmp_path): ...  # package_only: true; ../core/a.ts -> package-only; ../core -> none
def test_a_file_in_no_part_is_found_when_the_tree_is_closed(tmp_path): ... # src/stray.ts -> closed-tree
def test_an_export_no_other_file_names_is_weak_dead_code(tmp_path): ...    # dead-code tests_only -> enforcement.weak
def test_a_computed_import_is_unresolved_and_no_libraries_finding(tmp_path): ...  # import(name) in core -> enforcement.unresolved, no libraries
def test_a_name_imported_from_a_file_beside_a_folder_of_that_name_reads_as_that_folder_s_file(tmp_path):
    # src/core/x.ts, src/core/x/y.ts, part core/x/ named inner, vscode may [parts.core]; vscode/a.ts 'import { y } from "../core/x.ts";'
    # -> ("src/vscode/a.ts", 1, "may-import"): pins spec B2 as the engine reads it today
def test_where_answers_for_a_typescript_path(tmp_path):
    # Locate(Path("src/core/new.ts"), tmp_path, tmp_path / "src", "t.yaml", tmp_path / "test") -> a PartPlace of part core,
    # test_folder "test/core/", test_file "new.test.ts"
```

`test_reader_parity.py` (unit), one table of `(python files, typescript files, fact, expected)`, each row reading both texts with `FsSourceTree` and `TreeSitterSourceTree` in `tmp_path` and asserting both give `expected`; the module docstring says which facts are not compared (`call.keywords`, `receiver`, shape values across languages) and why:

```python
pytest.param({"app/a.py": "from .b import x\n", "app/b.py": "x = 1\n"}, {"src/a.ts": 'import { x } from "./b.ts";\n', "src/b.ts": "export const x = 1;\n"},
             lambda f: f.imports[0].module, ("b",), id="a sibling's steps"),
pytest.param({"tests/t.py": "from app.core.m import x\n", "app/core/m.py": ""}, {"test/t.test.ts": 'import { x } from "../src/core/m.ts";\n', "src/core/m.ts": ""},
             lambda f: f.imports[0].module[1:], ("core", "m"), id="a test's import of the app"),
pytest.param(..., lambda f: (f.classes[0].fields, f.classes[0].types), (("a", "b"), ("int", "str")) / (("a", "b"), ("number", "string")),
             id="two typed fields: compare the names only"),
pytest.param(..., lambda f: f.classes[0].interface, True, id="a Protocol with a method and an interface with a method"),
pytest.param(..., lambda f: (f.classes[0].immutable, f.classes[0].record), (True, True), id="a frozen dataclass and all-readonly fields"),
pytest.param(..., lambda f: f.functions[0].blocks, ((2, "if"),), id="one if"),
pytest.param(..., lambda f: f.comments[0].span, CommentSpan(1, 6, 13), id="a comment's span"),
pytest.param(..., lambda f: f.functions[0].forwards.split(".")[1:], ["repo", "get"], id="forwarding through self or this"),
pytest.param(..., lambda f: f.functions[0].shape == f.functions[1].shape, True, id="local names only differ: one shape within each language"),
```

(write each `...` pair as the Python and TypeScript text that says the row's fact, aligned on the same lines.)

- [ ] **Step 2: Run them**

Run: `uv run pytest tests/bootstrap/test_typescript_app.py tests/modules/rules/adapters/test_reader_parity.py -q`
Expected: PASS. A failure is a reader bug: fix it in the reader with a row in that fact group's test file, then rerun.

- [ ] **Step 3: README**: where imports are explained, one sentence for B2: "A TypeScript import names a file, so `import { y } from './core/x.ts'` is read as the file `core/x/y.ts` when that file exists beside `core/x.ts`, as Python's `from core.x import y` is."

- [ ] **Step 4: Gate, then commit**

```bash
git add tests README.md xarch
git commit -m "$(cat <<'EOF'
Small TypeScript projects checked through the wired app show every rule firing on TypeScript (may-import, libraries, never-use with a local process left alone, tiers, package-only through index.ts, closed-tree, dead-code) and xarch where answering for a .ts path, and a parity table shows the Python and TypeScript readers giving the same neutral answer for the same code; a computed import() is listed unresolved and no libraries finding.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 16: The vendored pjx-ls corpus, with findings written by hand

Spec §8 (the vendored corpus), §6.2, §6.3.

**Files:**
- Create: `tests/bootstrap/corpora/pjx-ls-3fb8a9c.tar.xz`, `tests/bootstrap/corpora/pjx-ls-3fb8a9c.yaml`, `tests/bootstrap/corpora/pjx-ls-3fb8a9c.json`
- Create: `tests/bootstrap/recorded.py` (moved: `CORPORA`, `archived`, `first_difference` from `test_recorded_corpora.py`), `tests/bootstrap/test_recorded_typescript_corpus.py`
- Modify: `tests/bootstrap/test_recorded_corpora.py:46-74` (import those three from `tests.bootstrap.recorded`; its docstring and its other tests unchanged)

**Interfaces:**
- Produces: `recorded.archived(name: str, into: Path) -> Path`, `recorded.first_difference(found: list[list], recorded: list[list]) -> str`, `recorded.CORPORA: Path`. A test file never imports another test file, so both corpus tests import these.

- [ ] **Step 1: Build the archive** (read-only on pjx-ls)

```bash
git -C /home/mtts/Code/pjx-ls ls-tree -r --name-only 3fb8a9c -- src test/core/debounce.test.ts test/core/manifest-runner.test.ts \
  test/core/manifest-runner-contract.test.ts test/core/fixture.ts test/vscode/config.test.ts test/editor/suite/view.test.ts \
  test/grammar/tokenize.ts test/architecture.test.ts tsconfig.json package.json LICENSE
git -C /home/mtts/Code/pjx-ls archive --format=tar 3fb8a9c -- src test/core/debounce.test.ts test/core/manifest-runner.test.ts \
  test/core/manifest-runner-contract.test.ts test/core/fixture.ts test/vscode/config.test.ts test/editor/suite/view.test.ts \
  test/grammar/tokenize.ts test/architecture.test.ts tsconfig.json package.json LICENSE | xz -9 > tests/bootstrap/corpora/pjx-ls-3fb8a9c.tar.xz
```

Expected: the listing names 27 files under `src/` and each other path once; nothing else is written in pjx-ls.

- [ ] **Step 2: Write the profile and the findings by hand**

`pjx-ls-3fb8a9c.yaml`: spec §6.2's profile verbatim. `pjx-ls-3fb8a9c.json`: `{"findings": [...], "dynamic": ["test/grammar/tokenize.ts:7"], "approximate": [], "unresolved": [], "ungoverned": []}`, each finding `[kind, rule, file, line, message, fix]`, written from §6.3 and the source of the unpacked archive, not from any run of this branch's code: the `never-use` violations at `src/core/manifest-session.ts:89` and `:92`, the `tiers` violation for `test/architecture.test.ts`, the `no-duplicates` findings read by hand from `src/vscode/*`, and the weak `dead-code` findings for the public names §6.3 lists that survive its two notes (unions and function aliases are no classes; constants are not read). Messages and fixes follow the wording of the same rules' findings in `tests/bootstrap/corpora/*.json` and the wired tests. The json's order is the one `test_recorded_corpora.py`'s docstring gives (violations by file, line and rule, then weak findings in the order found).

- [ ] **Step 3: Write the test**

`test_recorded_typescript_corpus.py`, its docstring saying the findings were written by hand from the design's §6.3 and reviewed line by line against the source, since no oracle reads TypeScript, and that they are never dumped from the code under test:

```python
def check(project: Path) -> AppChecked:
    checked = build_controllers().rules.check_app(CheckApp(project / "src", str(CORPORA / "pjx-ls-3fb8a9c.yaml"), project, project / "test", True))
    assert isinstance(checked, AppChecked)
    return checked

def test_pjx_ls_at_3fb8a9c_gives_the_findings_written_by_hand(tmp_path):
    checked, recorded = check(archived("pjx-ls-3fb8a9c", tmp_path)), json.loads((CORPORA / "pjx-ls-3fb8a9c.json").read_text(encoding="utf-8"))
    found = ([["V", v.rule, v.file, v.line, v.message, v.fix] for v in checked.violations]
             + [["W", w.rule, w.file, w.line, w.message, w.fix] for w in checked.enforcement.weak])
    assert first_difference(found, recorded["findings"]) == ""

def test_pjx_ls_s_enforcement_lists_are_those_written_by_hand(tmp_path):
    e, recorded = check(archived("pjx-ls-3fb8a9c", tmp_path)).enforcement, json.loads(...)
    assert ([f"{at.file}:{at.line}" for at in e.dynamic], list(e.approximate), list(e.unresolved), list(e.ungoverned)) == (
        recorded["dynamic"], recorded["approximate"], recorded["unresolved"], recorded["ungoverned"])

def test_the_archive_keeps_the_license_and_the_settings_the_reader_reads_and_no_profile():
    with tarfile.open(CORPORA / "pjx-ls-3fb8a9c.tar.xz") as archive:
        names = archive.getnames()
    assert {"LICENSE", "tsconfig.json", "package.json"} <= set(names) and "architecture.yaml" not in names
```

- [ ] **Step 4: Run it, and settle every difference by hand**

Run: `uv run pytest tests/bootstrap/test_recorded_typescript_corpus.py tests/bootstrap/test_recorded_corpora.py -q`
Expected: PASS. Each difference `first_difference` names is either a reader bug (fix the reader, with a row in its fact group's unit test, and rerun) or a wrong hand-written prediction (correct that one line by hand, after reading the source at the file and line); never replace the json with what the run prints. List every correction, with which of the two it was, in the commit message.

- [ ] **Step 5: Gate, then commit**

```bash
git add tests/bootstrap
git commit -m "$(cat <<'EOF'
pjx-ls at 3fb8a9c is vendored as a corpus (its src/, the tests that cover each reading case, its tsconfig.json, package.json and LICENSE, from git archive), with its profile beside it and its findings written by hand from the design and reviewed line by line against its source, since no oracle reads TypeScript: the two Date.now() reads in core, the architecture test in no tier, the weak dead-code findings, one dynamic createRequire and nothing approximate, unresolved or ungoverned. <list the corrections made in step 4, each a reader bug or a wrong prediction.>

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 17: pjx-ls's own profile, at its root and uncommitted

Spec §6, against pjx-ls as it is now (master at 410b18e, past the 3fb8a9c the spec grounds §6.1 in).

**Files:**
- Create: `/home/mtts/Code/pjx-ls/architecture.yaml` (left uncommitted; nothing else in pjx-ls is touched)

- [ ] **Step 1: Re-run the import scan** of spec §6.1 over the current tree (Grep for `^import|^export .* from|require\(|import\(` in `src/` and `test/`), and write down every row that differs from §6.1. Known differences at 410b18e: `src/core/` holds 21 files and imports `node:stream` too; `src/vscode/` holds 15; `test/lsp/` exists and imports `../../src/core/*.ts`; `test/fixtures/` holds only `.mjs` files, which are not read.

- [ ] **Step 2: Write the profile**: spec §6.2 verbatim, plus one tier per top folder of `test/` the scan finds that §6.2 does not name. For `test/lsp/` that is `lsp: {proves: the language-server client and server against a real basedpyright, litmus: Does it start a language server process?, folder: lsp, imports: {may: [parts.core]}}`.

- [ ] **Step 3: Check it**

```bash
cd /home/mtts/Code/pjx-ls && uv run --project /home/mtts/Code/xarch xarch profile check architecture.yaml
cd /home/mtts/Code/pjx-ls && uv run --project /home/mtts/Code/xarch xarch check --app src --tests test --profile architecture.yaml
```

Expected: `profile check` exits 0. `check` exits non-zero, with nothing from `syntax`, `structure`, `may-import`, `libraries` or `closed-tree`; `never-use` at `src/core/manifest-session.ts:89` and `:92` and at each `process.` read of `src/core/python-server.ts` (124, 125, 364 at 410b18e); none at `src/core/manifest-runner.ts:62-92`; `tiers` for `test/architecture.test.ts`; `approximate`, `unresolved` and `ungoverned` empty; one `dynamic` at `test/grammar/tokenize.ts:7`. Read every other finding against the source, and record each as a pjx-ls finding or an xarch bug; an xarch bug is fixed in xarch with a unit test row first and gets its own commit.

- [ ] **Step 4: Confirm nothing in pjx-ls is staged or changed but the new file**

Run: `git -C /home/mtts/Code/pjx-ls status --porcelain`
Expected: exactly `?? architecture.yaml`.

No xarch commit in this task unless step 3 found an xarch bug.

---

### Task 18: The docs say what the TypeScript reader is, and the whole branch passes

Spec §9, D7.

**Files:**
- Modify: `README.md` (lines 298-301, 303-325, 643, 808, 856, 1086), `CHANGELOG.md`

- [ ] **Step 1: README**
- Lines 298-301: the rest of what a check knows of the language is a reader per language, `modules/rules/adapters/fs_source_tree.py` for Python and `tree_sitter_source_tree.py` for TypeScript (the only file that imports tree-sitter), and the platform; the seam test holds every other file to both languages' words.
- After line 312: "TypeScript's reader supplies four facts partly, each listed under `approximate` when a key reads it: `syntax` (tree-sitter's grammar accepts some text the compiler refuses, and says where an error is, not what is wrong), `import.type_only` (an import used only as a type but not marked `type` is read as made when the code runs), `callback` (a parameter typed by a callable alias or interface is not marked callable) and `function.asserts` (only `node:assert` is read as asserting). It does not supply `call.keywords`, `function.tables.decorator` or `function.tables.call`, so a key that needs one is refused under TypeScript."
- The outside-name form: with `member: "#"`, an outside name is written `vscode`, `node:fs`, `node:fs#readFileSync`, `@scope/pkg#sub.name` or `globalThis#Date.now`; a bare builtin `fs` is read as `node:fs`; a package's subpath is written after the member like a name (`node:assert#strict`).
- D7: "a Python file of the app" (643), "Python file" (808), "the app's Python files" (856), "no Python file" (1086) become "a source file of the app's language" / "source file" / "the app's source files" / "no source file".
- That `xarch new` on a TypeScript profile writes an empty `index.ts` in each folder (D3), and that no xarch review, bundled profile or init template exists for TypeScript.

- [ ] **Step 2: CHANGELOG**: read `## [Unreleased]` whole: `Added` (language name and predefined names handed; TypeScript reader with the extra and its import resolution; `{path}`; negative positions; `testing: node-test`), `Changed` (`file_types.yaml`), `Fixed` (B1), in Keep a Changelog's order; no `Breaking changes` unless a task found one.

- [ ] **Step 3: Run the docs tests**

Run: `uv run pytest tests/architecture/test_readme.py tests/architecture/test_changelog.py -q`
Expected: PASS.

- [ ] **Step 4: Whole-branch gate**

```bash
cd /home/mtts/Code/xarch
uv sync --locked
uv run ruff check
uv run pytest -q
uv run pytest tests/architecture/test_language_seam.py -q
uv run xarch check
uv run xarch check --strict
uv run xarch profile check architecture.yaml
uv build
wheel="$PWD/$(ls dist/*.whl)"; work="$(mktemp -d)"
uv venv --python 3.13 "$work/with" && uv pip install --python "$work/with/bin/python" "xarch[typescript] @ file://$wheel"
uv venv --python 3.13 "$work/without" && uv pip install --python "$work/without/bin/python" "$wheel"
cd /home/mtts/Code/pjx-ls && "$work/with/bin/xarch" profile check architecture.yaml
cd /home/mtts/Code/pjx-ls && "$work/without/bin/xarch" check --app src --tests test --profile architecture.yaml; echo "exit $?"
git -C /home/mtts/Code/pjx-ls status --porcelain
```

Expected: every command up to `uv build` passes as in the Gate; the wheel installed with the extra checks pjx-ls's profile with exit 0; the wheel without it prints `xarch: the profile's language, typescript, needs its reader, which is not installed: install xarch with the extra, ...` and a non-zero exit; pjx-ls shows only `?? architecture.yaml`.

- [ ] **Step 5: Commit**

```bash
git add README.md CHANGELOG.md
git commit -m "$(cat <<'EOF'
The README says what the TypeScript reader is: a second reader in the language seam, the four facts it supplies partly and the three it leaves out, how an outside name of TypeScript is written with #, how it follows an import from a relative path to tsconfig and package.json and what stays unresolved, and that a source file of the app's language, not a Python file, is what check reads; the changelog's Unreleased release lists the reader, its extra, node-test, {path}, negative positions, the names handed to a reader, file_types.yaml and the relative import fix.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

## Self-review

1. **Spec coverage.** A1 → T3; A2/A3/A4 → T1; A5 → T2, T13; A6 → T12, T13; B1 → T4; B2 → T15; B3/B4/B6/B7/C3 → T8; B5 → T5; C1/C2 → T7 (data), T9; D1/D2 → T7 (data), T8; D3/D4 → T18 (README); D5 → T6, T7; D6 → T7; D7 → T18; E1/E2/E3/E8 → T7; E4 → T7 (D6); E5/E6/E7/E9 → no change, checked by the seam guard in T7; F1 → T4; F2 → T14 (preset comment); §3.7 masking → T8, default language pin → T7; §4.1 → T7; §4.2 → T8; §4.3 → T9; §4.4 → T13; §4.5 → T7-T11, T14; §5.1 → T7, T14 (full `supplies` pinned); §5.2 → T14; §6 → T16 (3fb8a9c), T17 (current tree); §7 → T3, T7, T18 (missing extra end to end); §8 → every task's tests; §9 → T4, T5, T7, T13, T14, T15, T18. Gaps left to the user: `profile explain` under `language: typescript` (spec §8) and `docs.example_notes` (spec §7); see the hand-off.
2. **Step scan.** Rows written with `...` bodies name their assertion in the comment beside them; every code step names its file, signature and pinned values.
3. **Type consistency.** `predefined`, `language`, `LANGUAGE`, `ReaderUnavailable(language, hint)`, `SourceTrees(fs, readers)`, `read_cache.store_of/code_digest/kept/keep`, `with_languages`, `JsoncReader.read`, `read_ts/parsed_ts`, `NODE_TEST` are used with the same names and types in every task that consumes them.
4. **Review Focus.** Five lines, each pinned to a named test in T7, T8 or T9.
5. **Proportion.** Signatures, test names and assertions with the spec's values; no function bodies beyond the one-line algorithms the tests do not fix.
