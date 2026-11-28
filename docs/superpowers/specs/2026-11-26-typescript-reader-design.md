# TypeScript reader: design

Date: 2026-11-26. Status: design, not built. Scope "B", as the user set it: a TypeScript reader and its data file
`presets/language/typescript.yaml`, a `node:test` testing preset, and a real profile for pjx-ls. Line numbers cite
`main` at 17895023 (xarch) and 3fb8a9c (pjx-ls).

## 1. Intent

### Why

xarch runs deterministic architecture checks from a profile. Today it reads only Python. The maintainer's other
stacks, TypeScript first and ObjectScript later, need the same checks. The aim is one tool, so a coding agent working
in any of those repos gets the same deterministic answers: `xarch where` before it writes, `xarch check` after. pjx-ls
shows the cost of not having it. It shipped an `architecture.yaml` that gave a false green, because xarch read no
`.ts` file. The commit that dropped it (pjx-ls dd86860) moved the same rules into a hand-written regex test,
`test/architecture.test.ts`. This design replaces that test with a profile xarch can actually check.

### Goals

1. `language: typescript` in a profile makes `xarch check`, `xarch where`, `xarch profile check` and
   `xarch profile explain` read `.ts`, `.tsx`, `.mts` and `.cts` files with a TypeScript reader. The reader turns them
   into the same neutral facts (`xarch/modules/rules/domain/parsed.py`) that the Python reader produces.
2. Every fact the reader supplies is graded honestly in `typescript.yaml` under `supplies`. A key that needs a fact the
   reader does not supply is refused. A key that reads a partial fact is listed as `approximate`.
3. A `node:test` preset, `testing: node-test`, beside `presets/testing/pytest.yaml`.
4. A profile for pjx-ls, at pjx-ls's root and left uncommitted, that holds the layout `test/architecture.test.ts`
   holds today and adds a few checks that mean something.
5. xarch's own `xarch check --strict` stays green, and `tests/architecture/test_language_seam.py` keeps passing with
   `typescript.yaml` among the languages it guards.

### Non-goals

- **No type checker.** No inference, no overload resolution, no following a type through generics. A fact that needs
  types is graded `partial` or left out.
- **No Node and no TypeScript compiler.** Nothing of the app runs. The only files read under `node_modules` are a
  tsconfig that an `extends` names by package (section 4.4).
- **No project references, no `rootDirs`, no `moduleSuffixes`, no `typesVersions`, no package `exports` of outside
  packages.** None of these can make the reader name a wrong file silently: an import they would resolve finds no
  file and is listed `unresolved` (section 4.4). The reader *does* read tsconfig `extends`, `baseUrl` and `paths`, and
  package.json `imports` (section 4.4).
- **No JavaScript files.** `.js` and `.mjs` files are not read. An import written `./x.js` is mapped to `./x.ts` under
  NodeNext rules (section 4.2), but a `.js` source file is not.
- **No xarch review on TypeScript apps.** The placement evals and the decision model were calibrated on Python files.
  Review reads only reader facts (`review/application/logic/masking.py`, `pieces.py`), so it would run, but nothing
  vouches for its answers. Nothing in this scope enables it or tests it.
- **No bundled TypeScript profile** (like `cli` or `web`) and no `xarch init`/`xarch new` template for TypeScript.
- **No xarch settings from `package.json`.** xarch reads its own `[tool.xarch]` settings from `pyproject.toml` only
  (`spec/adapters/pyproject_settings.py:12`). A TypeScript project passes `--app`, `--tests` and `--profile`. The
  reader reading package.json's `imports` and `name` to resolve imports (4.4) is something else.

### Anti-goals (what the review must catch)

- **Python assumptions in the TypeScript reader.** It must not copy the `ast` reader's choices where TypeScript
  differs: a `self` parameter, an underscore marking a private name, `__init__`, dotted module names, keyword arguments.
- **TypeScript assumptions leaking back** into the engine, spec or the Python reader. Examples: a `node:` prefix
  outside the reader, a `/` path separator read as a module step outside the reader, an `index` file named in code.
- **tree-sitter outside the reader adapter.** Only the new adapter imports `tree_sitter` or `tree_sitter_typescript`.
  The seam test enforces this (section 8).
- **`exact` where it is not.** A fact that misses a case the syntax allows is `partial`, with a note naming the case.
  Section 4 grades every fact. Where the grade is a judgement call, it says why.

## 2. Approaches

| Approach | Verdict | Why |
|---|---|---|
| **tree-sitter** (`tree-sitter` 0.27, `tree-sitter-typescript` 0.23 from PyPI, optional extra `xarch[typescript]`) | **chosen** | Pure wheels with no Node needed. Parses pjx-ls cleanly (checked with a probe on 0.25.2/0.23.2: every statement kind used here parses, and `x = 1 +;` gives an `ERROR` node). It gives a concrete syntax tree with positions, which is what a reader of facts needs. Its grammar is error-tolerant, so `syntax` is graded partial (section 4). |
| A Node + TypeScript compiler subprocess (`ts.createSourceFile`, or the checker) | rejected | Needs Node and `node_modules` on every machine running xarch. Its output depends on the project's TypeScript version (version drift). Running project tooling breaks "never runs the app". It is slow to start for a hook. |
| A hand-written TypeScript parser | rejected | The grammar is large (types, JSX, decorators, ASI). Correctness would be ours to prove forever, for no gain over a maintained grammar. |

## 3. The Python-assumption audit

Each row gives a place outside the Python reader where xarch assumes Python's shape, what it assumes, and the change.
**Must** means the TypeScript reader or its data file cannot work, or the seam test fails, without the change. **Can
stay** gives the reason. The user's list named `ast` use in `parts_tree.py`, `cycles.py`, `looseness.py`,
`data_files.py` and `profile_values/testing.py`. Those files are clean: `grep -rnw ast xarch` outside the reader finds
only a message text at `spec/application/logic/profile_checks.py:930`, and the seam test (`READERS`, line 71) already
proves that only the reader imports `ast` or `tokenize`. They are covered below only where they make another
assumption.

### 3.1 Reader selection and the port

| # | Where | Assumes | Change | |
|---|---|---|---|---|
| A1 | `bootstrap/wiring.py:69-73` (`READER = FsSourceTree`), `:189` (`tree = READER(fs, ...)`) | One reader for every profile. The docstring already says a second language needs a reader per language. | Wiring builds every reader in a tuple, `READERS = (FsSourceTree, TreeSitterSourceTree)`. Each reader class declares the language it reads in a class constant, `LANGUAGE = "python"` / `"typescript"`, inside its own seam file, so wiring never writes a language's name (the seam test would catch `"typescript"` in wiring.py). They go into a new language-free adapter `rules/adapters/source_trees.py`, `SourceTrees(readers: Mapping[str, SourceTree])`, which implements `SourceTree` and dispatches on a `language` argument (A2). Section 7. | must |
| A2 | `rules/application/ports/source_tree.py:23-27` (`read`), `:43-49` (`parsed`) | The reader knows its language and the builtins it binds by itself (the Python reader reads `vars(builtins)`, `fs_source_tree.py:431`). | `read` and `parsed` take two new keywords. `language: str` is the profile's language name, which `SourceTrees` dispatches on and each reader ignores. `builtins: frozenset[str]` is the names the language binds without an import, from the data file's `standard.builtins`. The Python reader keeps its own introspection; whether it also uses the handed set is the builder's call. Every call site in `rules/application/services/` (`source_check.py:94-99`, `holding.py:27,40`, `sources.py:52`, `asking.py:26`, `examples.py:67`) passes `language=profile.language.name, builtins=profile.language.builtins`. `tests/fakes/filesystem.py:17` `FakeSourceTree` accepts both. | must |
| A3 | `profile_values/language.py:130-179` (`CheckedLanguage`) | The checks never need the language's name or its builtins: spec's `Language` has `name` and `builtin_names` (`spec/domain/values.py:357-364`), but the value rules reads does not. | Add `name: str = ""` and `builtins: frozenset[str] = frozenset()` to `CheckedLanguage`. Spec fills them in `_named` (`spec/application/services/architecture.py:194-206`), next to `standard_modules`. | must |
| A4 | `rules/application/services/source_reading.py:17,24`; `spec/application/ports/example_reader.py:11,16`; `spec/application/services/architecture.py:62-71,157-159`; `rules/application/controller.py:159-170` | Spec reads a profile's example code "with the reader of the app's language", and there is only one. | `ExampleReader.imports(text, language)` and `.comments(text, language)`, with `language` the profile's `Language.name`. `ArchitectureService.imports/comments/_reads` pass `architecture.language.name`. `PublishingService` (`publishing.py:91-92`) passes it through. `tests/fakes/example_reader.py` takes the argument. | must |
| A5 | `fs_source_tree.py:262-295` (`_store`, `_kept`, `_keep`, `version`) | One reader writes the cache folder. Its key is a digest of xarch's own `*.py` code. | The read cache becomes a language-free helper beside the readers (`rules/adapters/read_cache.py`, my call on the name), used by both. A copy would trip xarch's own `no-duplicates: {min_statements: 4}`. Each reader keys its entries with its `LANGUAGE`, and the TypeScript reader adds the installed `tree-sitter` and `tree-sitter-typescript` versions (`importlib.metadata`, which the seam allows everywhere) to `version()`. A new grammar then reads every file again. The cache entry's record of what the file system answered (today `seen`, `fs_source_tree.py:248-251`) also holds a digest of every project-settings file the reader read for that file (tsconfig chain, package.json, section 4.4). An edited tsconfig then reads every file it governs again. | must |
| A6 | Project settings that change what an import names (tsconfig `paths`/`baseUrl`/`extends`, package.json `imports`) | Python has none: an import's text alone says where it goes. | **No port change.** The reader already holds the `FileSystem` and the root it reads below (`read(root, ...)`), so it finds and reads these files itself, inside the adapter. Nothing in spec or rules knows they exist: no profile key, no command option, no new field of `SourceFile`. What they decide shows up only in the `Import` records (`module`, `relative`, `unresolved`), which the engine already reads. Parsing JSONC (comments and trailing commas) is a technology concern with no module's types, so it goes in `xarch/platform/jsonc.py` (`JsoncReader.read(text) -> Any`, raising `ValueError`), beside `platform/toml.py`. Platform is in the seam, so its `//` and `/*` literals are allowed. What the keys mean (`extends`, `paths`, `imports`) stays in the adapter. `parsed(text)` (examples, no file) reads no settings, and its relative imports are unresolved, as the Python reader's are. | must |

### 3.2 Imports and module names

| # | Where | Assumes | Change | |
|---|---|---|---|---|
| B1 | `kernel/logic/source.py:13` `if imp.relative and imp.names is not None` | A relative import always takes names (`from . import x`). A relative import with `names=None` falls to the absolute branch. | Change to `if imp.relative:`. TypeScript writes relative imports that take the module whole: `import * as ns from "./x.ts"`, `import "./x.ts"`, `export * as ns from "./x.ts"`. Python never builds such an import, so nothing changes for it. Add a unit test in `tests/kernel/logic/`. | must |
| B2 | `rules/application/logic/imports.py:31-36` (`named_targets`) | `from m import n` names the submodule `m.n` when `m/n.py` exists. | *Corrected during implementation:* the first resolution ("can stay; the case comes up only when `core/x.ts` exists beside a folder `core/x/`") was wrong: it also comes up for every import from a folder (`import { a } from "./core"`) whose name matches a file of that folder (`core/a.ts`), which a barrel's re-exports make common, and gave false `package-only` and `may-import` findings. A language's data file now says `names_files` (true when left out, Python's; `false` in `typescript.yaml`), and `named_targets`, its callers (cycles, facts, shared, twins) and spec's example imports try `m.n` only when it is true. Under TypeScript an imported name is never a file, as tsc reads it. A unit row per setting and the wired tests pin it; the README names the key. | must |
| B3 | Python-shaped `Import` (`kernel/source.py:9-35`): `module` as steps, `relative` plus `up` | A dotted module path. | No change. The TypeScript reader fills the same record (section 4.2). A path below the project folder becomes steps, with the ending stripped by `module_steps` (`kernel/logic/placement.py:44`). A bare specifier becomes its package then its subpath segments. | can stay |
| B4 | Tests import the app absolutely, first step = the app root's name (`facts.py:233-239`: "a test's relative imports are its own") | A test reaches the app by `from <app>.x import y`. | No engine change. The TypeScript reader writes a relative import that climbs out of its own root, but lands in a file below the project folder (`root.parent`, which `read` already names files from, `fs_source_tree.py:235`), as an **absolute** import from the project folder. `../../src/core/x.ts` in `test/core/a.test.ts` becomes `Import(module=("src","core","x"), relative=False, written="../../src/core/x.ts")`. That is the shape a Python test's `from src.core.x import ...` has. A relative import inside its own root stays relative. | can stay (reader rule) |
| B5 | `profile_values/language.py:186-189` (`importing`), `spec/application/logic/language_file.py:129` (`_IMPORTING` requires `{dotted}`), `:209`, `rules/application/logic/written.py:18,89`, `rules/domain/worked.py:51-53` (`%import app.documents.rules trim%`) | An app file is imported by its dotted path from the top. | (a) `importing` may hold `{path}` instead of `{dotted}`. `{path}` is the importing file's relative path to the target: `./` or `../` steps, the target's steps, then the language's first ending. `_IMPORTING` accepts a line with `{name}` and one of the two. (b) `_tokens_filled` (`written.py:75-89`) is called per (path, code) pair in `_filled` (`:96-97`), so it gets the example file's own path and works out `{path}` from it (dropping the leading `app` step that `%import%` writes). (c) It fills with the one-pass `_fill` (`:92`), not `str.format`: the TypeScript template has literal braces, `import { {name} } from "{path}";`, which `str.format` rejects. | must |
| B6 | `kernel/logic/names.py:24-37` (`outside_steps`), `STEP = "."` | A package and a member joined by a data-file `member`, then `.`-joined names. | No change. TypeScript uses `member: "#"`, as `tests/fakes/languages/brace.yaml` does. `#` cannot start a package name in TypeScript's `package` pattern, and `.`, `/`, `@` and `:` all occur in specifiers. So an outside name is written `vscode`, `node:fs`, `node:fs#readFileSync`, `@scope/pkg#sub.name`, or `globalThis#Date.now`. A package subpath is written after the member like names (`node:assert#strict`). The README says so. | can stay |
| B7 | `rules/application/logic/expansion.py:26-47` (`libraries`), `filters.py:111` | An outside package is the first step of an import. | No change. The reader makes the first step the npm package name: `vscode`, `@scope/pkg` (two segments when scoped), or the `node:` builtin name. | can stay |

### 3.3 Standard library, builtins and namespace

| # | Where | Assumes | Change | |
|---|---|---|---|---|
| C1 | `spec/domain/values.py:31` (`INTERPRETER`), `wiring.py:74-77` (`RUNTIME = InterpreterRuntime`), `platform/interpreter.py` | The standard library is known from the interpreter running xarch. | Already a seam: a data file may list `standard: {modules, reserved, builtins}` (`spec/domain/values.py:333-339`, `architecture.py:196-200`). `typescript.yaml` lists Node's builtins, the reserved words and the global names (section 5). Spec never asks the runtime for them. | can stay |
| C2 | The reader writes a builtin use as `("builtins", name)` (`fs_source_tree.py:41-42`) | The namespace is `builtins`. | Can stay for Python. The TypeScript reader writes `("globalThis", name)`, `globalThis` being the data file's `namespace`. A read of `globalThis.x` is the use `("globalThis", "x")`. | can stay |
| C3 | Bare builtin specifiers (`"fs"`) vs `"node:fs"` | Not a Python issue. | The reader writes both as the `node:` form in `Import.module`, and keeps the source text in `written`. The data file then lists only `node:` forms, and `never`/`libraries` lists write `node:fs` once. A bare `module#createRequire` cannot be listed under `dynamic` anyway: the step `module` would become a word the seam guard forbids across xarch. | reader rule |

### 3.4 Files, package files and endings

| # | Where | Assumes | Change | |
|---|---|---|---|---|
| D1 | `kernel/logic/placement.py:37-66` (`stem`, `module_steps`, `stands_for_folder`) | Endings and package files come from the data file. | No change. `stem` takes the longest ending, so `slots.test.ts` has the stem `slots.test` and `x.d.ts` has `x.d`. | can stay |
| D2 | `package_files` → `index.ts` | — | My call: `package_files: [index.ts, index.tsx]`. Barrels are TypeScript's convention for a folder's public face, and this keeps `package_only`, `parts.<part>.imports.must` and `dead-code.untested` (all of which need `file.package`) available. Under NodeNext a folder import does not resolve, so the runtime does not need it. The reader resolves `./core/index.ts`, and an extensionless `./core` (bundler resolution), to the module `("core",)`. | data |
| D3 | `scaffold/application/logic/plan.py:8-12`, `scaffolding.py:32,58` | Every scaffolded folder gets a package file. | Can stay. With D2, `xarch new` on a TypeScript profile writes an empty `index.ts` in each folder. That is harmless, and scaffolding is out of this scope. The README says so. | can stay |
| D4 | `spec/application/logic/parts_tree.py:92,111,194,216` | A key holding a dot is a file, named before its first dot. | Can stay. `extension.ts` names the part `extension`. | can stay |
| D5 | `architectures/presets/format/file_types.yaml:9` `.ts: {fence: typescript, comment: "//"}` | The data file of file types may name any language. | `test_no_data_file_of_the_format_names_the_language_of_the_data_file` (`test_language_seam.py:319`) fails once `typescript.yaml` exists: the line holds the title and the ending. Drop the `.ts` line. Spec's file types (`file_types.py`, `ArchitectureService._file_types`) take, for each ending of a bundled language that is not the app's, the fence (the language's name) and its first comment marker from that language's data file. A Python app's docs quoting a `.ts` file then still get a `typescript` fence. `.js` stays, since it is no ending of TypeScript. | must |
| D6 | `rules/application/logic/where.py:108` `.replace("//", "/")` | `//` is just text. | `//` becomes a comment marker of a guarded language. The literal is then a token leak (`token_leaks`, `test_language_seam.py:203`). Rewrite it without the literal, for example by joining the steps that are not empty. | must |
| D7 | README: "a Python file of the app" and "the app's Python files" (lines 643, 808, 856, 1086) | Prose. | Say "a source file of the app's language". | must (docs) |

### 3.5 The seam guard itself (`tests/architecture/test_language_seam.py`)

The guard parametrizes over `LANGUAGES` (line 113), every data file in `presets/language/`. Adding `typescript.yaml`
makes it forbid TypeScript's words in all of xarch outside the seam. Without these changes, the build fails on the
first run.

| # | Where | Problem | Change | |
|---|---|---|---|---|
| E1 | `language_words` (`:152-168`): the stems of `package_files` and the keywords of `interface` marks become forbidden words | `index` appears as a whole word in 23 files of xarch ("by its index from 0"), and `interface` in 20 (the fact `class.interface`, the parameter `interface` of the port, prose). `keys.yaml` holds `interface` 10 times. These are xarch's own words of the format, not leaks. | Add `FORMAT_WORDS: dict[str, str] = {"interface": "...", "index": "..."}`, each with why, beside `IDENTIFIER_FREE` (`:125`). `language_words` leaves them out of the pattern and the identifier names. A stale entry, a word no language gives, fails, as stale `EXEMPT` entries do (`test_every_exemption_is_one_some_language_still_needs`). The ending pattern still catches `index.ts`. | must |
| E2 | `SEAM` (`:128`), `READERS` (`:71`), `READING_SOURCE` (`:68`) | The new adapter would be scanned as ordinary code. | `SEAM` adds `modules/rules/adapters/tree_sitter_source_tree.py`. `READING_SOURCE` adds `tree_sitter` and `tree_sitter_typescript`. `READERS` maps the new adapter to `{"tree_sitter", "tree_sitter_typescript"}`. Then nothing else may import tree-sitter: the anti-goal, enforced. | must |
| E3 | `ticked_pattern` (`:224-235`): a span quoted as code that starts with the `importing` template's first word | For TypeScript the template starts `import`, so `` `import time as t` `` at `rules/domain/parsed.py:101` leaks. | Add the `EXEMPT` entry `("modules/rules/domain/parsed.py", "import")` beside the existing `"from"` one (`:142`), with the same reason (the engine's Python-shaped bundles, engine R3-2). | must |
| E4 | `TOKEN_KEYS` and `comment_markers`: `//`, `/*`, `*/` and `/**` become tokens | Only `where.py:108` (D6) writes one today. | D6. | must |
| E5 | `test_no_data_file_of_the_format_writes_an_annotation_of_no_value...` (`:326`) | `nothing` words may not appear in `keys.yaml` or `file_types.yaml`. | `nothing` is `[void, undefined, "Promise<void>"]`, and none of those occur there. It is **not** `never`, which TypeScript also writes for "returns nothing", because `never` is a key of the format (`uses.never`). | data |
| E6 | `PRIVACY` (`:496`) | Who reads `private`. | `typescript.yaml` gives no `private`, so nothing changes. The new reader reads `private` only to ignore it, so add it to `PRIVACY` only if it reads the attribute at all. | can stay |
| E8 | `ticked_pattern` (`:224-235`) ends with `^{re.escape(data['private'])}\w` | Every language gives `private`. `typescript.yaml` gives none, so the guard raises `KeyError` on its first TypeScript run. | Build that alternative only when `private` is given, `(?!)` otherwise, as `special` already does (`data.get("special") or "(?!)"`, `:234`). Add a row to `test_the_guard_finds_the_code_of_the_language_quoted_in_a_docstring` for a language with no `private` (`brace.yaml` gives none). | must |
| E9 | `READERS` (`:71`) | — | `platform/jsonc.py` imports `json`, which reads no source and is not in `READING_SOURCE`, so nothing changes. | can stay |
| E7 | `test_the_test_only_languages_are_the_brace_and_the_percent_ones` (`:296`) | — | Unchanged. `brace.yaml` stays as the test-only neutral language. Its comment says it "imitates a TypeScript-like one", and the real one now lives beside the profiles. | can stay |

### 3.6 Testing values

| # | Where | Assumes | Change | |
|---|---|---|---|---|
| F1 | `profile_values/testing.py:31-38` (`Place`: `position` from 0) | A slot sits at a fixed position. | node:test's signature is `test(name, [options], fn)`, so the body moves (pjx-ls: `test/core/manifest-runner-contract.test.ts:42`). Allow a negative `position`, counted from the end (`-1` is the last argument). Spec's validation of a place (`profile_parsing.py`, `_testing`) accepts it for `declared[].body` and `title`. `tables` keep positions from 0, since a negative one is refused there unless the builder finds it harmless. The Python reader never sees a call form. | must (for `test.call` exact) |
| F2 | `testing.skips` matched by use of a dotted name | A skip is a marker or a call. | Can stay. node:test's options form `{ skip: ... }` is not counted. The node-test preset says so in its comment. | can stay |

### 3.7 Things checked and found neutral

These can all stay as they are:

- `review/application/logic/masking.py:28-55`: `own()` reads `relative` or the first step. `_dotted(written)` builds
  its pattern from the written text, and for `../core/manifest.ts` that matches the quoted specifier. A unit test
  pins it.
- `spec/application/logic/profile_parsing.py:287` and `language_file.py:497` (`first_language` = `min(names)`): the
  default language stays `python`, since `"python" < "typescript"`. A test pins the default, so a later language
  sorting first cannot change it silently.
- `kernel/logic/cases.py`: `{name:kebab}` already exists, for pjx-ls-style file names.
- `layout/application/logic/instances.py`, `unmirrored.py`, `beside.py`: they read `private`, which TypeScript does not
  give, so no folder is private.
- `docs_template.py:391`: the ending of a quoted file.

## 4. The reader

### 4.1 Shape

- **Files.** `xarch/modules/rules/adapters/tree_sitter_source_tree.py` holds `class TreeSitterSourceTree` with
  `LANGUAGE = "typescript"`. It implements `SourceTree` (`ports/source_tree.py`) and keeps a module docstring that
  specifies every fact, as `fs_source_tree.py:1-160` does. The name follows the naming table's `<System><PortName>`
  (`architecture.yaml`, docs.naming). It carries no language word, so wiring can import it.
- **tree-sitter import.** tree-sitter is imported lazily, inside the adapter only. Two grammars are used:
  `language_typescript()` for `.ts`, `.mts` and `.cts`, and `language_tsx()` for `.tsx`.
- **Parse errors.** A file with an `ERROR` or `MISSING` node gives `Unparsable(line_of_first, message)`. The message
  says what was found where the error is (`unexpected "+"`, `missing ";"`).
- **Size.** The Python reader runs about 1360 lines. Expect the TypeScript one to be the same order, split into one
  adapter file plus private helper modules **inside the same seam file**, or a seam folder. If the builder splits it
  into a folder `adapters/tree_sitter/`, `SEAM` and `READERS` name that folder.
- **Reused logic.** The read cache (A5) is shared. Name matching for test forms is shared (`kernel/logic/placement.py`
  `name_matches`). Nothing else from the Python reader is reused: its scope rules are Python's.

### 4.2 Module names and imports

- **File names.** A file's name is its path below `root.parent`, as now. Its module steps are `module_steps(path,
  marks)`: no ending, and `index.ts` stands for its folder.
- **Relative specifiers** (`./`, `../`) resolve on the file system from the importing file's folder, trying in order:
  1. The path as written, if it ends in an ending of the language.
  2. A `.js`/`.jsx`/`.mjs`/`.cjs` ending mapped to `.ts`/`.tsx`/`.mts`/`.cts` (NodeNext writes `.js`).
  3. No ending at all (bundler resolution): `+.ts`, `+.tsx`, `+.d.ts`, then `/index.ts`, `/index.tsx`.

  The first hit is the target, looked up and never opened, with the answers noted for the cache, as `_Where.exists`
  does (`fs_source_tree.py:329-340`). The target's steps are `module_steps` of its path.

  - **Inside the file's own root:** `relative=True`, `up` = the number of `..` steps, `module` = the steps below the
    common folder (`./config.ts` in `src/vscode/x.ts` gives `up=0, module=("config",)`, and `../core/manifest.ts`
    gives `up=1, module=("core","manifest")`).
  - **Climbing out of its root to a file below `root.parent`:** absolute steps from the project folder (B4).
  - **Above `root.parent`, or no file found:** `unresolved=True`, with `module` the steps as written. This is
    Python's rule. *Corrected during implementation: "as written" is the steps below the folder the specifier climbs
    to, each `..` taken where it is written (`./a/../b` is `b`, `../x/../../b` climbs 2 to `b`), and a compiled
    ending read as the file it stands for (`./gone.js` is `gone`, as a `./config.js` found is `config`); it first
    dropped every `..` after the first step and kept `.js`, so the module misstated what was written. A declaration
    file's ending is read as the module it declares (`./gone.d.ts` is `gone`, `./gone/index.d.ts` its folder), where
    it first read as `gone.d`, a step with a dot in it.*
- **Bare specifiers** are tried against the project's settings first (section 4.4), in tsc's order:
  1. `paths`.
  2. `baseUrl`.
  3. A `#` specifier against package.json `imports`.
  4. The app's own package name against its `exports`.

  A specifier that one of these resolves to a file is an import of that file: absolute steps from the project folder
  when the file lies below `root.parent`, with `relative=False` since it was not written relative, and unresolved
  otherwise. A `paths` key that matches but finds no file goes on to the next step, as tsc does; a specifier that
  `imports` or `exports` matches but that finds no file is `unresolved=True`, never read as a package. *Corrected
  during implementation: this first said a `paths` match with no file is unresolved too, so a catch-all `"*"` key made
  every bare import, `node:test` and `vscode` among them, unresolved; tsc goes on to `baseUrl` and the packages.*
  Anything left is an outside package:
  - The first step is the package: `vscode`, `@scope/pkg`, or `node:<name>` (C3). Each `/` segment after it is a step.
  - `standard` is true when the first step is in the handed `standard` set.
- **Statements that are imports.** Each gives one `Import` at its first line, with `last` set when it spans more:
  - `import x from "m"`: `names=("default",)`, `aliases=(("default","x"),)`.
  - `import {a, b as c} from "m"`: `names=("a","b")`, `aliases=(("b","c"),)`.
  - `import * as ns from "m"`: `names=None`, bound to `ns` the way Python's `import m as ns` is (the builder mirrors
    the Python reader's record of that form).
  - `import "m"`: `names=None`, binds nothing.
  - `import x = require("m")`: like a namespace import.
  - `export {a} from "m"` and `export * from "m"` (`every=True`) and `export * as ns from "m"` are imports too: the
    file takes those names from `m`. Each name an `export ... from` takes is public. `export * from "m"` withholds
    `default` (`withheld={"default"}`), which tsc does not pass on through it, so that `names-mentioned`, which
    follows an exported name through any file of the app that passes it on, does not follow a default export there.
    *Corrected during implementation: this first withheld nothing, and the fact followed only index files.*
  - `import("m")` with a string literal: an `Import` with `names=None`.
  - `import(expr)` and `require(expr)` with anything but a literal: an `Import` with `module=()`,
    `written=<the call as written>` and `unresolved=True`, so the enforcement section lists it and `--strict` fails
    on it. My call, over a use of a made-up `globalThis.import`. That would need `import` under `dynamic`, and `import`
    would then become a forbidden word across xarch. The builder checks that the `libraries` rule skips an import
    with `module=()`; `facts.py:213` builds its fact from `i.module`.
  - A `require("m")` call where `require` is bound by no scope: an import, as `import("m")` is.
- **Type-only imports.** `import type {X}` and `export type {X} from` are type-only. In `import {type A, B}`, the
  type-marked names become a second `Import` at the same line with `type_only=True`. A record that is per import can
  then say it.

### 4.3 Scopes (`use`, `call`, `class.bases`, rebinding)

Names resolve as TypeScript scopes them, innermost first:

- A block (`let`, `const`, `class`, a function declaration in a block, catch parameters, and `for` heads).
- A function, arrow or method (its parameters, plus `var` and function declarations hoisted to it). An arrow does not
  bind `this`, and a nested `function` does.
- A class body, for its own members only, never for names read in its methods (as Python).
- A namespace or enum body.
- The module.

A name is a `Ref` only when that scope binds it by an import and nothing else, and the same rules as the Python
reader's docstring (`fs_source_tree.py:4-12`) apply. The one rebinding followed is `const x = y` or `let x = y` with a
bare name on each side and nothing else binding `x` in that scope. Destructuring is not followed (`const {window} =
vscode`), as Python's unpacking is not.

Type positions are read for uses, as Python's annotations are. TypeScript keeps types and values in separate spaces,
so `interface X` and `const X` can both bind `X`. A scope binds a name once per space, and a use in a type position
looks in the type space first. A name no scope binds that is in the handed `builtins` is the use `("globalThis",
name)`. A file with `export * from` binds no extra names: the Python star rule (a star *import* might bind any name)
does not apply.

pjx-ls holds a trap for this: `src/core/manifest-runner.ts:62-71` binds a local `const process` and reads
`process.kill()`. A reader that reads it as the global `process` is wrong, and the pjx-ls profile's `never` list makes
that visible (section 6).

### 4.4 Project settings: tsconfig and package.json

These are read by the adapter alone (A6). JSONC is parsed by `platform/jsonc.py`.

**Which tsconfig governs a file.** The nearest `tsconfig.json` at or above the file's folder, looked for no higher
than the project folder (`root.parent`). An app and its tests may each have their own. One with no settings below
leaves the file with none, and bare specifiers are then packages. The `include`, `files` and `exclude` of a config
are not read: the nearest config is taken to govern every file below it. That differs from tsc only for a file the
config's `include` leaves out. Such a file is then resolved with settings tsc would not give it. My call: tsc itself
does not type-check that file, and editors resolve it with the nearest config too.

**`extends`.** A string or a list (TS 5.0+), merged in order, each later file overriding, the extending file last.
`compilerOptions` merge key by key. `paths` is replaced whole, never merged entry by entry, as tsc does. A relative
`baseUrl` or `paths` target is read from the folder of the config that writes it.
- **A relative or absolute target** (`./base.json`, `../tsconfig.base`) is read with or without its `.json`.
- **A package target** (`@tsconfig/node22/tsconfig.json`, `@tsconfig/node22`) is followed only when it is trivially
  resolvable: `node_modules/<target>` (also with `.json` added), or `node_modules/<package>/tsconfig.json` for a bare
  package name, found by walking up from the config's folder to the project folder. A package's `exports` map is not
  read. My call: published base configs set compiler flags. They cannot know a project's folders, so they set no
  `paths`.
- **A chain that cannot be followed** (a target not found, a package needing `exports`, a cycle, a file that does not
  parse as JSONC) makes the reader unable to know the governed files' aliases. Every bare, non-standard specifier of
  those files is then `unresolved=True` (written as in the source), so the gap is listed in the enforcement section
  and fails `--strict`. It is never read as a package. A relative import of those files is unaffected. Each such
  import carries why (`Import.why`, shown after its module in the enforcement line and as `why` in the JSON
  document): the settings file at fault, by its path from the project folder, and what is wrong with it.
  *Corrected during implementation: this first gave no reason, so a broken tsconfig.json or package.json showed only
  unresolved imports, with no file named and the parser's message discarded.*

**`baseUrl` and `paths`.**
- **Patterns.** A `paths` key is an exact specifier or a pattern with one `*`. The longest prefix before the `*`
  wins, an exact key over any pattern, as tsc decides.
- **Targets.** Each target, with `*` replaced by what the pattern matched, is read from `baseUrl` when it is set, else
  from the folder of the config that writes `paths` (TS 4.1+). It is then resolved as a relative specifier is (4.2:
  as written, `.js` to `.ts`, extensionless, `index.ts`). Targets are tried in order, and the first that finds a file
  wins. A key that matches but finds no file goes on to `baseUrl` alone and then the steps after it, as tsc does,
  and the specifier is unresolved only when they find nothing either (a `#` specifier `imports` does not resolve, a
  self-reference `exports` does not). *Corrected during implementation: this first said such a key is `unresolved`.*
- **`baseUrl` alone.** A bare specifier is also tried below `baseUrl`, before it is taken for a package, as tsc does.

**package.json `imports` (`#x`).**
- **Which package.json.** The nearest `package.json` at or above the importing file, up to the project folder.
- **Matching.** Its `imports` keys are exact or carry one `*`, longest prefix first.
- **Targets.** A target is a string, or a conditions object whose own keys are walked in the order the object writes
  them, each of `types`, `import`, `node` and `default` taken and any other passed over, the next tried when a target
  finds no file, as tsc walks them (the conditions tsc's NodeNext resolution takes for an ESM import; `node` is taken
  under `moduleResolution: bundler` too, where tsc would pass it over). *Corrected during implementation: this first
  said the keys are tried in the fixed order `types`, `import`, `node`, `default`, which is not what tsc does.* Nested objects are
  read the same way, and an array is tried in order. A target that names a package (no `./`) is read as that package.
  A `./` target is resolved as a relative specifier (with `.js` to `.ts`). A `./dist/x.js` with no source beside it
  finds no file and is `unresolved`, since the reader cannot map built output back to its source.
- **No match.** A `#` specifier no key matches, or with no package.json, is `unresolved`.

**The app's own package name.** A bare specifier whose package is the nearest package.json's `name` (a
self-reference) is resolved through that package.json's `exports` by the same rules as `imports`, the `.` key
standing for the bare name. One that `exports` does not resolve is `unresolved`.

**What stays unresolved, and why the grade is still exact.** These are listed `unresolved`:
- an `imports` or self-reference `exports` target with no source file (built output); a `paths` target with no
  source file goes on to the next step instead, as tsc does;
- an unfollowable `extends` chain (every bare specifier it governs);
- `rootDirs`, `moduleSuffixes` and project references, which are not read. They change resolution only for a relative
  import whose file is missing, and such an import is unresolved already.
- outside packages' `exports` and `typesVersions`. These decide only *which file of an outside package* an import
  reaches, and the checks need only the package's name.

So every import the reader cannot follow to the place tsc would follow it to is listed `unresolved`, the same way the
Python reader lists a relative import that climbs out of its root. None is silently read as something else. That is
the bar the capability sets ("every import of the app is followed to the place it names, however written"), and the
enforcement section reports each exception. `import.resolved` is graded **exact**. On pjx-ls the settings are one
`tsconfig.json` with no `extends`, `paths` or `baseUrl`, and its `package.json` has no `imports`, so nothing is
unresolved.

### 4.5 Fact by fact

Facts from `xarch/profile_values/capabilities.py:18-79`. "Py" is Python's grade today. Where TypeScript differs from
Python, the row says how.

| Fact | TS grade | How it is read |
|---|---|---|
| `file` | exact | Every file below the root whose name ends in an ending, as now (`paths`). |
| `file.lines` | exact | Lines of the text, the last one without a break counted (as Python). |
| `syntax` | **partial**: "tree-sitter's grammar accepts some text the TypeScript compiler refuses (it is not the compiler's parser), and its message says where the error is, not what is wrong" | The first `ERROR` or `MISSING` node. |
| `import` | exact | Section 4.2. |
| `import.relative` | exact | `./` and `../`, inside the file's root. |
| `import.standard` | exact | The first step against Node's builtins as the data file lists them, both spellings read as `node:` (C3). |
| `import.type_only` | **partial**: "an import the compiler drops because every name it takes is used only as a type is read as one made when the code runs, unless it is written `import type` or every name it takes is marked `type`; under `verbatimModuleSyntax` the two agree" | `import type`, `export type`, and names marked `type`. |
| `import.aliases` | exact | `as` in named imports. A default import aliases `default`. |
| `import.resolved` | exact | Sections 4.2 and 4.4: relative paths with NodeNext's `.js` → `.ts`, tsconfig `extends`/`baseUrl`/`paths`, package.json `imports` and a self-reference through `exports`. Every import it cannot follow as tsc would is listed `unresolved`, never read as something else (4.4 says which), as the Python reader does. |
| `import.mentioned` | exact | Whether the bound name is mentioned elsewhere in the file, types included. A name only re-exported by `export {x}` counts as unmentioned (Python: `__all__` text). |
| `comment` | exact | Each tree-sitter `comment` node: its text, span and marker (`//`, `/*`, `/**`). A `/**` with nothing after it but `*/` counts as `/*`. The text inside a template literal is never a comment. |
| `comment.doc` | exact | A comment opening `/**`. |
| `public` | exact | A top-level declaration is public when exported (`export`, `export default`, `export {x}`, `export =`). A class member is public unless it is `private`, `protected` or `#name`. A name an `export ... from` takes is public. The data file gives no `private`, so the reader never decides by a prefix. |
| `use` | exact | Section 4.3. JSX element names (`<Foo/>` in `.tsx`) are uses. `ns["lit"]` reads as `ns.lit`, and `ns[0]`, a whole number in decimal digits, as `ns.0`. A computed member `ns[expr]` on a name an import binds is written as a call of `globalThis#Reflect.get` whose subject is `ns`'s path, which is exactly what `ns[expr]` means. The data file's `dynamic_attributes` lists that name, so the enforcement section lists it as dynamic, as Python's `getattr` is. My call. |
| `call` | exact | Each call whose callee an import binds, with its arguments. `new X()` is a call of `X` (the `construction` facts read it). Tagged templates are not calls. |
| `call.keywords` | **not supplied** | TypeScript passes no argument by keyword. An object literal's properties are not keywords, so a key that needs keywords (a mock spec by keyword, a row id by keyword) is refused, not silently empty. |
| `call.positional` | exact | Literal arguments by place: strings (quotes as written), template strings with no substitution, numbers, `-n`, `true`, `false`, `null`, `undefined`. |
| `call.type_arguments` | exact | `f<T, U>()` gives `("T", "U")` as written. Python does not supply this. It unlocks `testing.mocks.specs: [{type_argument: 0}]`. |
| `call.function` | exact | The top-level function or method a call sits in. An arrow assigned to a top-level `const` counts as that function (see `function`). |
| `method_call` | exact | A call of `<expr>.<name>()` no import binds. It is *held* when `<expr>` is `this`, or a chain on it, inside a method or an arrow nested in one. A nested `function` rebinds `this`. |
| `parameter_call` | exact | `<parameter>.<method>()`, under Python's rule (not rebound, not deeper in a chain). |
| `callback` | **partial**: "a parameter annotated by a type alias or an interface that is callable is not marked annotated as a callable; only a function type written in place (`(x: T) => U`) or `Function` is" | A call of a parameter by its bare name. TypeScript has no receiver parameter, so `receiver` is never set. pjx-ls writes `type Spawn = (...) => ...`, an alias, which is why this is partial. |
| `class` | exact | Top-level declarations: `class` and `abstract class`, `interface`, and a `type X = { ... }` whose value is an object type literal or `Readonly<{...}>`. Name, bases, line. `export default class {}` is named `default`. An enum is a constant, not a class. |
| `class.methods` | exact | Method definitions with their return annotation as written. For an interface or object type: method signatures, and properties whose type is a function type. `constructor` is listed as `constructor`. |
| `class.attributes` | exact | Property declarations, constructor parameter properties (`constructor(private readonly x: T)`), and `this.x = ...` in methods (arrows nested in them too, a nested `function` not). |
| `class.fields` | exact | In order: property declarations and signatures that carry a type annotation, and constructor parameter properties (with their annotation), but `static` ones (Python's `ClassVar`). A property with no annotation (`x = new Map()`) is an attribute, not a field, as in Python. |
| `class.types` | exact | Each field's annotation as written. |
| `class.exception` | exact | A base that is the bare name of a builtin error the module does not bind (`Error`, `TypeError`, `RangeError`, `SyntaxError`, `ReferenceError`, `EvalError`, `URIError`, `AggregateError`), or a class earlier in the file that is one. This is Python's rule. |
| `class.named` | exact | Every name its bases and body mention. |
| `class.bases` | exact | The `extends` clause, then the `implements` names, in order, each followed through its import or kept as written. An interface's `extends` list. `Base<T>` is read as `Base`. |
| `class.immutable` | exact | By the data file's marks: `{fields: readonly}` (every field is `readonly`, parameter properties included; a class with no field is not marked) and `{type: globalThis#Readonly}` (a `type X = Readonly<...>`). Base and decorator marks are read as the Python reader reads them. |
| `class.interface` | exact | By the mark `{keyword: interface}`: an `interface` declaration **that declares a method or a call signature**. An interface of fields only is a record shape, not a port, and the reader says it is no interface. My call, explained below the table. |
| `class.record` | exact | An interface or object-type alias of properties only (no method, no call or construct signature), or a class whose body has no method other than a `constructor`. pjx-ls has 31 exported interfaces, most of them shapes. |
| `function` | exact | Function declarations (overload signatures merged into one), methods, accessors, and a top-level `const f = <arrow or function expression>`. An arrow or function expression elsewhere is not a function of its own: its calls belong to the enclosing function, as with a Python lambda. Interface method signatures are functions with an empty body, as a Protocol's `...` methods are. |
| `function.top_level` | exact | At the file's top level, in no class. |
| `function.statements` | exact | Statements of the body, nested ones included. Inert ones are the empty statement `;` and directive prologues (`"use strict"`). An arrow's expression body counts as one statement. |
| `function.shape` | exact | The fingerprint is the body's tree-sitter tree with comments and type annotations dropped, and every local name (parameters, bindings in the body) replaced by its order of appearance. It keeps callees, attribute names, literals, `async`, and the parameter count by kind. It is the reader's own definition, as the capability says (`capabilities.py:63`). Two TypeScript bodies that do the same match, and no TypeScript fingerprint ever equals a Python one. |
| `function.signature` | exact | `positional` holds every parameter except a rest one; `star` is the rest parameter (`...args`); `keyword_only` is empty and `double` is "". A method that is not static gets `this` first in `positional`, because the record says "the first of a method is its receiver" (`parsed.py:203`). A TypeScript `this:` pseudo-parameter is dropped. |
| `function.parameters` | exact | In order. The name is as written (a destructuring pattern by its text). The annotation is as written. A default means `= x` or an optional `?`. A method's `this` comes first with no annotation, matching `signature`. |
| `function.return_annotation` | exact | As written, "" for none. |
| `function.sole_call` | exact | The whole body is one `return` or expression statement of one call, perhaps awaited, or an arrow whose expression body is that. |
| `function.decorated` | exact | Has a decorator (`@x`). |
| `function.forwards` | exact | A method with no decorator whose whole body is one call on a chain of at least two attributes of `this` (`this.repo.get(...)`), passing each parameter straight through (a rest one as `...args`). The data file has no `special`, so no method is excluded as special. |
| `function.returns` | exact | The names its return annotation mentions. |
| `function.blocks` | exact | Statements that open a block, by keyword: `if`, `switch`, `try`, `for` (for, for-in and for-of), `while`, `do`. `else` and `catch` belong to their `if` and `try`. |
| `function.expressions` | exact | Each conditional expression `a ? b : c`, recorded as `?`. `&&`, `\|\|` and `??` are not recorded, as Python's `or` is not. |
| `function.asserts` | **partial**: "TypeScript has no assert statement: a call of what `node:assert` or `node:assert/strict` exports, imported however, is read as one; a call of an assertion library (`expect`, chai) is not" | |
| `function.mentions` | exact | Every name the body uses. |
| `function.named` | exact | Every name the definition mentions, decorators, signature and types included. |
| `function.tables.decorator` | **not supplied** | No TypeScript test framework writes a table in a decorator. |
| `function.tables.call` | **not supplied** | `test.each` belongs to vitest and jest, not node:test. It is left for a later preset. The engine side is proved already with `stub.yaml`. |
| `function.tables.loop` | exact | The first `for ... of` among the test body's own statements whose head binds plain names (`const x`, or `const [a, b]` with no nesting or rest), over an array literal written in it, or a bare top-level `const` of the file that the function does not bind. Its rows are that array's elements, an array element being a literal row. Python's rule otherwise. pjx-ls's loops run over a local `const cases`, so they are read as no table, by this rule. |
| `test.function` | exact | Functions whose name matches a `function` form. No node:test file declares one, but it costs nothing. |
| `test.call` | exact (needs F1) | A call of one of a `call` form's names, at any depth (inside `describe`, in a loop). The title is the argument at `title`: its text when a plain or substitution-free string, else untitled-by-text (`titled` false, the test still counts, `parsed.py:281-284`). The body is the function at `body`, a negative position counted from the end. `t.test()` sub-tests (a parameter's method) are not declared. |
| `union` | exact | `type X = A \| B` whose members are type references. A union of literals has no names and is no union. |
| `module_functions` | exact | Names the top level binds to a function and nothing else: function declarations (overloads as one) and `const f = () => ...`. |
| `constant` | exact | Top-level `const`, `let` and `var` declarators (each name of a destructuring), enums, and `export default <expr>`, but the `const f = () => ...` that `function` takes. Each comes with the names its statement mentions. |
| `named` | exact | Every name the file mentions, types included. |
| `piece` | exact | Top-level functions and classes (interfaces and object types too) and the methods of classes, with their line spans. |

**Why an interface of fields only is no interface.** In Python a `Protocol` is a port. In TypeScript `interface` writes
ports and plain data shapes alike, and most of pjx-ls's 39 interfaces are shapes. Counting them all as ports would make
`dead-code` ("a port no other file names"), `fakes` and `stand-ins` report shapes as ports without fakes. The reader is
the place that knows TypeScript, so it decides. The mark in the data file stays `{keyword: interface}`, and the data
file's comment says what the reader adds. The user confirmed this rule (section 10).

**Corrected during implementation: a port used by its shape.** TypeScript matches a type by its shape, so another file
passes an object literal where `Lookups` is asked for without ever naming it, and `dead-code` reported all 7 of
pjx-ls's ports (`Pending`, `Process`, `SessionOptions`, `Lookups`, `RuffRequest`, `ServerProcess`, `ServerOptions`) as
named by nothing, though each is in use; `tests_only` listed 20 interfaces and object types the same way. The data file
now says `structural: true`, and the engine reads two things from it, with no word of TypeScript: a port is an interface
its file makes public (one not exported, such as `Pending`, no other file can name), and a port, or for `tests_only` a
class, the reader marks `surfaced` is used. The reader marks an interface or object type surfaced when what its file
exports reaches it through the type names of exported signatures and types (a parameter, a return type, a constructor
parameter, a public member of an exported class, a property of an exported interface, a type alias, a variable's
annotation), and through those of the declarations of its file they name in turn, exported or not; never through a
body. A reference from the shape itself does not count, nor does a ring of shapes that refer only to each other (two
exported interfaces that name each other and nothing else exported reaches are both still reported); a class in a ring
does count, since `tests_only` holds the class to account itself, and when nothing uses the class it is listed, and the
shape after it once it is gone. A class is never surfaced: the user's ruling of 4.5 (methods make a port, fields only a
record) is unchanged. Python's data file says `structural: false`, so no Python finding changes.

**Corrected during implementation: the surface is worked out once.** The reader first worked out, for every
declaration, every declaration it reaches, and then joined those sets for each pair of an exported declaration and a
shape it reaches: on a file of 3000 interfaces that refer to each other that took 143 seconds, where reading the file
takes under 2. The reader now says only what each declaration of the top level refers to (`SourceFile.surface`, one
entry per name it binds, with whether it is exported and whether it is a shape), and `rules`' logic works out which
shapes that reaches, with no word of TypeScript: the rings of declarations that reach each other, found by one walk
(Tarjan's), then each ring in order of the rings that lead to it, so each declaration's references are read once. A
row pins that count on such a file.

**Corrected during implementation: every type position an export shows.** The surface first read only the type names
of parameters, return types, public members, interface bodies, type alias values, a variable's annotation and the
type an `as` or `satisfies` of it names, and so missed positions tsc shows a file's users: a review found a false
port violation for each of a type parameter's constraint (`export function f<T extends I>(x: T): T`), a method of an
exported object literal, a public arrow-function field, an ambient `export declare function`, the type arguments of a
call or `new` an exported const holds (`create<S>()`, `new Map<string, S>()`) and `export default {...} satisfies
Cfg`. The surface is now read as tsc's declaration of the file would show it: every type name and every value name a
declaration writes outside a body (a value's inferred type derives from the names it is built of, so `export const m
= make()` leads to make's signature, and `typeof x` to x), but what it binds itself; type parameters' constraints and
defaults, every member of a class but a private one (static, protected, abstract members and index signatures
included, since a subclass in another file uses a protected one, where protected members were left out before),
heritage clauses with their type arguments, conditional, mapped and indexed types, object and array literals, class
expressions, exported default expressions, namespaces' exported members (every member of an ambient one) and
augmentations (`declare global`, `declare module "m"`), each public and binding no name. A body is still never read,
so a type tsc infers from one is not followed, nor is a decorator; an enum shows no type; `import("m").T` names
another file. The reader's docstring lists each position, and a reader row pins each.

**Corrected during implementation: a shape is used only through a declaration that is used.** The surface first made
a shape used whenever an exported declaration of its file reached it, used or not, and a ring of shapes alone did not
count: so `export interface Clock { now(): number }` beside `export const SYSTEM: Clock = {...}` that nothing uses was
never reported, and of two unused exported shapes, one referring to the other, only the outer one was. The user's
ruling: a shape counts as used by the surface only when an exported declaration whose surface reaches it is itself
used, named by another file of the app (by any name it is exported under, through barrels, the default included, as
`names-mentioned` already says), or listed in `guards.dead-code.entry_points`. The engine, with no word of TypeScript,
reads a rule's `surfaces` and `entries`: after the reach of its roots, for each file with a surface, the public
declarations the roots reached (from another file, for a rule reached only from elsewhere) or an entry names are the
starts, and every declaration of the file the surface leads to from them, however far, through any declaration of the
file, is reached too; each declaration's references read once (`surfaces.reached`). The reach across files is what
the mention data supports: a shape another file names (because that file's own signature writes it) leads on to the
shapes of its own file it refers to, so those are not reported, while a declaration only a test names, or one only
its own file, a package file or the wiring names, makes nothing used, as it makes no port used. An entry of `known` is
no start: `known` accepts a name a test names, and a shape only such a name's surface reaches is listed by
`tests_only` like any other a test alone uses, which a test that names it lets `known` accept. Ports and `tests_only`
read the same starts; the trait and filter `surfaced` keep their meaning, and no check reads them. A declaration its
file exports with no name of its own (an anonymous default, which the reader names `default` and writes as the pair
(default, default)) is not compared by spelling: every file importing any anonymous default, or writing `x.default`,
spells `default`, and so kept every anonymous default of the app used, its surface with it. `names-mentioned` names
such a declaration only when an import resolves to it, by `<its file's steps>:<name>`, which no file spells, and the
engine reaches it by the same key (`facts.reach_name`), with no word of TypeScript. A named default and an alias are
named by the declaration's own name once an import resolves to them, and otherwise compared by spelling as every name
is. A file taken whole (a namespace import, a dynamic import or `require` of a literal, `export * as ns from`) hands
its users the namespace, which they may pass on, destructure or index without ever spelling `default`, so such an
import counts as a use of each declaration of that file with no name of its own, and so does any import of a file
that takes it whole, however far (`Defined.whole`). An import with no name at all (`import "./m"`) is read the same,
the one place this errs towards a use. An entry of `entry_points` never excuses a port from the ports check: it acts
on `tests_only` and on what its declaration's surface reaches.

## 5. Data files

### 5.1 `xarch/architectures/presets/language/typescript.yaml`

The header comment follows `python.yaml`'s: one paragraph per key, plus what the reader adds (the project settings
it reads to resolve imports, 4.4; index files, `node:`
normalisation, interfaces of fields only, `Reflect.get`).

```yaml
title: TypeScript
extensions: [.ts, .tsx, .mts, .cts]
package_files: [index.ts, index.tsx]
interface: [{keyword: interface}]
dynamic: ["node:module#createRequire"]
dynamic_attributes: ["globalThis#Reflect.get"]
namespace: globalThis
# cache: left out: tsc's output folder is the project's choice, and lies outside the app's source.
standard:
  modules: ["node:assert", "node:async_hooks", "node:buffer", "node:child_process", "node:cluster", "node:console",
            "node:constants", "node:crypto", "node:dgram", "node:diagnostics_channel", "node:dns", "node:domain",
            "node:events", "node:fs", "node:http", "node:http2", "node:https", "node:inspector", "node:module",
            "node:net", "node:os", "node:path", "node:perf_hooks", "node:process", "node:punycode",
            "node:querystring", "node:readline", "node:repl", "node:sea", "node:sqlite", "node:stream",
            "node:string_decoder", "node:sys", "node:test", "node:timers", "node:tls", "node:trace_events",
            "node:tty", "node:url", "node:util", "node:v8", "node:vm", "node:wasi", "node:worker_threads",
            "node:zlib"]
  reserved: [break, case, catch, class, const, continue, debugger, default, delete, do, else, enum, export, extends,
             "false", finally, for, function, if, import, in, instanceof, new, "null", return, super, switch, this,
             throw, "true", try, typeof, var, void, while, with, implements, interface, let, package, private,
             protected, public, static, yield, await]
  builtins: [globalThis, console, process, Buffer, setTimeout, clearTimeout, setInterval, clearInterval,
             setImmediate, clearImmediate, queueMicrotask, structuredClone, fetch, crypto, performance, navigator,
             atob, btoa, URL, URLSearchParams, TextEncoder, TextDecoder, AbortController, AbortSignal, Event,
             EventTarget, MessageChannel, MessagePort, BroadcastChannel, Blob, File, FormData, Headers, Request,
             Response, WebAssembly, Promise, Map, Set, WeakMap, WeakSet, WeakRef, FinalizationRegistry, Array,
             Object, Function, String, Number, Boolean, Symbol, BigInt, Date, Math, JSON, Reflect, Proxy, RegExp,
             Intl, Atomics, ArrayBuffer, SharedArrayBuffer, DataView, Int8Array, Uint8Array, Uint8ClampedArray,
             Int16Array, Uint16Array, Int32Array, Uint32Array, Float32Array, Float64Array, BigInt64Array,
             BigUint64Array, Error, TypeError, RangeError, SyntaxError, ReferenceError, EvalError, URIError,
             AggregateError, parseInt, parseFloat, isNaN, isFinite, encodeURI, decodeURI, encodeURIComponent,
             decodeURIComponent, undefined, NaN, Infinity, Partial, Required, Readonly, Record, Pick, Omit, Exclude,
             Extract, NonNullable, Parameters, ReturnType, InstanceType, Awaited, ReadonlyArray, PromiseLike,
             ArrayLike, Iterable, Iterator, IterableIterator, AsyncIterable, AsyncIterator]
name: '(?!\d)[\w$]+'
package: '@[a-z0-9~-][a-z0-9._~-]*/[a-z0-9~-][a-z0-9._~-]*|[a-z0-9~-][a-z0-9._~-]*|node:[a-z0-9_]+'
member: "#"
# private: left out: a name is public or not by `export` and by `private`/`protected`/`#`, which the reader reads.
# special, call, unannotated, encoding: left out: TypeScript has none.
nothing: [void, undefined, "Promise<void>"]
comments: [{line: "//"}, {block: ["/*", "*/"]}, {doc: ["/**", "*/"]}]
directives: ["@ts-ignore", "@ts-expect-error", "@ts-nocheck", "@ts-check", eslint-disable, eslint-enable,
             "prettier-ignore", "biome-ignore", "c8 ignore", "istanbul ignore"]
shebang: "#!"
branching: [if, switch, try, for, while, do]
branching_expressions: ["?"]
immutable: [{fields: readonly}, {type: "globalThis#Readonly"}]
importing: 'import { {name} } from "{path}";'
writing:
  call: "{callee}(...)"
  field: '{..., {field}: "{text}"}'
  specs:
    position: "{callee}({before}{value})"
    type_argument: "{callee}<{before}{value}>()"
worked:
  subclass: "class {name} extends {base} {}"
  function: "function {name}({parameter}) {}"
  defaulted: "function {name}({parameter} = {value}) {}"
  annotated: "function {name}({parameter}: {annotation}) {}"
  returning: "function {name}(): {returns} {}"
  positional_call: "{callee}({value});"
supplies:
  file: exact
  file.lines: exact
  syntax: {partial: "tree-sitter's grammar accepts some text the TypeScript compiler refuses, and its message says where the error is, not what is wrong"}
  import: exact
  import.relative: exact
  import.standard: exact
  import.type_only: {partial: "an import used only as a type but not written `import type` (or with every name marked `type`) is read as one made when the code runs; under verbatimModuleSyntax the two agree"}
  import.aliases: exact
  import.resolved: exact
  import.mentioned: exact
  comment: exact
  comment.doc: exact
  public: exact
  use: exact
  call: exact
  call.positional: exact
  call.type_arguments: exact
  call.function: exact
  method_call: exact
  parameter_call: exact
  callback: {partial: "a parameter annotated by a type alias or an interface that is callable is not marked annotated as a callable"}
  class: exact
  class.methods: exact
  class.attributes: exact
  class.fields: exact
  class.types: exact
  class.exception: exact
  class.named: exact
  class.bases: exact
  class.immutable: exact
  class.interface: exact
  class.record: exact
  function: exact
  function.top_level: exact
  function.statements: exact
  function.shape: exact
  function.signature: exact
  function.parameters: exact
  function.return_annotation: exact
  function.sole_call: exact
  function.decorated: exact
  function.forwards: exact
  function.returns: exact
  function.blocks: exact
  function.expressions: exact
  function.asserts: {partial: "TypeScript has no assert statement: a call of what node:assert or node:assert/strict exports is read as one, an assertion library's call is not"}
  function.mentions: exact
  function.named: exact
  function.tables.loop: exact
  test.function: exact
  test.call: exact
  union: exact
  module_functions: exact
  constant: exact
  named: exact
  piece: exact
```

Notes the builder checks while writing it:

- The validator (`language_file.py`) must accept `standard.modules` items with `:` against `package`. They match
  `node:[a-z0-9_]+`.
- It must accept `writing` with no `keyword` template (Python gives no `field`, so a missing template is fine).
- It must accept `worked` templates holding a literal `{}`. If `_fill` or validation trips on it, write `{ }`.
- `reserved` quotes `"true"`, `"false"` and `"null"` so YAML keeps them text.
- The `keyword` template and `worked.keyword_call` are left out, because TypeScript has no keyword arguments, so the
  explanation's checks that use them stay as written.
- `nothing` holds no `never` (E5).

### 5.2 `xarch/architectures/presets/testing/node-test.yaml`

What pjx-ls's tests actually do:

- 37 files `import { test } from "node:test"`, with 357 `test(` calls. `test/core/debounce.test.ts:5-13` is typical.
- One test passes options before the body: `test/core/manifest-runner-contract.test.ts:42`,
  `{ skip: !process.env.PJX_PYTHON && "..." }`.
- Tables are local `const cases` arrays looped in the body (`test/core/manifest-runner.test.ts:55-71`).
- Tests are generated in a top-level loop: `test/core/format-goldens.test.ts:19-27`, `test(\`golden: ${...}\`)`.
- `test/editor/suite/*.test.ts` use mocha's `suite`/`test` globals and import no `node:test`.
- Every assertion goes through `node:assert/strict` or `node:assert`.

```yaml
# The test runner node:test, as a profile names it with `testing: node-test`: Node's own runner, run with
# `node --test`. A test file is named <name>.test.<ending>. A test is declared by a call of test or it (or the
# default export, test, imported by default), its title the first argument and its body the last, so that an options
# object between them (`{ skip: ... }`) is no body; describe and suite group tests and declare none, and a test a
# context declares (`t.test(...)`) is not read. What skips or marks a test to do is its .skip and .todo, on any of
# them; the options `{ skip }` and `{ todo }` and `t.skip()` are not counted. A table is a loop of the test's body
# over an array literal, or a top-level const, of rows that are arrays, the id at position 0. It builds no mock with
# a spec, so it gives no mocks.
files: ["*.test.ts", "*.test.mts", "*.test.cts", "*.test.tsx"]
declared:
  - call: ["node:test#test", "node:test#it", "node:test#default",
           "node:test#test.only", "node:test#it.only", "node:test#test.skip", "node:test#it.skip",
           "node:test#test.todo", "node:test#it.todo", "node:test#default.only", "node:test#default.skip",
           "node:test#default.todo"]
    title: {position: 0}
    body: {position: -1}
skips: ["node:test#test.skip", "node:test#it.skip", "node:test#test.todo", "node:test#it.todo",
        "node:test#describe.skip", "node:test#suite.skip", "node:test#describe.todo", "node:test#suite.todo",
        "node:test#default.skip", "node:test#default.todo"]
tables:
  - loop: true
    columns_from: bound
    row: literal
    id: {position: 0}
```

Corrected during implementation: `declared[0].call` also lists `node:test#default.only`, `default.skip` and
`default.todo`, so that `test.skip(...)` on a default import declares a test, as `test.skip(...)` on a named one
does.

Under `language: python` the preset is refused at `testing.declared.0.call`, because Python supplies no `test.call`.
That is right: a wired test pins it. The `default` steps follow from section 4.2: a default import binds `default`.

## 6. The pjx-ls profile

Write it to `/home/mtts/Code/pjx-ls/architecture.yaml` and leave it uncommitted. pjx-ls moves fast (`src/` was
reorganised in the last commits), so the builder re-runs the import scan before writing. Below it is grounded in
3fb8a9c.

### 6.1 What pjx-ls imports (scanned with a regex over every `import`/`export ... from`/`require`/`import()`)

| Files | Import |
|---|---|
| `src/core/*.ts` (15 files) | only `./*.ts` and `node:child_process` (`manifest-runner.ts:1`) |
| `src/vscode/*.ts` (11 files) | `../core/*.ts`, `./*.ts`, `vscode`, `node:fs`, `node:path` |
| `src/extension.ts` | `./vscode/*.ts` (10 files), `vscode` |

No file imports up the chain (core never imports vscode or `vscode`), and there are no `export *` or `export ... from`.
Fourteen files use `type` imports. `test/core/*.test.ts` and `test/vscode/config.test.ts` reach the app as
`../../src/<part>/x.ts`. `test/editor/suite/view.test.ts` reaches `../../../src/core/virtual-html.ts`.
`test/grammar/*`, `test/scripts/*` and `test/architecture.test.ts` import nothing of the app.
`test/grammar/tokenize.ts:2,7` uses `createRequire` from `node:module`.

### 6.2 The profile

```yaml
# The layout of pjx-ls: pure logic in core/, thin VS Code adapters in vscode/, and extension.ts, whose activate()
# creates the shared services and registers each vscode/ feature. Check it from this folder with:
#   xarch profile check architecture.yaml
#   xarch check --app src --tests test --profile architecture.yaml
name: pjx-ls
language: typescript
testing: node-test

never:
  ambient: ["globalThis#process", "globalThis#console", "globalThis#Date.now"]

parts:
  core/:
    role: what the extension knows of a .pjx file, a manifest and an interpreter, as plain functions and classes
    litmus: >-
      Can it be unit tested with node --test alone, with no editor running? If yes, it goes here, and it imports
      only core/ and node: modules, never vscode. If it needs a vscode type, an event or a provider, it belongs in
      vscode/, which hands core/ plain values.
    imports:
      libraries: []
    uses:
      never: ambient
    tests: unit
  vscode/:
    role: thin adapters that turn core/'s answers into VS Code providers, commands, diagnostics and status
    litmus: >-
      Does it register with or call the vscode API? If yes, it goes here, kept to converting types and wiring
      events, one file per editor feature. A rule that could be tested without the editor belongs in core/.
    imports:
      may: [parts.core]
      libraries: [vscode]
    tests: unit
  extension.ts:
    role: "wiring: activate() creates the shared services and registers each vscode/ feature"
    litmus: Does it create a shared service or register a vscode/ feature at activation? If not, it belongs in vscode/.
    imports:
      may: [parts.vscode]
      libraries: [vscode]
    untested: its tests run inside the editor (test/editor), a tier of its own folder

layers: {inward: [core, vscode, extension]}

tiers:
  unit:
    proves: a rule of core/, or a vscode/ file that needs no editor, called directly
    litmus: Does it run under node --test alone and call one part's own code?
  editor:
    proves: the extension as VS Code runs it, through the editor's test runner
    litmus: Does it need a running VS Code instance?
    folder: editor
    imports: {may: [parts.core]}
  grammar:
    proves: the TextMate grammar in syntaxes/ tokenizes as recorded
    litmus: Does it tokenize text with the grammar files, importing no code of src/?
    folder: grammar
    imports: {may: []}
  scripts:
    proves: the repository's scripts
    litmus: Does it run a script of scripts/?
    folder: scripts
    imports: {may: []}

guards:
  closed-tree: {}
  no-duplicates: {min_statements: 4}
  dead-code: {tests_only: true}

fakes: {folder: fakes, for: [core]}
```

*Corrected during implementation:* the profile gains `fakes: {folder: fakes, for: [core]}` (after `tiers`, before
`guards`), because `dead-code` requires `fakes` to load.

Choices made here (the user kept `never: ambient` and `dead-code.tests_only`, section 10):

- **`core` gets `libraries: []`.** "Core never imports vscode" becomes a `libraries` finding with a fix.
  `node:child_process` stays allowed, since the old litmus allows `node:` modules.
- **`never: ambient` on core is new.** It shows the reader's scoping (`manifest-runner.ts:62` binds a local
  `process`), and it reports the two clock reads in core. Drop `globalThis#Date.now` if those reads are wanted there.
- **`dead-code: {tests_only: true}` is new and noisy on purpose.** Its findings are weak (they fail only `--strict`).
  It lists exports no other file of the app names.
- **`test/architecture.test.ts` is left in no tier.** Its rules are this profile now, so the finding says it can go.
- **`unit` keeps no `folder`.** Tests mirror `src/core/` and `src/vscode/` through `test/core/` and `test/vscode/`.

### 6.3 What `xarch check --app src --tests test --profile architecture.yaml` should report

The builder verifies each line against the source. A difference is either a reader bug or a wrong prediction, and gets
written down which.

- **`syntax`, `structure`, `may-import`, `libraries`, `closed-tree`: nothing.** The tables in 6.1 show no
  violation, `src/` holds exactly `core/`, `vscode/` and `extension.ts`, and type-only imports are imports like any
  other.
- **`never-use`: 2 violations,** `src/core/manifest-session.ts:89` and `:92` (`Date.now()`). There are none at
  `src/core/manifest-runner.ts:62-71`; a finding there means the reader misreads the local `process`.
- **`tiers`: 1 violation.** `test/architecture.test.ts` lies in no tier.
- **`no-duplicates`: not predicted.** Likely candidates are the `register*` functions of `src/vscode/*`. Each finding
  is to be read by hand.
- **`dead-code` (weak):**
  - Public classes and top-level functions no other file of `src/` names. A regex scan finds these candidates:
    `regions.ts` Block, Attribute, BlockError, BlockKeyword, Embedded, Region; `manifest-runner.ts` Exit, Process,
    Failure, FailureKind; `python-discovery.ts` Lookups; `manifest-session.ts` SessionOptions; `vscode/config.ts`
    TemplateDocumentLike; `block-opener.ts` strayBraceAfterBlockOpener, Keystroke; `manifest.ts` ClassInfo,
    LiteralValue, Member; `pjx-features.ts` Definition, NameItem, Target; `slots.ts` ParsedDoubleQuoted;
    `extension.ts` deactivate.
  - Type aliases that are unions or function types are no classes, so some of these drop out. Constants are not read.
  - Interfaces with methods that no other file names are reported as ports no other file names.
    *Corrected during implementation:* none is. TypeScript matches types by their shape (4.5, a port used by its
    shape), and each of these is either not exported or referred to by what its own file exports, as are every one of
    the interfaces and object types above, so `tests_only` lists only `strayBraceAfterBlockOpener` and `deactivate`.
  - `deactivate` is called by VS Code, so a `known:` entry cannot accept it (known needs a test to name it). It stays
    weak. *Corrected during implementation:* a profile may now declare it under `guards.dead-code.entry_points`
    (`[extension.ts:deactivate]`), a public name something outside the app calls, which needs no test and is named in
    the enforcement section instead; the corpus profile (6.2) keeps the design's profile and does not declare it, so
    the corpus still records `deactivate` as weak. *Corrected during implementation:* `activate` is no dead code: `vscode/python-env.ts` and
    `vscode/virtual-documents.ts` name it as a property (`extension.activate()`).
- **Enforcement section:**
  - `dynamic`: `test/grammar/tokenize.ts:7`.
  - `approximate`: none. The partial facts (`syntax`, `import.type_only`, `callback`, `function.asserts`) are read
    by no key this profile sets: `syntax` is always on and is no key, `no-callbacks` and `scenario-coverage` are off.
  - `unresolved`: none.
  - `ungoverned`: none.
  - `skipped`: none (the one skip is an options object).
- **Overall:** non-zero exit for the 6 violations (the vendored corpus json has 6 `V` rows: the 2 `never-use`, the 1
  `tiers` and 3 `dead-code` findings that report `Process`, `SessionOptions` and `Lookups`, core's interfaces of
  function-typed properties that no other file names, as ports nothing else names). *Corrected during implementation:*
  this was 3. *Corrected again during implementation:* the 3 `dead-code` findings are gone (4.5, a port used by its
  shape), so the corpus json has 3 `V` rows, and its `W` rows are `strayBraceAfterBlockOpener` and `deactivate`.
  `--strict` also fails on the weak dead-code findings and the one
  `dynamic`. Nothing of xarch's own stands in the way: every key the profile sets reads only exact facts. So
  `--strict` passes once pjx-ls fixes or accepts its own findings, which is the goal the user set. Making pjx-ls pass
  is not this scope.

## 7. Reader selection and the missing extra

- **Wiring.** `build_controllers` (`wiring.py:180-195`) builds `trees = SourceTrees({reader.LANGUAGE: reader(fs,
  _cache(environment), CODE) for reader in READERS})` and passes it wherever `tree` goes today, including
  `_build_reader` (spec's `ExampleReader`). `_build_architectures` (`:116-118`) does the same.
- **Choosing a reader.** A profile names its language with `language:` (default `python`, A4/3.7). Spec fills
  `CheckedLanguage.name` with it. Every `read`/`parsed` call passes `language=...`, and `SourceTrees` hands the call to
  that reader. Methods that do not depend on the language (`absent`, `paths`, `existing`, `text`, `resolved`) go to
  any reader, the first by name.
- **A language with no reader** (a data file with no reader class) is refused when it is read. The dispatcher raises
  `ReaderUnavailable(language, hint)`, a new `DomainError` in `rules/domain/errors.py`. It reaches the CLI as
  `CheckRefused` (`rules/application/controller.py:61-62`). The language-seam test asserts that every data file under
  `presets/language/` names a `LANGUAGE` some reader declares.
- **The extra is not installed.** `TreeSitterSourceTree` imports `tree_sitter` and `tree_sitter_typescript` lazily,
  at its first `read`/`parsed`. On `ImportError` it raises `ReaderUnavailable` with its own hint (only the adapter
  names the extra):

  ```
  error: the profile's language, typescript, needs its reader, which is not installed: install xarch with the extra, `uv tool install 'xarch[typescript] @ git+https://github.com/paulomtts/xarch'` or `pip install 'xarch[typescript] @ git+https://github.com/paulomtts/xarch'`
  ```

  *Corrected during implementation:* every refusal prints as `error: {why}` (`cli/reports/refusal_report.py`), not
  `xarch: ...`, and the hint the adapter gives names the repository (`@ git+https://github.com/paulomtts/xarch`),
  since the package is installed from it. This is the text an installed wheel prints (exit code 2).

  The exit code is the one `CheckRefused` gives. `xarch profile check` on a TypeScript profile with examples raises
  the same error, through `ExampleReader`. Profiles that are only listed or explained never build the parser.
- **Packaging.** In `pyproject.toml`:
  - `[project.optional-dependencies] typescript = ["tree-sitter>=0.27", "tree-sitter-typescript>=0.23"]`.
  - The dev group adds the same two, so the whole suite runs in CI.
  - The lock is updated.
- **xarch's own profile.** `architecture.yaml` adds `tree_sitter` and `tree_sitter_typescript` to the adapters'
  `libraries` (line 111) **only**, not to `reserved` (lines 279-281).
  - **Checked:** `reserved` takes standard-library modules alone. `reserved_modules`
    (`spec/application/logic/profile_checks.py:936-937`) refuses any other name ("is not in the Python standard
    library: an outside package ..."), which is why `ast` and `tokenize` are there.
  - **Why that is enough:** an outside package is already allowed only in the parts whose `libraries` list it
    (`expansion.py:26-47`). Listing tree-sitter on the adapters alone keeps it out of every other part, and the seam
    test (E2) keeps it in the one adapter file.
  - `docs.example_notes` adds the new adapter.

## 8. Testing strategy (xarch's tiers, `architecture.yaml:283-338`)

- **unit** (`tests/modules/rules/adapters/`, mirroring the adapter):
  - `test_tree_sitter_source_tree*.py`, split by fact group the way `test_fs_source_tree_*.py` are: `_imports`,
    `_scopes`, `_classes`, `_functions`, `_tests`, `_comments`, `_cache`. Each is a table of a small TypeScript snippet
    and the facts it gives, one row per case, `plain_tables` holding (no branch in a table test). Rows cover every
    case section 4 names, including each partial grade's miss (the case the note says it misses gives the stated
    answer).
  - Two scope tests stand out: the shadowing trap in a pjx-ls shape (`const process = spawn(); process.kill()`), and
    types vs values (`interface X` plus `const X`).
  - The `.js` → `.ts` mapping, an extensionless import, `index.ts`, out-of-root to absolute (B4), above-project to
    unresolved, `#x` to unresolved, and `import(expr)` to unresolved.
  - `test_source_trees.py`: the dispatcher picks by language, and refuses an unknown one with `ReaderUnavailable`.
  - A missing-extra test: the adapter is built with an import function that raises `ImportError` (injected through
    its constructor, so no `sys.modules` patching and no `pytest.importorskip`, which the pytest preset counts as a
    skip). It asserts the message.
  - `tests/kernel/logic/`: B1 (a relative import with `names=None`).
  - `tests/platform/test_jsonc.py`: line and block comments outside strings (a `//` inside a string kept), trailing
    commas in objects and arrays, a refusal as `ValueError`.
  - `test_tree_sitter_source_tree_settings.py`: section 4.4 on a fake file system, one row per rule. Rows cover:
    nearest tsconfig, no higher than the project folder; `extends` string and list, relative and package, merge order;
    `paths` replaced whole; `baseUrl` and paths targets read from their own config's folder; longest prefix; exact
    key over pattern; first target that exists; `baseUrl` alone; `imports` conditions order; a self-reference;
    unfollowable chain to every bare import unresolved; `parsed(text)` reading no settings.
  - `tests/modules/rules/application/logic/`: `{path}` in `importing` (B5), and the negative position (F1) where spec
    parses it.
- **unit, parity** (`tests/modules/rules/adapters/test_reader_parity.py`): a table of equivalent Python and TypeScript
  texts. Each row asserts the same neutral answer from both readers:
  - an import of a sibling file and a test's import of the app give the same target steps;
  - a class with two typed fields gives the same `fields` and `types` (names only);
  - an interface with one method and a `Protocol` with one method are both interfaces;
  - a frozen dataclass and a class of all-`readonly` fields are both immutable records;
  - a function with one `if` gives `blocks == ("if",)`;
  - a comment's span;
  - a method that forwards to `this.repo.get(a)` / `self.repo.get(a)` forwards to the same callee;
  - two bodies that differ only in local names share a shape *within* each language.

  Facts whose meaning differs (`call.keywords`, `receiver`, shape values across languages) are not compared, and the
  file's docstring says why.
- **integration**: none new. The services' tests already run on `FakeSourceTree`, which gains `language` and
  `builtins`.
- **wired** (`tests/bootstrap/`):
  - `test_typescript_app.py`: small TypeScript projects written in `tmp_path` through `build_controllers()`. Each
    rule fires on TypeScript (`may-import`, `libraries`, `never-use`, `tiers`, `package-only` through `index.ts`,
    `closed-tree`, `dead-code`), plus `xarch where` on a `.ts` path and `xarch profile explain` under
    `language: typescript` (the `needs:` grades).
  - `test_typescript_settings.py`: projects in `tmp_path` whose tsconfig and package.json exercise 4.4 through
    `xarch check`. Cases:
    - a `paths` alias across parts gives a `may-import` finding at the alias line;
    - an `extends` chain with `paths` in the base;
    - an `extends` that names a package present in `node_modules`, and one absent (every bare import unresolved);
    - a `#` import to a `./src/*.ts` target, and one to `./dist/*.js` (unresolved);
    - a self-reference by package name;
    - JSONC with comments and trailing commas;
    - an edited tsconfig read afresh through the cache.
  - `test_presets.py` or a new file: `testing: node-test` loads under typescript, and is refused under python at
    `testing.declared.0.call`. `typescript.yaml` loads.
  - **The vendored pjx-ls corpus**, following `test_recorded_corpora.py`:
    - `tests/bootstrap/corpora/pjx-ls-3fb8a9c.tar.xz`, from `git archive 3fb8a9c` (MIT, same author; the archive
      keeps LICENSE). The minimal slice that covers the profile: `src/` (27 files, about 2.8k lines),
      `test/core/debounce.test.ts`, `test/core/manifest-runner.test.ts` (local table loop),
      `test/core/manifest-runner-contract.test.ts` (options-object skip, body at the end), `test/core/fixture.ts`,
      `test/vscode/config.test.ts`, `test/editor/suite/view.test.ts` (`../../../src`), `test/grammar/tokenize.ts`
      (createRequire), `test/architecture.test.ts` (in no tier), `tsconfig.json`, `package.json`.
    - `pjx-ls-3fb8a9c.yaml`: the profile of 6.2.
    - `pjx-ls-3fb8a9c.json`: the findings, as `test_recorded_corpora.py` records them (`[kind, rule, file, line,
      message, fix]`). It also records the enforcement lists the corpus test asserts: `dynamic`
      `[test/grammar/tokenize.ts:7]`, and `approximate`, `unresolved` and `ungoverned` each `[]`. The empty
      `approximate` and `unresolved` are the corpus's proof that the grades in 5.1 let `--strict` turn on pjx-ls's
      own findings alone. The archive keeps `tsconfig.json` and `package.json`, so the reader really reads them there:
      a tsconfig with `module: NodeNext` and no `paths`, and a package.json with no `imports`.
    - Since no oracle reads TypeScript, the json is **written by hand from section 6.3 and reviewed line by line
      against the source**, never dumped from the code under test (the corpus file's own rule,
      `test_recorded_corpora.py:15-34`). Its module docstring says so.
    - Tarred `.ts` files are not loose files below `tests/`, so xarch's own check is unaffected.
- **guard** (`tests/architecture/`):
  - `test_language_seam.py` with the changes of 3.5. `LANGUAGES` picks `typescript.yaml` up by itself, so every guard
    test parametrizes over both languages.
  - A test that each language file names a reader (section 7).
  - `test_self_check.py`: `xarch check --strict` on xarch stays green. In particular: the new adapter is reached by a
    unit test (`dead-code.untested`), copies nothing of the Python reader (`no-duplicates`), has no `#` comments
    (`no-comments`), and imports `platform/` or a contract (`adapters.imports.must`: the `FileSystem` it reads
    through).
  - `test_readme.py` and `test_changelog.py` keep passing after section 9.

## 9. Docs and changelog

- **README.md, the `language` section (lines 262-296 and 329-346):**
  - `python` is the default, and `typescript` is the second language, installed with the extra.
  - The outside-name form with `member: "#"` (`node:fs#readFileSync`, `globalThis#Date.now`).
  - What the TypeScript reader supplies partly (the four notes of 5.1: `syntax`, `import.type_only`, `callback`, `function.asserts`) and leaves out (`call.keywords`,
    `function.tables.decorator`, `function.tables.call`).
  - How imports resolve: relative with `.js` → `.ts`, `index.ts`, and a test's import of the app; then tsconfig
    `extends`/`baseUrl`/`paths` and package.json `imports` and self-reference, and what stays `unresolved` (4.4).
  - The `{path}` form of `importing`.
  - Negative positions in `testing.declared[].body`.
  - `testing: node-test`.
  - The paragraph that says the table forms were "proved without a TypeScript reader" (line 337) stays true; add that
    the call form of a test is now read by one.
- **README, "What check checks" and the enforcement section:** "Python file" becomes "source file" (D7).
  `tests/architecture/test_readme.py` may pin some of these lines.
- **README, Install:** `uv tool install 'xarch[typescript]'`.
- **CHANGELOG.md, `## [Unreleased]`:**
  - **Added:** the TypeScript reader (`language: typescript`, extra `xarch[typescript]`), which follows imports
    through tsconfig `extends`/`baseUrl`/`paths` and package.json `imports`; `testing: node-test`;
    `importing`'s `{path}`; negative positions for a test form's title and body; the language's name and builtins
    handed to the reader.
  - **Changed:** `file_types.yaml` no longer lists `.ts`, which TypeScript's data file now names.
  - **Fixed:** a relative import that takes a module whole is read from the importing file's folder (B1).
  - No breaking change for Python profiles. If the builder finds one, it goes under Breaking changes first, as the
    changelog test requires (31e08b45).

## 10. Decided

The user ruled on the three open questions (2026-11-26):

1. **tsconfig paths: read them now.** The reader resolves tsconfig `extends`, `baseUrl` and `paths` (with `*`), and
   package.json `imports` and self-reference, with NodeNext's `.js` → `.ts` (section 4.4). JSONC is parsed in
   `platform/jsonc.py`. `import.resolved` is graded exact, because whatever stays unfollowed is listed `unresolved`,
   never misread. The goal is that `--strict` can pass on pjx-ls; it is then blocked only by pjx-ls's own findings
   (6.3).
2. **Interfaces: confirmed.** An interface with a method or a call signature is a port; one with fields only is a
   record (4.5).
3. **pjx-ls profile: keep both.** `never: ambient` on `core/` and `dead-code.tests_only` stay (6.2).

From the builder review:

- `ticked_pattern` indexes `data['private']`; it builds that alternative only when given (E8).
- tree-sitter goes in the adapters' `libraries` only, since `reserved` is for standard-library names. Verified at
  `profile_checks.py:936-937` (section 7).

Settled as builder's call or mine, listed so nothing is silently decided:

- `index.ts` is a package file (D2).
- `node:` normalisation (C3).
- `import(expr)` becomes unresolved (4.2).
- `ns[expr]` is written as `Reflect.get` (4.5).
- A top-level `const f = () => ...` is a function.
- `this` is the receiver in `signature` and `parameters`.
- `nothing` excludes `never`.
- No `cache`.
- The test-file patterns.
- Project settings (4.4):
  - the nearest tsconfig governs every file below it (`include`/`files`/`exclude` not read);
  - a package `extends` is followed only through `node_modules/<target>` or `<package>/tsconfig.json`, never an
    `exports` map;
  - an unfollowable chain marks every bare import it governs unresolved;
  - `imports` conditions are walked in the object's own key order, taking `types`, `import`, `node` and `default`
    (corrected during implementation from a fixed order);
  - `rootDirs`, `moduleSuffixes`, project references and outside packages' `exports`/`typesVersions` are not read;
  - the settings are found by the adapter itself, with no port change (A6);
  - JSONC goes in `platform/`.
- The adapter's name and whether it is one file or a seam folder (builder's call).
- The shared read cache's module name (builder's call).
