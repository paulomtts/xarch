# Changelog

All notable changes to this project are written here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [0.5.0] - 2026-12-10

### Breaking changes

- `shared` reads a relative import (`from ..kernel.ids import make`) from the importing file's folder. Before, `xarch
  check` stopped with a `TypeError` on the first relative import of a file `shared` reads, so a project with `shared`
  on and a relative import got no report at all. Now the check runs, and a relative import that breaks a part's
  `shared` rule is reported as a `shared` violation: on an unchanged codebase, findings can appear where the run
  used to fail. A project with no relative import, or with `shared` off, sees no change.
- The JSON document of `xarch check` has a new key, `enforcement.entry_points` (always present, empty without
  `guards.dead-code.entry_points`), and each `enforcement.unresolved` item a new field, `why` (`null` for every
  Python import). A consumer that refuses unknown keys must accept them.

Every other change in this release acts only on TypeScript or on keys a profile must write to use them: under
`language: python` with no new key written, no other finding appears or disappears.

### Added

- The reader of a profile's language is handed the language's name and the names it binds without an import (from its
  data file's `standard.builtins`, or the interpreter), so that a language whose reader cannot ask its own runtime
  reads them too. Python's reader reads its own, and nothing it finds changes.
- A test form's `title` and `body` take a negative `position`, counted from the end (`body: {position: -1}`).
- A language's `importing` may write `{path}`, the imported file's path from the importing one, instead of `{dotted}`;
  its other text is kept as written, braces included.
- `language: typescript`: a reader of `.ts`, `.tsx`, `.mts` and `.cts` files built on tree-sitter, installed with the
  extra `xarch[typescript]`; without the extra a TypeScript profile is refused, saying how to install it. It follows
  imports through tsconfig `extends`, `baseUrl` and `paths` and package.json `imports` and self-reference, and lists
  every import it cannot follow as tsc would as `unresolved`.
- An import carries the field `unresolved` when its reader could not follow it, a filter a check may keep or skip;
  `imports.libraries` skips such an import, which names no package and is listed in the enforcement section instead.
  Python's reader marks only a relative import it cannot follow as unresolved, so no Python finding changes.
- The fact `names-mentioned` of a file of the app also holds each declaration of the app the file imports by a name
  its own file exports it under other than its own (TypeScript's `export default function a`, `export { a as b }`),
  by its own name, followed through any file of the app that passes it on, an index file or not, by name or with
  every name of a module (an `export * from "./a"` barrel, which the TypeScript reader marks as withholding
  `default`, so a default export is not passed on through it, as tsc does not; a default with no name of its own,
  `export default {...}` or `export default class {}`, is named only by an import that resolves to it, through
  barrels too, or by an import that takes its file whole (`import * as m`, `await import("./m")`, `require`,
  `export * as ns from`, and however far through a file that does), never by another file spelling `default` or
  importing another file's default; a name passed on or
  exported under another (`export { S5 as DEFAULT5 } from "./p5"`, `import { make3 as m3 }` then
  `export { m3 as build3 }`) is followed to the declaration it names; a declaration of the barrel's own
  of that name shadows the name, as in tsc, so `import { b } from "./all"` names `all.ts`'s own `b`, not an `a`
  that `a.ts` exports as `b`), so `dead-code.tests_only` no longer lists such a declaration; `import-to-definition` still follows only package files, as before. Python's reader
  writes no such export, so no Python finding changes.
- `testing: node-test`, a preset for Node's own test runner.
- A language's data file may say `names_files: false`, that a name an import takes is never a file of the module's
  folder, as TypeScript's does: `import { a } from "./core"` takes a from `core/index.ts` though `core/a.ts` exists.
  Left out it is true, as Python's `from m import n` imports `m/n.py`, so no Python finding changes.
- A language's data file may say `structural: true`, that its types match by their shape and another file names a
  declaration only when its own file exports it, as TypeScript's does. `dead-code` then takes as a port only an
  interface its file exports, and a port, and for `tests_only` an interface or object type, is used too when the surface
  of a public declaration of its own file reaches it (a parameter, a return type, a property of an exported type, a type
  parameter's constraint or default, a protected or static member, an arrow a public field holds, a method of an
  exported object literal, an ambient declaration, the type arguments of a call or a `new` an exported const holds, what
  an exported default expression satisfies, a conditional or mapped type, an exported member of a namespace; never a
  body), and that declaration is itself used: another file of the app names it, by any name it is exported under,
  through barrels, the default included (the port's own file, package files and, for ports, the wiring aside), or
  `guards.dead-code.entry_points` lists it (an entry leads on to what its surface reaches; an entry that names an
  interface or object type itself accepts it for `tests_only`, as it accepts a function, and never excuses a port
  from the ports check). So another file that passes an object literal uses it without naming it,
  while an exported `Clock` that only an exported `const SYSTEM: Clock` nothing uses refers to is reported, and a chain
  of such types that nothing uses is reported whole, in one run. A test naming the declaration does not count, nor does
  an entry of `known`. The reader says only what each declaration of the top level refers to (`SourceFile.surface`); the
  engine works out what that reaches once per file, each declaration's references read once, so a file of 3000
  interfaces that all refer to each other costs as much as one that refers to nothing. The filter `surfaced` says a
  class the surface of its file reaches from a public declaration that is no shape, or from a public shape it does not
  reach back. Left out it is false, and Python's reader says no surface, so no Python finding changes.
- `guards.dead-code.entry_points: [<file>:<name>, ...]`, the public names something outside the app calls (a
  framework or a host that runs it, such as an editor calling an extension's `deactivate`), which `tests_only` no
  longer lists though no test names them; every `xarch check` names each in its enforcement section
  (`entry_points:`, and `entry_points` in the JSON document), `profile check` lists an entry the compared profile does
  not hold as looser, and an entry whose file defines no such public class or top-level function, or whose name
  another file of the app names, is listed as `weak`, as is one, here and in `known`, that the surface of what its
  file exports that another file names reaches, which says so (where it said another file names it, or the app
  calls it). It needs `tests_only: true`, and a name may not be in it and in
  `known` both. What `known` means is unchanged.
- A key that reads a keyword argument (`title`, `body` or a row `id` by `keyword`, a mock spec by `keyword`) needs
  `call.keywords`, and is refused at that entry under a language whose reader does not supply it, such as TypeScript;
  Python supplies it, so no Python profile changes. `profile explain testing.preset` names in its example a preset
  that loads under the language.

### Changed

- The README installs xarch from PyPI (`uv tool install xarch`, `uv tool install 'xarch[typescript]'`), where it
  said xarch was not on PyPI and installed it from the repository.
- `file_types.yaml` no longer lists `.ts`: TypeScript's own data file names it, so the docs of a Python app still fence
  a quoted `.ts` file as `typescript`.

### Fixed

- A relative import that takes a module whole (`names` none) is read from the importing file's folder, as one that takes
  names is; no reader of Python writes one, so no Python finding changes.
- A TypeScript settings file that cannot be followed (a tsconfig of the `extends` chain or the nearest package.json
  that does not parse as JSONC, holds what tsc does not read, is not found, or makes a cycle) is named: each import it
  leaves unresolved says, after its module, which file and why (`... names no file of the app: the settings that
  govern its file cannot be followed: tsconfig.json does not parse as JSONC: ...`), and the JSON document's
  `unresolved` items carry it as `why`, `null` for an import whose reader says no more, as Python's never does.
- A TypeScript relative import that finds no file is named by what it writes: its `..` steps are taken where they are
  written (`./a/../b` is `b`, and `../x/../../b` climbs two folders to `b`, where both read as `a.b` and `x.b`), and a
  compiled ending is read as the file it stands for (`./gone.js` is `gone`, as a `./config.js` found is `config`),
  a declaration file's as the module it declares (`./gone.d.ts` is `gone`, where it read as `gone.d`), any other
  ending kept.
- `shared` no longer stops with an error on a relative import (`from ..kernel.ids import make`, or TypeScript's
  `import { a } from "../core/a.ts"`): it reads the import from the importing file's folder, as the other checks do.

## [0.4.1] - 2026-12-09

### Added

- `fakes.only: [<file below the app>:<port>, ...]` names the read ports that alone need a fake, such as the edges a
  project fakes (a clock, a process, git), so the tests of its other ports run the real code. Left out, every read
  port needs a fake, as before. With it, `stand-ins` reports a read port with no fake only when an entry names it; a
  fake of a port it does not name is not refused, and a mock of a read port is still a violation, named or not. An
  entry whose file is no file of the app, whose file defines no port of that name in a part `fakes.for` names, or
  whose port is fire-only or has no methods is a `stand-ins` violation at that file (an entry that writes the app
  folder's name first is told to write its path below the app), so the list cannot rot. `xarch profile check` refuses
  a value that is no list, an entry not written `<file below the app>:<port>` and one listed twice; `xarch profile
  explain fakes.only` says it; the generated docs' stand-ins line names the ports it lists; and a custom profile that
  writes it where the profile it is compared with does not, or drops an entry of the other's, is listed as looser
  (`fakes.only`) in the enforcement section of `xarch check`.

### Changed

- `xarch profile explain` with no key names the key of `structure` in its line (`what the layout accepts one by one:
  accepted`), as it does those of `cycles`, and leaves `structure.accepted` to `xarch profile explain structure`, so
  the whole format, `fakes.only` with it, still fits one screen of 100 lines.

## [0.4.0] - 2026-11-26

### Breaking changes

- A part written as a package file (`application/__init__.py`, with no part on `application/`) holds that file
  only. Before, it took every loose file and subfolder of its folder, so `xarch where application/pricing.py`
  answered that part and `closed-tree` said nothing. Now such a file belongs to the part around its folder when there
  is one, else to no part: `where` says it is ungoverned and `closed-tree`, when on, reports it. A file the layout
  names beside the package file keeps its own part. This can make a profile that was valid invalid: a check on such
  a part that relied on the loose files falling to it (`where: [not package-file]`) now keeps nothing, so its flagged
  example is no longer found and `xarch profile check` refuses the profile. What to do: drop such a check, or rewrite
  it for the part that now holds those files (the part around the folder, or a part of their own the layout names);
  and expect `closed-tree` to report the loose files that now lie in no part, until the layout names them or they
  move. The bundled profiles write no such part, and their output is unchanged.

### Added

- The kinds `call`, `method-call` and `construction` carry the new field `positional`, from the new fact
  `call.positional` (Python's reader: exact): each positional argument a call passes that is a literal, by its place
  from 0, with its value as written, up to the first argument it unpacks; the new filter
  `passes-positional: <pattern>[=<text>]` reads it (`{passes-positional: "0=50"}` finds `q.limit(50)`). The language's
  `worked` templates gain `positional_call`, and `xarch profile explain filters.passes-positional` shows a worked
  example. The bundled profiles read nothing new.
- The quantifier `unique: <field> | {field: name | path | text, per: file | part | instance | all}`: a kept fact whose
  field a kept fact before it has, in the files compared together (grouped as `at_most`'s `per` groups them, `all`
  the default), in the order of the files and then of the facts, is a finding at its own line, and the new variable
  `{first}` says where the first is (`<file>:<line>`), so a check can say that class names are unique across the
  instances of a repeating folder or the app. Its findings are accepted by `checks.<id>.accepted` as any other. An
  unknown field, a field a kind read does not carry, an unknown key, a map with no `field`, and `{first}` in a check
  under another quantifier are refused at their address. `xarch profile explain quantifiers.unique` shows it with a
  worked example. The lists of slots and of quantifiers a refusal names now end with `unique`.
- `at_most` and `at_least` take a map `{count: <n>, per: file | part | instance | all}` besides a number, which counts
  the files of the scope together: each alone (`file`, the default, as a number counts), the files of each part (a test
  those of the parts its folder mirrors), of each instance of a repeating folder (a file in no instance with the files
  of its part in none), or every file of the scope (`all`). Under `at_most` each kept fact of a group after the count,
  in the order of the files and then of the facts, is a finding at its own line; under `at_least` a group that keeps
  fewer is one finding at line 0 of its first file; `{count}` says how many the group keeps. An unknown `per`, an
  unknown key or a map with no `count` is refused at its address, and `per` on a quantifier that does not count is
  refused. A count written as a number reads as before.
- A name pattern writes `?` for any one character and `|` between alternatives, beside `*` for any text, everywhere a
  pattern of names is written (an `imports.may` name pattern, `holds` names, the targets `name` and `text`, every
  filter that takes a pattern, a framework's test files and `function` forms), by one implementation the README
  documents once under "Name patterns": `*Row|*Row]|*Row,*` matches `UserRow` and `list[UserRow]` but not `RowId`,
  which `*Row*` matches. A framework's test file names and `function` forms are matched by it too rather than by the
  platform's file-name matching, so `[...]` there is no longer a set of characters. A pattern without `?` or `|`
  matches as before.
- A `call`, a `method-call` and a `construction` carry their `function`, the function of the top level or the method
  of a class of the top level they sit in, however deep (empty at the top level of the file), supplied by the reader as
  `call.function` (exact in Python); `{function}` says it, and an entry of `checks.<id>.accepted` that names
  `function: <name>` accepts the calls of that function alone, so another site in the same file is still a finding.
- The kind `import-to-definition` reads each import of the app as `import-into-app` does, but a name taken from a
  package file that only passes it on (takes it by an import of its own, under its name or another) is followed to the
  module that defines it, through each package file that passes it on, each once, so `must_not_reach` and
  `must_reach` (`through: import-to-definition`) can say a name defined in a file rather than in its package; a name
  the package file defines itself is read as before. The language's reader supplies the name an import binds each
  name it takes to (`import.aliases`, exact in Python). `import-into-app`, and so the bundled profiles, read as before.
- `counterparts: {<id>: {for, has, when, accepted, message, fix}}` says what lies with what, path by path: each match
  of `for` (a folder ending in `/`, else a file, below the app or `tests/<path>` below the tests), where every path of
  `when` matches too, with no match of `has` is a new `counterpart` finding at it. `<word>` binds the text of a step or
  part of one and stands for it in `has` and `when`; the word of a repeating folder at that folder's place binds only
  its instances, never a folder the layout names beside them; `*` is any text within a step, and several matches of
  `has` satisfy it. `accepted: [{path, why}, ...]` lists sources that need none, named in the enforcement section
  instead (JSON `enforcement.accepted_findings`), an entry that accepts nothing being a finding, and each entry the
  compared profile does not hold listed as looser (`counterparts.accepted`). Each counterpart is listed with how many
  sources it read (JSON `enforcement.counterparts`); one whose `for` matches nothing reads nothing and fails `--strict`
  (`strict_failures` key `vacuous`). A placeholder of `has` or `when` that `for` does not bind, two placeholders side
  by side in a step, or a `has` equal to `for` is refused when the profile loads. A profile without the key checks as
  before.
- `parts.<part>.litmus` and `tiers.<tier>.litmus` may be a list of entries, each a text or `{ask, label, mode}`:
  `label` a short name of its own among the entries (its position from 1 without it), `mode` `any` (the default, an
  alternative) or `all` (a condition). Code belongs when at least one `any` entry (when there is any) and every `all`
  entry answers yes. An entry is refused at its address for an empty text, a label another entry has, an unknown mode
  or an unknown key; `xarch profile explain parts.litmus.ask` (and `.label`, `.mode`) says each key. One text reads
  as before. The generated docs show a list's alternatives, then its conditions; `xarch where` lists each entry, and
  its JSON gives `litmus` as a list of `{ask, label, mode}` only when a list is written. A part that keeps none of the
  entries of the litmus list its compared profile gives it (by label; a litmus of one text is kept by any litmus, and
  counts as the entry labelled `1`) is looser under `litmus`, and fails `check --strict` as a dropped litmus does.
- `xarch review` asks a file of a part whose litmus is a list of two entries or more each entry as a yes-or-no
  question of its own, `litmus.<part>.<label>`, in the same request as placement's question, the text sent once, each
  answer kept under its own key. An entry answers yes at `evals.placement.yes_line` (0.5 unless written: a
  placeholder, not measured); what the entries say is advisory, a note on the file (`litmus note`, JSON
  `litmus.advisory` true): it never makes a file doubtful, which placement's question alone decides, since entries
  asked one by one were measured not to tell a part's files from the other parts'. Placement's question describes such
  a part by its entries joined; a part of one text, or of a list of one entry, is asked and read as before, so the
  answers kept stay valid. The reading and the dry run say each entry; JSON gains `placement.files[].litmus`,
  `question.litmus` and `requests[].questions`.
- `xarch baseline write [--reset]` records the violations a whole check finds now in `.xarch/baseline.json`, each
  keyed by rule, file and message (digits read alike) with a count; `check` then holds them back and reports only
  what the record does not hold, so a swap (one fixed, one added) is caught. A record above the code passes and says
  how far below it is, `--strict` fails on it until it is lowered (`strict_failures` key `baseline`), a write only
  lowers an existing record unless `--reset`, `check PATH ...` holds the record against the whole run first, and
  JSON gains `enforcement.baseline` when the file is there. With no file, `check` is unchanged.
- `tiers.<tier>.accepted: [{file, import, why}, ...]` accepts `tiers` findings one by one: a test of the tier, or one
  in no tier, and, if need be, what it imports (written as `imports.accepted` writes it); without `import`, every
  `tiers` finding of the file, that it lies in no tier included. A finding accepted is not reported, every `check`
  names it under `accepted:` (JSON `enforcement.accepted_findings`), and an entry that accepts nothing is a `tiers`
  finding, so the list can only shrink; each entry the compared tier does not hold is listed as looser
  (`tiers.accepted`).
- `structure: {accepted: [{path, why}, ...]}` accepts findings of the layout one by one: a folder or file a
  `structure` finding says is missing, by its path below the app, or `tests/<path>`, a folder below the tests a
  `test-tree` finding says mirrors nothing. A finding accepted is not reported, every `check` names it under
  `accepted:` (JSON `enforcement.accepted_findings`), and an entry that accepts nothing is a finding of its rule, so
  the list can only shrink; each entry the compared profile does not hold is listed as looser (`structure.accepted`).
- A check of the profile's own may accept findings one by one under `checks.<id>.accepted: [{file, why}, ...]`,
  each entry a file (below the app, `tests/<path>` below the tests root) and, if need be, the values the finding
  prints for some of the check's variables (`name: InvoiceClock`); with none, every finding of the check in the file.
  A finding accepted is not reported, every `check` names it under `accepted:` (JSON `enforcement.accepted_findings`
  when there is one), and an entry that accepts nothing is a finding of the check, so the list can only shrink. An
  entry naming a finding by its `line`, or by a variable the check does not have, is refused; each entry the compared
  profile's check does not hold is listed as looser (`checks.accepted`).
- The filter `extends: <pattern>` of a check of your own: a class derives from a class whose name the pattern matches,
  one of its bases or, however far, a base of a class the project defines (of the app or of the tests) that it derives
  from, each read through the import that binds it or as a class of its own file. The kind `class` carries the new
  field `bases`, which the new fact `class.bases` supplies (Python's reader: exact, naming each base by its last step
  as written, so that a class of the same file is followed too). A language's data file may give `worked`, the
  templates the code of the checks `profile explain` shows is written with (`subclass`, a class deriving from a base),
  so that the example of `filters.extends` is written in the language. The bundled profiles read nothing new.
- The quantifiers `at_most: <n>` and `at_least: <n>` of a check of your own count the facts it keeps in each file of
  its scope, alone (or, with `per`, above, in the files counted together): under `at_most` each kept fact after the
  n-th is a finding at its line, under `at_least` a file that keeps fewer is a finding at line 0; the variable
  `{count}` says how many the file keeps, and is refused in a check that does not count. The kind `file` carries the
  new field `lines`, from the new fact `file.lines` (Python's reader: exact), which the filter `longer-than: <n>` and
  the variable `{lines}` read. A filter's value may be written as a number. The bundled profiles read nothing new.
- The quantifier `must_not_reach` of a check of your own, the negation of `must_reach` written the same way (`targets`,
  `through`, `through_only`): a file of the scope that reaches a target, by a kept fact of its own or through the
  files its links lead to however far, is a finding at the line of its first step, and the new variable `{chain}`
  says the way (`app.store -> app.store.sql -> sqlalchemy`); a name taken from a package file leads through that
  package file to every file it imports. The bundled profiles read nothing new.
- The kind `function` carries the new fields `parameters` (each parameter in order: its name, its annotation as
  written, empty for none, and whether it has a default) and `returns` (its return annotation as written), from the
  new facts `function.parameters` and `function.return_annotation` (Python's reader: exact); the filters
  `has-parameter`, `parameter-has-default`, `parameter-annotated` and `returns-annotated` match them by a pattern, and
  the variables `{parameters}` and `{returns}` say them. The language's `worked` templates gain `function`,
  `defaulted`, `annotated`, `returning` and `keyword_call`. The bundled profiles read nothing new.
- The kinds `call`, `method-call` and `construction` carry the new field `arguments`, from the new fact
  `call.keywords` (Python's reader: exact): each keyword argument a call passes, by name, with its value as written
  when it is a literal; the filters `passes: <pattern>` and `passes-literal: <pattern>[=<text>]` read it (positional
  arguments that are literals are the field `positional`, above). The bundled profiles read nothing new.
- The kind `call` carries the field `name`, the last name of its callee, so the filter `named` and the target `name`
  apply to a call (they were refused there before). The bundled profiles read nothing new.
- `testing.shared: [<folder or file>, ...]` names test code below the tests root (such as `support`, `helpers.py`)
  that a test of any tier may import besides its own folder's; an entry overlapping a tier's `folder` or the fakes'
  folder is refused.
- `xarch check PATH ...` and `xarch check --files-from FILE|-` show only the violations of the files at or below
  the paths given, and only those decide the exit code; every check still runs on the whole app and its tests, none
  skipped, and a `partial:` line (JSON `partial: {paths, skipped_checks, elsewhere}`) names the paths, says no check
  was skipped and counts the violations of other files, so its OK never reads as the whole app's.
- `xarch hook claude [--command TEXT]` prints Claude Code hooks for `.claude/settings.json` and writes nothing:
  `PostToolUse` on `Edit|Write` runs `xarch check --files-from -` on the file written, `Stop` runs
  `xarch check --strict` (unless `stop_hook_active`); each hands the check's output back to the agent (exit 2) when
  it fails. The README says how to do the same with another agent's hooks.
- `.pre-commit-hooks.yaml` at the repository's root ships the pre-commit hook `xarch-check`: `xarch check` with the
  files staged as its paths, in one run; the README gives the `.pre-commit-config.yaml` snippet, and a local form
  running the project's own xarch.
- The reader keeps what it read of each file in a cache (`xarch/` in `$XDG_CACHE_HOME`, else `~/.cache`;
  `XARCH_CACHE_DIR` names another folder, empty switches it off), keyed by the file's text, how it is read, what
  its relative imports find on disk and xarch's own code: reading the tree was 87% of a check (about 11 s of 12.7 s
  on xarch's own 310 files), and with the cache warm a whole check takes about 1.5 s.
- `fakes.tiers: [<tier>, ...]` lets the tests of the tiers it lists import the fakes besides those of a tier that
  tests a part `fakes.for` names (such as a tier placed only by its `folder`); an unknown tier is refused.
- A tier's `folder` may lie inside another tier's (`unit` and `unit/meta`): a test has the tier of the deepest folder
  holding it, which is its own folder; only two tiers with the same folder are still refused.
- A check of your own (and a case of one) takes `per_line: [<variable>, ...]`: the findings of a file on one line
  that differ only in those variables are said as one, the first, each of them written as its values in the order
  found, joined by `, ` (a value found again written once). An unknown variable is refused at
  `checks.<id>.per_line`.
- The filter `type-only` of a check of your own: an import made only for the type checker, never when the code
  runs, which the reader says through the new fact `import.type_only` (Python's: an import in the body of
  `if TYPE_CHECKING:` or `if typing.TYPE_CHECKING:`, not its `else`); the kinds `import` and `imported-name` carry
  it, so a check may keep those imports (`keep: [type-only]`) or skip them (`keep: [not type-only]`). The bundled
  profiles read nothing new.
- A language's data file may list `dynamic_attributes`, the callables that read a member of an object by a name
  worked out when the code runs (Python's: `builtins.getattr`); a call of one whose first argument is a name an
  import binds (`getattr(t, "time")` after `import time as t`) is listed under `dynamic` in the enforcement section,
  so `--strict` fails on it, since `uses.never` cannot see which member it reads. A `getattr` of a parameter or an
  object is not listed. The README says, under `never`, what `uses.never` follows and what it does not.
- `optional: true` on a part, a folder or a file, says it may be left out: `structure` reports nothing for it where it
  is not there, in the app or in any instance of its repeating folder (a file only some instances hold), `new` and
  `init` do not make it, and where it is there its code is checked as any part's and what the layout puts in it is
  required. A part newly optional is listed as looser.
- `parts.<part>.imports.accepted: [{file, import, why}, ...]` names imports the part's `imports.may` does not allow
  that it accepts one by one, each with a reason (`import` a file or folder below the app, optionally `:<name>`):
  `may-import` does not report them, every `check` names them in its enforcement section (`accepted:`, and
  `enforcement.accepted` in JSON when there is one), and an entry that accepts nothing any more (its file gone, the
  import gone, or `imports.may` now allowing it) is a `may-import` violation, so the list can only shrink. An entry
  needs a reason and a file of its part. Each entry the compared profile does not hold is listed as looser. The new
  filter `target-accepted` says the same in a check of one's own.
- A chain of `layers` may be written as a map, `{parts: [...], types_only: true}`, so that an entry of a part's
  `imports.may` marked `types_only` naming a part after it no longer breaks the chain; layering stays strict by
  default, and a chain written as a list reads as before.
- `fakes.prefix` takes a list of starts besides one (`prefix: [InMemory, Fake]`): a fake may start with any of them,
  `stand-ins` and `dead-code` read each, a fix writes the first, and the new filter `fake-named` says the same in a
  check of one's own. A single start reads as before.
- `cycles: {accepted, left_out}` says what the `cycles` check accepts one by one. `accepted: [{group, why}, ...]`
  names groups by their nodes (each an instance of a repeating folder, or a folder the layout names beside them, by
  its path below the app): a group whose nodes are exactly an entry's is not reported, and the enforcement section
  names it instead (JSON `enforcement.accepted_findings`, key `cycles.accepted`). `left_out: [{path, why}, ...]`
  leaves a node out of the graph, such as a composition root that may import everything: a group is what is left
  without it, and the enforcement section names the node with the group it was in (key `cycles.left_out`). An entry
  that accepts nothing (no group is its group, its node in no cycle) is a `cycles` finding; a path that is no node is
  refused when the profile loads; each entry the compared profile does not hold is listed as looser
  (`cycles.accepted`, `cycles.left_out`); `xarch profile explain cycles` says each key. A profile without the key
  checks as before.
- `xarch baseline write --rule <rule>` writes the record of one rule alone: its violations recorded (with no record,
  or with `--reset`) or its keys lowered, every other rule's keys kept as they are; a rule that is neither one of
  `check`'s nor a check of the profile's own is refused (exit 2). JSON gains `rule` when it is given.
- A counterpart's `message` and `fix` may write `{for}`, the match, as they write `{source}`: the variable is named
  by the key it reads, as `{when}` is.
- `xarch where` says, in its text and its JSON, the counterparts that apply to a path (each with what the path
  needs there: `counterparts`, `{"id", "for", "has", "needs"}`), that a part is `optional` (`"optional": true` in
  `part`), and the imports a part's `imports.accepted` accepts in a file (`accepted_imports`, `{"import", "why"}`);
  `xarch profile explain --profile` lists the optional parts, the counterparts and the accepted imports, its JSON
  adding `optional`, `counterparts` and `accepted_imports`. Each is said only when the profile writes it, so the
  answers under the bundled profiles are as before.
- The comparison with another profile (`profile check`, the enforcement section) lists as looser a counterpart the
  compared profile writes and this one drops, by id (`counterparts`), and an `evals.placement.yes_line` other than
  the compared profile's, changed or left out (`evals.placement.yes_line`). The bundled profiles write neither, so
  their comparisons are as before.

### Changed

- An entry of `checks.<id>.accepted` is held against every fact a finding said once for several stands for
  (`once_per`, `per_line`), not only the first said: `name: dump` accepts the finding of a line that `per_line: [name]`
  says as `takes load, dump`, and the whole finding is accepted. An entry that named the first fact accepts what it
  accepted before.
- `xarch check --help` says everything `--strict` fails on: a counterpart that reads nothing beside a check of the
  profile's own, a part that keeps no entry of the litmus list the compared profile gives it, the guards of the
  anchor and every file of a chain of profile files, and a baseline that records more than is found, the violations
  it holds back not failed on; the README's list of what `--strict` fails on says the same.
- A check of the profile's own written under `may_not` that reads nothing is told so in words that fit it: nothing it
  keeps is there, so the project is clean of what it forbids when what it keeps is only that, else it should widen
  what it reads. Before, it was told it passes for want of anything to check, to widen what it reads or drop it,
  which fits a check that must find something. It still fails `--strict` as before.
- `xarch review` asks the other orders of placement's question of a file near its line together in one second
  request, each a named question (`placement.order-2`, `placement.order-3`) keeping its answer under the key it
  always had, so nothing cached is lost: a file near its line costs two requests instead of three, a file far from it
  one, as before. Only the questions not kept are sent, and offline reads what is kept. The header counts the answers asked and the requests sent apart, and JSON `sent.calls`
  counts requests, `sent.answers` (new) the answers asked.
- `may-import` reports one finding per import line and place: an import taking several names a part may not import
  is one finding whose message lists them (`not A, not B (pkg.mod.A, pkg.mod.B)` for a name pattern; the places
  once each for a part it may not import at all), in the text and in the JSON (`--format json`), where a violation's
  `message` lists them the same way. A line with a single name says what it said before.
- `cycles` reports one finding per group of instances that all reach each other (a strongly connected group),
  however many elementary cycles run through it, instead of one per elementary cycle: the message names the group's
  instances, how many dependencies run between them, and the dependencies to cut, each with its imports (once per
  file and line), and the finding is reported at the first import of the first of them. The dependencies to cut are
  those that go back in a greedy order of the group that leaves few imports going back (each dependency weighing as
  many imports as make it), so cutting them all leaves the group with no cycle. A project whose instances share a few
  back edges sees one finding per group, not one per path through them.
- The guard test `init` writes (`tests/architecture/test_rules.py`) runs `xarch check --strict`, and the `AGENTS.md`
  it writes tells an agent to run the same: a fresh project of either bundled profile, with a module, has no finding
  `--strict` fails on, so a weak finding (`holds`, `immutable`, `pass-through`, a file `dead-code`'s `untested` finds)
  now fails the project's test suite as soon as it appears instead of staying advice. The guard test is pinned, so a
  project written by 0.3.0 sees it listed as changed until it takes the new one.
- The `AGENTS.md` `init` writes no longer tells an agent to read `docs/project/architecture.md` and
  `docs/project/testing.md` (about 20k tokens) before changing anything: it points at `xarch where <path>`, the
  `fix:` lines of `xarch check` and the Placement order section, and names the two docs as reference, not required.
- The README's list of weak findings names every kind the enforcement section lists as `weak` (it left out `holds`,
  `immutable`, `dead-code`'s `untested` and `tests_only` findings, stale `known` entries and the `list` findings of a
  profile's own checks); the code was right.
- Known limit: the bundled `cli` profile's placement example set is not stable on every part (measured 26 Nov 2026:
  `modules/documents/domain/values.py` reads 0.25 to 0.38 on `kernel` against a line of 0.30, and the adapter example
  0.21 to 0.33 on `controller`), a limit of the examples and not of the checks; a part's own line under
  `evals.placement.lines` is the knob, and a part that reads low usually means its litmus does not describe its files.

### Fixed

- An eval of the profile's own whose answer is a choice no longer sends each order of its options as a request of
  its own: calibration asks an example both orders in one request, and a review asks what it reads the first order
  alone and the reversed one, in one more request, only when the first answer reads within 0.15 of the eval's line,
  as placement does; each answer is kept under the key it had, and a dry run names the orders each request carries
  (JSON `requests[].questions`).
- The README and `xarch profile explain quantifiers.at_most` say what a finding of `at_most` names: the fact after the
  n-th, by its own variables, which is what an entry of `checks.<id>.accepted` names too (an entry naming a fact
  within the limit accepts nothing), and that `{count}` is how many the file keeps, the same on each of its findings;
  a test accepts the reported fact by name.
- `import-into-app` carries `type-only` (the fact `import.type_only`), so `keep: [not type-only]` and
  `must_not_reach.through_only: [not type-only]` (or `must_reach`'s) are no longer refused on it: a check can skip the
  imports of the app made only for the type checker, and a closure can follow only those made when the code runs. The
  bundled profiles find what they found before.
- `keep: [interface]` and `keep: [immutable]` now hold in the examples `xarch profile check` runs: an example is read
  with the language's marks of an interface and of an immutable record, as `check` reads the project, so a flagged
  example declaring a `Protocol` (or a frozen dataclass) is found instead of being told the check finds nothing in it.
  The same holds of the files `xarch review` hands the checks to read (an eval's examples and the files it asks of).
- `never-use` follows a plain rebinding in the same file: after `from datetime import datetime as D` and
  `clock = D` (one bare name assigned to another, at module or function level, and nothing else binding `clock`
  there), `clock.now()` is a use of `datetime.datetime.now`. Nothing cleverer is followed.
- `xarch check` no longer prints the parser's `SyntaxWarning` lines on stderr (`<unknown>:1: SyntaxWarning: invalid
  escape sequence '\d'`) for the code it reads, a file with an invalid escape in a string or a string holding one;
  the warnings are about the user's code, not xarch's output.
- A file lying beside the instances of a repeating folder (`sql/engine.py` beside `sql/<store>/`) was read as an
  instance named after it, and a folder the layout names beside them (`adapters/web/` beside `adapters/<adapter>/`)
  as one too, or not, by the order of the parts: each gave false `may-import` and `cycles` findings and a wrong
  `where`. An instance is now a folder the layout does not name; such a file belongs to the part of its folder, or to
  its own part when the layout names it. `cycles` still holds a folder the layout names beside the instances in one
  graph with them, though it is no instance, so a loop through it (`adapters/mail` → `adapters/web` →
  `adapters/factories` → `adapters/mail`) is one finding with them; a file lying beside the instances is no node of
  that graph, and a loop between parts the layout names anywhere else is still left to `layers` and `may-import`.
- `structure` held a folder the layout names beside the instances of a repeating folder (`modules/wiring/` beside
  `modules/<module>/`) to what every instance holds, and reported it missing their parts
  (`app/modules/wiring: missing application/`), though the import rules, `where` and `cycles` read it as no instance.
  It now reads an instance the same way: a folder the layout names there is none, and is asked only for what the
  layout puts in it. The bundled profiles write no such folder, and their output is unchanged.
- `xarch check` no longer stops when a source file holds a string xarch cannot parse as code, such as a lone
  surrogate or a null byte; the string is ignored. A file nested too deep for Python's parser is reported as
  unparsable instead of stopping the run.
- An entry of an `accepted` list (`checks.<id>.accepted`, `structure.accepted`, `tiers.<tier>.accepted`,
  `counterparts.<id>.accepted`, `imports.accepted`) written with the app folder's name first (`app/core/ports.py`
  when the app folder is `app`) still accepts nothing, but its stale-entry finding, reported at `app/app/core/ports.py`,
  now says what to do: `write the path relative to the app: core/ports.py, not app/core/ports.py`, when the path is
  there once that name is taken off (or, for `structure.accepted`, is a `structure` finding). Before, its fix only said
  to drop the entry. A path is still written one way: the prefixed form is not accepted (under `imports.accepted`,
  such a file usually lies in no part, and the profile is refused when it loads, as before).
- `--strict` on a profile based on a profile file held a part to the litmus of the bundled profile the chain rests
  on only when the part had no litmus at all: a part whose litmus kept none of the entries of the anchor's litmus
  list passed. It is now held to keep it the way the comparison with the file holds it, and such a part is listed
  under `litmus` (`keeps no entry of the litmus cli, which --strict rests on, gives the part it pairs with`) and
  fails `--strict`.
- A tier's `docs.example` lying in the folder of a tier nested in its own (an example of `unit` in `unit/meta`) was
  accepted because it lies in the outer tier's folder, though `check` places a test there in the nested tier. It is
  now refused when the profile loads (`tiers.unit.docs.example: '...' lies in the folder 'unit/meta' of tier 'meta',
  nested in the tier's folder 'unit'`), as real tests are placed by the deepest tier folder holding them.
- An entry of `imports.accepted` whose file lies in no part because it writes the app folder's name first is refused
  with what to write: `'app/core/ports.py' lies in no part: write it below the app (core/ports.py, not
  app/core/ports.py)`, instead of being told to list it under the part it lies in. The loader does not know the app
  folder's name, so it reads a path that way when no part starts with its first step and the path below that step
  lies in the entry's part; any other file in no part is refused as before.

## [0.3.0] - 2026-11-24

### Breaking changes

A profile, a data file or a reader of the JSON written for 0.2.0 reads as the table says in 0.3.0. A retired key
or value is refused with a hint saying what to write (`xarch profile check` refuses a profile still written with
`parts.path` for that key first, one problem per part, and lists the other retired keys only once that is fixed); the
entries after the table say each change in full.

| 0.2.0 | 0.3.0 |
|---|---|
| `forbidden` (the top-level block) | `never` |
| `parts.<p>.forbidden: pure` | `parts.<p>.uses: {never: pure}` |
| none | an entry of a `never` list naming another list (`published: [pure, typing.Any]`) |
| `tiers.<t>.apply_forbidden: true` | `tiers.<t>.uses: {apply_never: true}` |
| rule id `forbidden` | rule id `never-use` |
| rule id `rules` | rule id `may-import` |
| `where` text `may not use:`, JSON `forbidden` | `never uses:`, JSON `never_uses` |
| `parts.<p>.tier: unit` | `parts.<p>.tests: unit` |
| `holds: classes` | `holds: {classes: {}}` |
| `holds: functions` | `holds: {functions: {}, records: {}, exceptions: {}}` |
| `parts.<p>.names` | `parts.<p>.holds.<kind>.names` (every kind, `records` included) |
| `parts.<p>.immutable` | `holds.classes.immutable`, `holds.records.immutable` |
| `parts.<p>.built_by` | `holds.classes.built_by` |
| `parts.<p>.no_callbacks: true` | `guards.no-callbacks: {parts: [...]}` |
| `parts.<p>.may_import` | `parts.<p>.imports.may` |
| `parts.<p>.must_import` | `parts.<p>.imports.must` (each entry also in `may`) |
| `parts.<p>.libraries` | `parts.<p>.imports.libraries` |
| `parts.<p>.types_only: [ports]` | a mark on the entry: `imports.may: [{module.ports: types_only}]` |
| `tiers.<t>.may_import` | `tiers.<t>.imports.may` |
| `tiers.<t>.may_also_import` | `tiers.<t>.imports.also` |
| `tiers.<t>.must_import: [controller]` | `tiers.<t>.imports.must: [parts.controller]` |
| `tiers.<t>.types_only: [controller]` | `tiers.<t>.imports.types_only: [parts.controller]` |
| `<part>@any`; the bare name of a part in no repeating folder | `parts.<part>` |
| the bare name of a part in a repeating folder; `<part>@own` | `<word>.<part>`, such as `module.domain` |
| `/path`, `:pattern`, `everything` | unchanged |
| `parts.<p>.path`, `parts.<p>.folders` | the folder tree of `parts`; `parts.<p>.name` where needed |
| the order of `parts` as the placement order | the tree's reading order, a part before the parts inside it |
| the filter `top-level`, worked out by the checks | the fact `function.top_level`, which the filter reads |
| `testing.table: {decorator, row, id, keywords}` | `testing.tables: [{decorator \| call \| loop, columns_from, rows, row, id}]` |
| the fact `function.tables` | `function.tables.decorator`, `function.tables.call`, `function.tables.loop` |
| none | `writing: {call, keyword, field, specs}` in the language file |
| guard `scenario-coverage` `file: test_{name}.py` | `file: test_{name:snake}.py` (also `kebab`, `camel`, `pascal`) |
| `testing.functions: "test_*"` | `testing.declared: [{function: "test_*"}]` |
| none | `testing.globals` |
| `testing.mocks.spec_keywords`, `spec_position` | `testing.mocks.specs: [{keyword} \| {position} \| {type_argument}]` |
| none | `testing.beside: true` |
| `testing: pytest` only as a name, or a whole map | also `testing: {preset: pytest, beside: true}` |
| language file `interface: [names]`, `nothing: None`, `special: __` | `interface: [{base} \| {keyword}]`, `nothing: [None]`, `special: <pattern>`; new `package`, `member`, `unannotated` |
| `standard: interpreter` only | `interpreter`, or `{modules, reserved, builtins}` |
| `extension: .py`, `package_file: __init__.py` (required) | `extensions: [.py]`, `package_files: [__init__.py]` (optional) |
| `comment: "#"` | `comments: [{line} \| {block} \| {doc}]` |
| privacy from `private: _` in the checking code | the fact `public`, set by the reader; `private` read by the reader, scaffold and layout only |
| a record worked out by the checks; `immutable: [names, "call(k=v)"]` | the fact `class.record`; `immutable: [{base} \| {decorator, keywords} \| {fields} \| {type}]` |
| none | facts `import.resolved`, `class.interface`, `file.package`, `comment.doc`, `public`, `class.record`, `test.function`, `test.call`, `call.type_arguments`; enforcement section `unresolved` |
| `Loosened` keys `forbidden`, `apply_forbidden`, `may_import`, `libraries`, `must_import`, `types_only`, `may_also_import` | `uses.never`, `uses.apply_never`, `imports.may`, `imports.libraries`, `imports.must`, `imports.types_only`, `imports.also`; new `holds`, `holds.<kind>.<setting>`, `shared`, `imports.may.types_only`, `tiers.imports.must`, `plain_tables`, `testing.beside` |
| `where` JSON `may_import`, `may_import_text`, `libraries`, `test.types_only` | unchanged |
| `check` JSON `enforcement.profile.closest` | `enforcement.profile.compared_with`, with `chosen_by`, `match`, `low`, `counts`, `only_here`, `only_there`, `elsewhere`, `higher`, `anchor` |
| none | `--against <profile>` on `check` and `profile check`; refused with `--strict` |
| `based_on: <bundled>` | `based_on: <bundled> \| <path from this file's folder>` |
| `holds` (name), `untested`, `tiers`, `guards.scenario-coverage.tier`, `in: {tier}`, `guards.dead-code.untested`, `tests_only`, `package_only`, `shared`, `litmus` (part and tier), `layers`, `review.never`, rule ids `holds`, `names`, `immutable`, `built-by`, `must-import`, `types-only`, `libraries`, `no-callbacks`, filter `may-import-everything` | unchanged |

- `parts` is the app's folder tree: a key ending in `/` is a folder, a key holding a dot a file, any other key a key
  of the part; a folder with a `role` is a part, a file always is, and a part is named by its folder's last step or
  its file's name before the first dot. `name` is new, for a part whose place does not give its name (`kernel/logic/`
  with `name: kernel-logic`). `path` and `folders` are retired: a profile written with them is refused with one line
  per part saying where it goes (`parts.domain: unknown key 'path': moved in 0.3.0: write the part as the folder
  domain/: under the folder it lies in (modules/<module>/); use ...`), and a folder of a part is written below it, its
  note as its value. The placement order is the tree's reading order, a part before the parts inside it: in the
  bundled profiles `contract` moves up to follow `adapters`, and `kernel` now comes before `kernel-logic`, so review's
  placement question offers its options in that order. `profile new` copies the tree, and the profile writer writes
  it, single chains of plain folders joined.
- `testing.functions` is replaced by `testing.declared`: a profile or a preset writing it is refused with `unknown key
  'functions': moved in 0.3.0: write declared: [{function: "<pattern>"}]`. The bundled `pytest` preset writes
  `declared: [{function: "test_*"}]`; the same functions are tests as before, and findings and docs read as before.
- A framework says how a table of cases is written with `testing.tables`, a list of table forms, each with one of
  `decorator`, `call` or `loop` and the slots `columns_from`, `rows`, `row` and `id`; an entry's problem names it by
  its index, `testing.tables.0.id`. `testing.table` is refused with "moved in 0.3.0: write tables, a list of forms
  (xarch profile explain testing.tables)", and the bundled `pytest` preset writes its one form in the new shape. The
  guard `scenario-coverage` keeps no copy of the table: it reads the framework's forms. A language data file says how
  a row is written with `writing: {call, keyword, field}`; Python writes `call` and `keyword`. Findings and docs read
  as before.
- The guard `scenario-coverage`'s `file` writes the case of the use case's name: `{name:snake}`, `{name:kebab}`,
  `{name:camel}` or `{name:pascal}`, so `{name:kebab}.test.ts` looks for `http-check.test.ts`. The words are split as
  before (HTTPCheck is http, check). A bare `{name}` is refused with "write {name:snake} for what {name} meant". The
  bundled profiles write `test_{name:snake}.py`.
- The fact `function.tables` is now three facts, one per form a table is written in: `function.tables.decorator`,
  `function.tables.call` and `function.tables.loop`. Each holder of an entry of `testing.tables` needs its own fact,
  and is refused at its index when the language does not supply it (`testing.tables.0.call: its check reads
  function.tables.call ...`). Python supplies `function.tables.decorator` and `function.tables.loop`, and not
  `call`. A language data file that writes `function.tables` under `supplies` is refused as an unknown fact.
- `check --format json`: `enforcement.profile.closest` is now `enforcement.profile.compared_with`, the same object as
  `profile check`'s `compared_with` (`null` when nothing is compared).
- A part's `may_import`, `must_import` and `libraries` move into one group, `imports: {may, must, libraries}`, with
  the same meaning: `may` what the part may import besides itself (or `everything`), `must` the targets each of its
  files imports one of, each an entry of `may`, `libraries` its outside packages. A part's `types_only` becomes a mark
  on its entry of `imports.may`, `{<target>: types_only}`, such as `may: [ports, {contract: types_only}]`, read on what
  the entry reaches (its part, instance and path; a name pattern narrows only what may be imported), not on the part
  in any instance. Findings name the new addresses (`parts.<part>.imports.may`,
  `.imports.must`, `.imports.libraries`, `.imports.may.types_only`), and so do `profile explain` and the `Loosened`
  keys of `profile check` (`imports.may`, `imports.libraries`, `imports.must`). The old keys are refused with the form
  that replaces them (`unknown key 'may_import': moved in 0.3.0: write imports: {may: [...]}`, and the same for
  `must_import`, `libraries` and `types_only`); `profile explain parts.may_import` says the same. Rule ids and `where`'s
  JSON fields do not change.
- A tier's `may_import`, `may_also_import`, `must_import` and `types_only` move into one group, `imports: {may, also,
  must, types_only}`, with the same meaning: `may` what the tests in the tier's `folder` may import (only for a tier
  with a `folder`), `also` what its tests may import besides what the part they mirror may, `must` the parts one of
  which each of its test files reaches, `types_only` the parts its tests may import only as types. Findings name the
  new addresses (`tiers.<tier>.imports.types_only`, `tiers.<tier>.imports.must`, and `tiers.<tier>.imports.also` beside
  `tiers`), and so do `profile explain` and the `Loosened` keys of `profile check` (`imports.types_only`,
  `imports.also`). The old keys are refused with the form that replaces them (`unknown key 'may_also_import': moved in
  0.3.0: write imports: {also: [...]}`, and the same for `may_import`, `must_import` and `types_only`); `profile
  explain tiers.may_import` says the same. Rule ids and `where`'s JSON fields do not change.
- `holds` is a map of kinds, `{classes, functions, records, exceptions}`, each `{}` or its settings: a kind listed may
  exist at the top level of a file of the part, one not listed may not, and no `holds` allows every kind. `names`,
  `immutable` and `built_by` leave the part for the kinds: `holds: {classes: {names: "*Service", built_by:
  [bootstrap]}}`, `holds: {functions: {}, records: {immutable: true}, exceptions: {}}`. `holds: classes` is
  `holds: {classes: {}}` and `holds: functions` is `holds: {functions: {}, records: {}, exceptions: {}}`; written as
  one word, `holds` is refused with that map (`parts.<part>.holds: 'functions': holds as one word was removed in
  0.3.0: write holds: {functions: {}, records: {}, exceptions: {}}, which allows what holds: functions allowed`), and
  so are the flat keys on a part (`unknown key 'names': moved in 0.3.0: write it under the kind it names, such as
  holds: {classes: {names: "*Service"}}`, and the like for `immutable` and `built_by`) and a setting under a kind that
  does not take it (`unknown key 'immutable': a setting of classes and records`), which `xarch profile explain
  <old address>` also gives. Every bundled profile, xarch's own and the corpora profiles write the map.
- Findings name the nested keys: `(parts.<part>.holds.classes.names)`, `(parts.<part>.holds.classes.built_by)`,
  `(parts.<part>.holds.records.immutable)` and the like, in place of `(parts.<part>.names)`, `(parts.<part>.built_by)`
  and `(parts.<part>.immutable)`; `xarch profile explain parts.holds.classes.names --rule` gives the rules. A class in
  a part of functions, records and exceptions is said to be where the part `holds functions, records and exceptions`;
  a definition a part does not allow is said as the narrowest kind it fits (`is a function at the top level`, `is a
  class`, `is a record`, `is an exception`).
- A profile's keys are held to the facts their checks read at any depth, in every scope a key opens and in each
  entry of a list (addressed by its index from 0, as `<list>.0.<key>`), by one walk of the key table in place of a
  walk of the file's scopes one by one; a key written with no value configures nothing, as one set to `false` does.
  The refusals of a profile with several keys short of facts are now listed in the order the key table lists the
  keys, each key before those of the scope it opens.
- `no_callbacks` on a part is now the guard `no-callbacks: {parts: [<part>, ...]}`, which lists the parts whose
  functions call none of their parameters annotated as callables, as `pass-through` lists its parts; it reads the same
  code and still fails `check`. A part writing `no_callbacks` is refused at load: `parts.<part>: unknown key
  'no_callbacks': moved in 0.3.0: write guards: {no-callbacks: {parts: [<part>, ...]}}`. Its findings name
  `(guards.no-callbacks)` in place of `(parts.<part>.no_callbacks)`, `guards off` lists `no-callbacks` for a profile
  that leaves it out, and its line in the generated docs sits among the guard lines, after `pass-through`'s in the
  bundled profiles, which write `no-callbacks: {parts: [domain, logic]}`.
- An eval of your own is now held to the facts it reads, as a check of your own is: one that reads a fact the
  language's reader does not supply is refused at its address, `evals.<name>: needs <fact> (<what it is>), which the
  reader of <language> does not supply: read another kind of fact, or drop the eval`, in `xarch profile check` and
  when its facts are kept, and its examples are not read.
- A language's data file writes what makes a class an immutable record as marks, each a map of one of four forms,
  as interface marks are: `{base: <outside name>}`, `{decorator: <outside name>, keywords: {<name>: <value>}}`
  (keywords left out: the decorator however it is written), `{fields: <word>}` or `{type: <outside name>}`. Python
  writes `[{base: typing.NamedTuple}, {decorator: dataclasses.dataclass, keywords: {frozen: "True"}}]`, and its reader
  reads the first two forms. The string form is no longer read. Refused, once for the key: `immutable: each mark is
  {base}, {decorator, keywords}, {fields} or {type}`. No finding of a Python app changes.
- A language's data file says how its comments are written as a list of forms: `comment` became `comments`, each
  form `{line: <marker>}`, `{block: [<open>, <close>]}` or `{doc: [<open>, <close>]}` (a doc form's closing may be
  `""`, the end of its line; `[{line: "#"}]` for Python); left out, the language has none. `%comment%` is the first
  line form's marker, else the first block form's opening. A directive and an encoding declaration are matched after
  the marker of the comment, whatever its form, and `no-comments` keeps doc comments. The old key is an unknown key.
  Refused: `comments: each form is {line: <marker>}, {block: [<open>, <close>]} or {doc: [<open>, <close>]}` and
  `comments: needs one form at least`. No finding of a Python app changes.
- A language's data file says the endings of a source file as a list and its package files as an optional list:
  `extension` and `package_file` became `extensions` (`[.py]` for Python, the first the one messages print) and
  `package_files` (`[__init__.py]`), each package file ending in one of the extensions; a language may have none.
  Every check decides what a source file is by all its endings, and `testing.files` takes a pattern of any of them.
  The old keys are unknown keys. Refused: `extensions: must be a non-empty list of endings, each starting with a
  dot`, `package_files: must be a list of file names, each ending in one of extensions`, and
  `package_files: '<item>' ends in none of extensions`. No finding of a Python app changes.
- A language's data file says its standard library as data, or where it is known from: `standard` is `interpreter`
  (the Python running xarch, as before) or a map of three lists, `{modules: [...], reserved: [...], builtins: [...]}`,
  the top-level modules of its standard library, its reserved words and its builtins, each module checked with the
  file's `package` pattern and each other item with its `name` pattern. The reader is handed the standard modules
  from the language instead of asking the interpreter itself, so the set a profile is checked with and the set an
  import is marked by are one. Refused: `standard: must be interpreter, or a map of modules, reserved and builtins,
  each a list of names`, `standard.modules: '<item>' is not a package name the language allows`, and
  `standard.reserved: '<item>' is not a name the language allows` (`standard.builtins` the same). No finding of a
  Python app changes.
- The language's data file says as data what makes a class a port: `interface` is a list of marks, each
  `{base: <outside name>}`, a name among a class's bases (`{base: typing.Protocol}`), or `{keyword: <word>}`, a keyword
  a declaration carries; `nothing` is the list of return annotations that give no value (`nothing: [None]`); `special`
  is a regular expression a special name matches in full (`'(?=__)\w*(?<=__)'` for Python); and a file may say
  `unannotated: nothing`, that a method with no return annotation gives no value. The reader marks a class an
  interface, and the stand-ins, the dead-code ports, the `interface` filter and no-twins read that mark instead of
  comparing bases. The keys that read ports (`fakes`, `guards.stand-ins`, `guards.dead-code`) need the new fact
  `class.interface`, which Python supplies `exact`. Refused: `interface: each mark is {base: <outside name>} or
  {keyword: <word>}` (the old list of names among them), `nothing: must be a list of return annotations`,
  `special: must be a regular expression`, and `unannotated: must be nothing`. No finding of a Python app changes.
- A key, a guard or a rule id that xarch has retired is refused with a fixed hint naming what to write instead, one
  problem per retired name ahead of the keys that are only unknown, read from one table that
  `xarch profile explain <old key>` also answers from (the hint in its error, `retired` in its JSON, `null` for an
  address with no entry).
- The part key `tier` is renamed `tests`: a part writes `tests: <tier>` or `untested: <reason>`. A profile still
  writing `tier` on a part is refused with "renamed in 0.3.0: write tests", which `xarch profile explain parts.tier`
  also gives, and a value of `tests` holding a `/` is told it names a tier of `tiers`, not a folder. Nothing else a
  profile writes or xarch reports changes.
- The part key `forbidden` is now `uses: {never: <list>}`, the top-level block `forbidden` is `never`, and a tier's
  `apply_forbidden: true` is `uses: {apply_never: true}`. The rule id is `never-use`, in findings, in JSON and under
  `hints`, and a finding's message ends with the new key, such as `(parts.domain.uses.never)`; `where` prints
  `never uses:` and its JSON field is `never_uses`; the `Loosened` keys are `uses.never` and `uses.apply_never`. Each
  old name is refused with its new form, which `xarch profile explain <old address>` also gives, and `never:` on a
  part or `apply_never:` on a tier is told it is a key of `uses`. Finding and fix texts are otherwise unchanged.
- The rule id `rules` is renamed `may-import`, in findings, in JSON and under `hints`. A profile writing `hints.rules`
  is refused with "renamed in 0.3.0: write may-import", and a check of the profile's own may now take the id `rules`.
  On a line with findings of both, the `may-import` findings now come before the `package-only` ones. Finding and fix
  texts are unchanged.
- `testing.mocks.specs` replaces `testing.mocks.spec_keywords` and `testing.mocks.spec_position`: a list, in order, of
  the ways a call that builds a mock names its spec, each `{keyword: <name>}`, `{position: <n>}` or
  `{type_argument: <n>}`, an entry's problem naming it by its index (`testing.mocks.specs.1.keyword`). A profile or a
  preset writing either old key is refused with `unknown key 'spec_keywords': moved in 0.3.0: write specs: [{keyword:
  spec}, {position: 0}]`. The bundled `pytest` preset writes `specs: [{keyword: spec}, {keyword: spec_set}, {position:
  0}]`: a call giving both a keyword and a first argument now names its spec by the keyword, and a read port named by
  `spec_set=` is shown with `spec_set=`. A `type_argument` entry needs `call.type_arguments`, and an entry of a form the
  language's `writing.specs` does not write is refused at its index.
- The bundled profiles (`cli`, `web`) and xarch's own `architecture.yaml` write every list of parts under `imports`
  as references: a part in the importer's own instance `module.<part>`, one in any instance or in no repeating
  folder `parts.<part>` (`may: [module.domain, parts.kernel, parts.contract]`, `"module.domain/values:*Id"`,
  `types_only: [parts.controller]`); what each allows does not change, and `profile check architecture.yaml` prints
  what it printed. A tier's `imports.must` and `imports.types_only` read `parts.<part>`, and
  refuse `<word>.<part>` (`'module.controller': a tier's tests lie in no instance: write parts.controller`) and a
  path or a pattern (`'parts.controller/x': names a part only: write parts.controller`), each entry its own problem.
  `profile explain` (its symbols and the keys under `imports`), the README and the examples the messages give
  (`must be a list of targets such as [parts.core, unit.store/schema]`, `such as {must: [parts.<part>]}`,
  `[{parts.ports: types_only}]`) say references.
- The old forms of a target are refused, each with the reference to write, computed from the profile, one problem
  per value: `<part>@any` (`'contract@any': @any was removed in 0.3.0: write parts.contract`), `<part>@own` (`write
  module.contract` where the importer lies in the part's `<module>` folder, else `write parts.contract`) and the bare
  name of a part (`'domain': a bare part name was removed in 0.3.0: write module.domain (this module's) or
  parts.domain (any module's)`, or `write parts.kernel` for a part `<word>.` cannot name from there), each with its
  `/<path>` and `:<pattern>` carried into the reference. A bare name, `@any` or `@own` in a tier's `imports.must` or
  `imports.types_only` is told `parts.<part>`. A value with `@` and no dot, such as `domain@all`, is not a reference.
  The tree's reader refuses the repeating folder `<parts>` (`parts.` names a part in every instance: give the
  repeating folder another word), and a key outside `imports` that names a part by its plain name refuses a prefixed
  one (`'parts.bootstrap': names a part outside imports: write bootstrap`). `<word>.<part>` from an importer outside
  its folder and a concrete instance name (`orders.services`, also when a part is named `orders`) stay refused. No
  form is rewritten on load: a profile written in the old forms is refused until it is rewritten.

### Added

- References as the form of a target: a part's `imports.may` and `imports.must`, a tier's `imports.may` and
  `imports.also`, and a check's `place` read `parts.<part>` and `<word>.<part>`, each optionally followed by `/<path>`
  and, where the key takes one, `:<pattern>`. `parts.<part>` is the part in every instance of its repeating folder
  (as `<part>@any`), or the part itself when it lies in none; `<word>.<part>` is the part in the importer's own
  instance of the `<word>` folder, the word one of the profile's repeating folders, and in a tier's `imports.also` the
  instance the test mirrors; `parts.everything` names a part called `everything`. A value is a reference when the
  text before its first `/` or `:` holds a dot. A reference written wrong is refused saying what to write: a word for
  a part in no `<word>` folder or in another word's (`'module.kernel': part 'kernel' lies in no <module> folder: write
  parts.kernel`), a word from an importer outside its folder (`... so it has no own module: write parts.domain`), a
  word in brackets (`write the word without brackets: module.services`), a prefix that is no word of the profile
  (`'orders' is neither parts nor a word of this profile (module): a profile names no instance; write module.services
  or parts.services`, and for a check's `place` the hint that a dotted name of code goes under `path`), `@` anywhere
  before the pattern, and a part's own instance of itself. In a tier's `imports.also`, a word none of the parts the
  tier tests lies in is refused too (`'module.store': no part the tier tests lies in a <module> folder, so its tests
  mirror no module: write parts.store`), and `<part>@own` or a bare name there is then told `parts.<part>`.
- The match of a custom profile with the bundled one it is compared with: the share of what `check` reads under
  either profile (each part, each key a part, a tier or the profile writes, each setting of a kind of `holds` on its
  own, each guard switched on, each check of the profile's own of an id both write) that has a counterpart in the
  other. A match below 75% is low and says why. It is printed on every run that compares: `profile check` says
  `match: 80% with cli (based_on): 12 of 15 parts, 72 of 91 part keys, ...`, the parts and tiers only one profile has,
  the parts of the same name at another path, and the bundled profile that matches higher than the one `based_on`
  names; `check`'s enforcement section names the match on its `profile:` line, `(custom; compared with cli, based_on;
  match 80%)`, with a `match:` line under it when it is low. `compared_with` in the JSON of both gains `chosen_by`,
  `match`, `low`, `counts`, `only_here`, `only_there`, `elsewhere` and `higher`.
- `--against NAME|FILE` on `check` and `profile check`: for that run, the profile in force is compared with the one it
  names, a bundled name or a path to a profile file read from the working folder, instead of the one its `based_on`
  names or the bundled one of highest match, and a bundled profile, its own baseline without the flag, is compared
  too. `profile check` heads it `(custom; against web, given with --against; based_on: cli)` and says `match: 73% with
  web (--against): ...`; `check`'s `profile:` line says `(custom; compared with web, --against; match 73%)`; the JSON
  of both says `"chosen_by": "against"` in `compared_with`. A value that does not load refuses the run (exit 2,
  `--against does not load: ...`), and `--strict` with `--against` is refused (exit 2), since `--strict` judges the
  profile against its baseline.
- `based_on` takes the path of a profile file, read from the folder of the file that writes it (`based_on:
  ../team.yaml`): `profile check` and `check` compare the profile with that file, as written, and follow its own
  `based_on` in turn. A file of the chain that does not load refuses the profile (exit 2, `sub/mine.yaml: based_on:
  ../team.yaml does not load: ...`), and so does a chain that comes back to a file of it (`mine.yaml: based_on: a.yaml
  is based on this profile`). `--strict` rests on a bundled profile, the anchor: the bundled profile the chain ends on,
  else the one closest to its last file, else none. A guard left off is excused only when the anchor and every file of
  the chain leave it off too, and a part fails `litmus` when it lacks a litmus the path file or the anchor gives the
  part it pairs with, so a file of one's own never loosens `--strict`. `profile check` heads it `(custom; based_on:
  ../team.yaml, resting on cli)`, `check`'s `profile:` line says `(custom; compared with ../team.yaml, based_on; match
  92%; --strict rests on cli)`, and `compared_with` gains `anchor` in the JSON of both.
- The kinds `records` and `exceptions` of `holds`, narrower than `classes`: a record (`class.record`) or an exception
  may be defined at the top level of a part that lists the kind, `records` with the settings `names` and `immutable`,
  `exceptions` with `names`; `functions` takes `names` (`holds.functions.names`), which every public top-level
  function, in no class, matches. A class is held to the settings of the narrowest kind listed that it fits, in the
  order exceptions, records, classes, and to no other's: beside `exceptions: {names: "*Error"}`, an exception is named
  `*Error` and not by `classes.names`, and is not held to `classes.built_by`. `records: {}` or `exceptions: {}` beside
  `classes`, which already allows them, is refused (`says nothing beside classes ...: give it a setting, or drop it`).
- A part's `holds` reads `function.top_level` only when the language supplies it: in a language that does not, a part
  that does not list `functions` reads no functions, which `xarch profile explain parts.holds` and the enforcement
  section of `check` (an `approximate` item at `parts.<part>.holds`) say: `holds reads no top-level functions: the
  language <title> does not supply function.top_level`. A part listing `functions` or `records` there is refused with
  the needs text at `parts.<part>.holds.functions` or `.records`.
- The fact `function.top_level`, whether a function is defined at the top level of its file, in no class, which
  `parts.<part>.holds`, `guards.dead-code.tests_only` and a check of your own or an eval whose filter reads
  `top-level` (negated or not) need; a language that does not supply it is refused them with the needs text. Python
  supplies it exactly.
- The fact `class.record`, whether a class is a record, as the language writes one, which `parts.<part>.holds` and a
  check of your own whose filter is `record` need, in place of `class.methods` and `function.returns`; a language
  that does not supply it is refused them with the needs text. The reader says it of each class (`Class.record`),
  handed the language's `special`, and the checks no longer work it out. Python supplies it, computed as before: a
  class whose methods are all special that a top-level function of its file names in its return annotation.
- The fact `public`, whether a name a file defines, or takes by an import, is for other files to use, as the language
  decides it, which `parts.<part>.holds`, `parts.<part>.names`, `parts.<part>.shared`, `guards.private-imports`,
  `guards.dead-code.tests_only`, `guards.dead-code.known` and `guards.no-twins` (with `min_renamed` and `translated`)
  need; a language that does not supply it is refused those keys with the needs text. The reader says it of each
  class, function, constant and name an import takes (`Class.public`, `Function.public`, `Constant.public`, and
  `Import.withheld`, the names an import takes that are not public), handed the language's `private` to decide it.
  Python supplies it, computed from `private` as before.
- The fact `comment.doc`, whether a comment is a doc comment, which `guards.no-comments` needs beside `comment`. The
  reader says of each comment the marker it opens with and whether it is a doc comment (`Comment.marker` and
  `Comment.doc`), and a check of your own reads the doc ones with the filter `doc`. Python supplies it: no Python
  comment is a doc comment.
- The fact `file.package`, that a file stands for the folder holding it, which a language supplies exactly when its
  data file gives `package_files` and which is never written under `supplies` (`supplies: file.package follows
  package_files: drop it from supplies`). `parts.<part>.package_only`, a part's `imports.must` and
  `guards.dead-code.untested` need it, and so does a check of your own whose filter `package-file` (or
  `target-inside-part`) is written as is; `not package-file` needs nothing. Python supplies it.
- A list of `never` may include another: an entry that is exactly the name of another list of the block puts that
  list's names in its place, in order, however deep, the list written above or below, as in
  `published: [pure, typing.Any]`. The bundled profiles and xarch's own now write `published` that way, with no
  part's names changed. Refused at the list: one that includes itself (`includes itself`, or `includes itself,
  through never.<list>: drop one of the two`), one that reaches a list twice (`includes never.<list> twice`), one
  that reaches a name twice (`'<name>' is listed in never.<list>, which never.<list> includes: drop it here`), and
  one named like a package of the standard library or one the profile names (`a list may not take the name of a
  package ...: rename it`). A part naming a list of lists is told `a list may include others`.
- `profile check` lists a `types_only` mark dropped from an entry of a part's `imports.may`, whose target the part
  still may import and no mark of the part covers, under the key `imports.may.types_only`: `<part> may now call
  <target>, which it used only as a type (parts.<part>.imports.may.types_only)`.
- A test framework that writes no table form (`testing.tables: []`, or `tables` left out) can switch on
  `guards.scenario-coverage`: every variant of a use case's union must then be named by a test of its test file
  (`<Union> variant <V> is named by no test`), and a variant named only by tests that never assert is weak. The
  guard's `columns` is refused for such a framework (`drop \`columns\`: the framework writes no table, so each result
  is its own test`), and `tiers.<tier>.plain_tables` says `needs a table form: the framework <framework> writes none
  in \`testing.tables\``.
- The table forms are proved neutral to a language by tests alone: a test-only framework (a loop form and a call form
  with literal rows) is loaded under a test-only TypeScript-like language and checked on hand-built facts, each finding
  worded from that language's `writing`. Behaviour is unchanged.
- A framework declares its tests with `testing.declared`, a list of forms, each a `function` form, a function whose
  name matches a pattern (`declared: [{function: "test_*"}]`), or a `call` form, a call of one of its callees whose
  arguments hold the test's `title` and its `body` (`{call: [it, test], title: {position: 0}, body: {position: 1}}`);
  an entry's problem names it by its index (`testing.declared.0.call`). `testing.globals` lists the names the framework
  binds without an import (`[it, expect]`): a use or a call of one that the file does not bind is read as that name,
  never as a builtin. The reader turns the forms into the tests of a file (`SourceFile.tests`, each a `Test` with its
  line, its name, the index of its form, whether the name is a title, and its body), and scenario-coverage,
  `plain_tables` and `weak` read those alone. Two facts come with it: `test.function`, which Python supplies, and
  `test.call`, which no reader supplies yet, so a call form under Python is refused at its entry; the call form is
  proved on hand-built facts. A test declared by a title is named in double quotes (`"places an order" has an \`if\`
  in its body`), one declared by its function by its bare name, as before.
- `testing` may name its preset as a map, `testing: {preset: pytest}`, which means `testing: pytest`: the framework
  comes wholly from the preset. A framework key written beside `preset` is refused, never merged (`testing.files: the
  preset pytest gives files: drop it, or drop preset and write the whole map`, or `the preset pytest writes no
  globals` for a key the preset does not hold); a `preset` that names no preset is refused at `testing.preset`, and a
  preset may not name a preset. `xarch profile explain testing.preset` explains it, and the "use ..." list of
  `testing` gains `preset`.
- `testing.beside`: `testing: {preset: pytest, beside: true}` (or `beside: true` in the whole map) keeps every test
  of a part beside the code it tests. A file of the app whose name `testing.files` matches is then a test of the tier
  its part names, read with the framework's forms and never as code of its part; a finding on it names its app path.
  A tier with a `folder` keeps its tests below the tests root, and a part that names such a tier in `tests` is refused
  (`tiers.guard: parts.domain says tests: guard, and guard keeps its tests in tests/architecture: under
  testing.beside a part's tests sit beside its code; give the part a tier with no folder`). `test-tree` reports a test
  file left below the tests root outside every tier `folder` and the fakes' folder (`lies below the tests folder, but
  testing.beside keeps the tests of a part beside its code: move it beside the code it tests`), in place of the
  folder check of the mirrored tree. A test beside the code with no tier says `lies in no tier: its part is untested`
  or `lies in no part`. A preset may not say `beside`; `profile check` lists `testing.beside` as looser; `xarch
  profile explain testing.beside` explains it, and the "use ..." list of `testing` gains `beside`.
- A table `call` form's callees must each be listed under a `call` form of `testing.declared`, for a framework written
  out or named as a preset: one that is not is refused at its entry (`` testing.tables.0.call: `it.each` declares no
  test: list it under a `call` form of `testing.declared` ``), unless the language's reader is known not to read that
  form, which refuses the entry already. `xarch profile explain testing.tables.call` says so.
- The fact `call.type_arguments`, the type arguments a call is given, which Python's reader does not supply; and the
  language data file's `writing.specs`, one template per way a call that builds a mock names its spec (`keyword`,
  `position`, `type_argument`), from which the stand-ins fixes and the docs write a mock. Python writes `keyword` and
  `position`, so its texts read as before.

### Changed

- Python's reader reads a table from the first `for` of a test's own body over a list literal of the file (`for
  given, when, then in CASES:`), its columns the names the loop binds. Its rows are calls of the form's `row` with a
  keyword id, or tuple or list literals with an id at a position. That `for` is not reported as a branch by
  scenario-coverage or `plain_tables`.
- Without `based_on`, a custom profile is compared with the bundled profile of highest match (the first by name on a
  tie, and one no part pairs with never), no longer the one sharing the most part names. Parts pair by name, then by
  layout path, and tiers by name, then by subject, and the ways a profile is looser are compared on the parts and
  tiers that pair, so a part renamed in place is still compared, under its own name. `profile check` heads a profile
  `custom; based_on: cli` or `custom; closest bundled: cli, match 80%`.
- The looser lines cover every loosening of 0.3.0: `profile check` and `check`'s enforcement section now also list a
  kind a part's `holds` allows that the other's does not (`holds`), a setting of a kind dropped or widened
  (`holds.classes.names`, `holds.classes.immutable`, `holds.classes.built_by`, `holds.functions.names`,
  `holds.records.names`, `holds.records.immutable`, `holds.exceptions.names`), a part's `shared` dropped or lowered
  (`shared`), a tier's `imports.must` dropped or a part added to it (`tiers.imports.must`), a tier no longer
  `plain_tables` (`plain_tables`), and `testing.beside` set where the other leaves it out (`testing.beside`), each by
  a sentence ending in its address, such as
  `the classes of service may also be named * (parts.service.holds.classes.names)`. Each is information, like the
  others: `--strict` still fails only on a missing `litmus`.
- In a part of functions, `immutable` (now under `records`) reads its records only, and `names` its records and
  exceptions, so a plain class there, already listed by `holds`, is no longer listed a second time; the generated
  docs' `immutable` line says "every record of" those parts. `review` rules out the same parts for every file of a
  bundled profile as before; a part is named once whichever of its rules a file breaks.
- `evals.placement.alike` compares the kinds `holds` lists and the `immutable` of each, in place of `holds` and
  `immutable` as part keys: the refusal says `write the same uses.never, and list the same kinds with the same
  immutable under holds, for each, or drop the group`.
- The filter `public` reads the fact `public`, never how a name is spelled, and applies to `class`, `function` and
  `imported-name` only: written on another kind in a check of your own, `profile check` refuses it (`public does not
  apply to <kind>`). `CheckedLanguage.is_public` is gone. Under a language that gives no `private`, the docs line of
  `private-imports` says "a name another file of them keeps private". No finding of a Python app changes.
- The two archived corpora's profiles (`7cc6111`, `df537ca`) are plain yaml files beside their archives in
  `tests/bootstrap/corpora/`, so a change of format edits them as files; the recorded findings are unchanged.
- Internal names follow the 0.3.0 key names: the fields and functions that read `uses.never` and `uses.apply_never`
  say `uses_never`, `apply_never` and `never_lists` in place of `forbidden`; no output changes.
- The Python reader follows relative imports to the place they name: `from .order import Order` in
  `app/domain/services.py` binds `app.domain.order.Order`, as `from app.domain.order import Order` does, so
  `uses.never`, `built_by`, `types_only`, `shared`, the mocks, `stand-ins` and the twins' translation read names
  imported relatively as they read absolute ones; a name of the app that a `uses.never` list names is found at its use,
  since a relative import's line does not name it in full. An import it cannot follow (one that climbs above the root,
  or names no file or folder below it) is marked unresolved and binds nothing. Python has no alias map, so the reader
  reads no config for aliases. The keys that read those names need the new fact `import.resolved`, which Python
  supplies `exact`; a language that does not supply it is refused on them with the existing message. A project with no
  relative import sees no change.
- A new enforcement section, `unresolved`, lists each import the reader could not follow by file and line with the
  module as written, in text (`unresolved:  app/domain/services.py:3: import ".ordr" names no file of the app`) and
  under the JSON key `unresolved` (`{"file", "line", "written"}`), and `--strict` fails on each, as on a dynamic
  import (`strict_failures` key `unresolved`). A project with no such import sees only the empty JSON key
  `"unresolved": []`.
- A language's data file gives `package`, what an import names from outside the app as one step, and `member`, the
  text that joins a package to a name in it (`.` for Python), beside `name`: the three are given together or not at
  all. The outside names a profile writes (`libraries`, `reserved`, the `never` lists, `testing.skips`,
  `testing.mocks.calls` and `autospec`, `testing.table.decorator` and `row`, a check's `path` target) and the data
  file's `interface`, `dynamic` and `immutable` are read by them; no Python profile entry changes. The refusals say
  so: `'<entry>' is not a package name the language Python allows` under `libraries` and `reserved`;
  `'<value>' is not an outside name such as <package>.<name>` under the testing names; and under a `never` list
  `'<entry>' is not an outside name such as <package>.<name>, nor a package, nor a method such as .<name>()` and
  `'<entry>' is neither an outside name nor a method: write <entry>() for a method called on anything`.
- `profile explain <key> --rule` and the example of `profile explain <word>` write a check's `place` as a reference,
  and the looser lines of `profile check` and `check` (and their JSON `what` and `sentence`) write a target so:
  `parts.<part>` for a part in every instance of its repeating folder or in none, `<word>.<part>` for the importer's
  own instance, the word that of the folder the part lies in, then `/<path>` and `:<pattern>` as before (`domain may
  also import parts.platform`, `targets: [{place: [parts.platform, parts.contract]}, outside]`). `everything` is
  still written `everything`, and the JSON's shape does not change.

## [0.2.0] - 2026-11-18

### Added

- `evals.placement.alike`: a profile may name groups of parts that one file cannot tell apart, such as
  `[[logic, kernel-logic]]`. `xarch review` reads a file (and a piece) of a part of a group on the sum of the
  probabilities on the group's parts, for doubt, for asking again near the line, for the ranking and for the summary of
  each part, and each reading says which parts it counted with its own, in text and in JSON (`alike`); the
  probability on each part stays in `distribution` as answered. `review calibrate` holds a group as one: an example
  reading at or above the line of another part of its group is no longer a disagreement, and the report says of each
  part of a group that it was held with the others. A dry run of either lists the groups. A record of placement held
  under other groups is stale; one held with none stays as it is. Each name must be a part, a group holds two parts or
  more, each once, a part is in one group at most, and the parts of a group must have the same `forbidden`, `holds`
  and `immutable`. `xarch profile explain evals.placement.alike` says it. The bundled `cli` and `web` profiles name
  `[[logic, kernel-logic]]`, which differ only in how many modules use a function.

- `xarch review` rules out of each file's answer the parts whose `holds` the file would break were it to lie there
  (a file of functions in a part of classes, say), as the rule `check` runs in each part decides it on the file read
  with the rest of the app: the probability on such a part is dropped and what remains is read as summing to 1, for
  doubt, for asking again near the line, for the sum over a group read alike, for the ranking and for the summary of
  each part. The file's own part is never ruled out. Each reading says what was ruled out, with what the answer put on
  each: `ruled out by holds: ...` under it in text, `ruled_out: [{part, by, probability}]` in the JSON, while
  `distribution` stays as answered. `review calibrate` reads placement's examples the same way, so a record of
  placement held before is stale; recalibrate with `xarch review calibrate --eval placement`. Pieces are read as
  answered. Both dry runs say what is ruled out (`ruled_out_by` in their JSON).

- `xarch review accept <file>... --why "<reason>"`: a person who has read a doubtful file and found it fine accepts
  it, and `.xarch/accepted.json` records it, by the path review shows, with its part, the part it read as, a hash of
  its code and the reason. `accept` sends nothing: it needs the file's answer in the cache, and refuses (exit 2),
  naming each file and what to do, with no reason, for a file review does not judge, one with no answer kept, or one
  that does not read as doubtful; `--remove` takes files out of the record. The hash is of what review sends for the
  file, blind to blank lines and whitespace at the end of a line, so an edit of comments alone keeps it and any other
  change brings the file back. A review reads a doubtful file accepted, while its code is as it was, as accepted and
  not doubtful, listed apart with its reason (`accepted` in the JSON); one changed since is doubtful again, with the
  old reason and what it read as then (`accepted_before`); every run says how many files are accepted, and lists as
  stale, with the command that takes them out, the files of the record it found gone, in another part, no longer
  doubtful or not judged. Review never edits the record, and its exit codes are unchanged.

### Changed

- `xarch review` says what a doubtful file is: some of its content may not fit the part it sits in (all of it, a
  function of it, or none). The heading of the doubtful files, what to do about each one, the README and the agents'
  guide say so, and tell the reader to move only what does not fit. The question asked of the model, the lines and the
  JSON are unchanged.
- The bundled `cli` and `web` profiles are stricter, with five rules xarch's own profile already held: `services`,
  `controller` and `adapters` may not read the working folder, the home folder or the environment (the `ambient`
  list, which now also holds `.chdir()`, `os.environ` and `os.getenv`); `platform` and the entry part (`cli` / `web`)
  may not read the environment (`os.environ`, `os.getenv`): settings are read in `bootstrap` and handed in; the
  `closed-tree` guard is on, so a Python file of the app in no part is a violation, and `check` no longer lists it as
  a guard off; `contract` may not use `typing.Any` (its list, `published`, is the `pure` list and `typing.Any`); and
  `ports` and `adapters` hold classes (`holds: classes`), so a public function at their top level is listed as weak
  and fails `check --strict`. A project on a bundled profile may see new findings: move a stray file into the part
  that fits it (`xarch where <file>` names the parts near it), or, with a profile of the project's own (`xarch profile
  new mine --from cli`), list a folder that is not the app's source under `excluded`; read a setting in `bootstrap`
  and hand it to the client or the command that needs it; give a contract field a type of its own; and put a helper
  function of a port or an adapter in a method or in `application/logic/`.

### Removed

- `xarch profile migrate`, which converted a profile of format 1 to format 2, is gone, with everything that existed
  only for it. A file that starts `xarch: 1` is now refused as an unknown format version, like any other, and the keys
  of format 1 that moved (`layout`, `notes`, `rules`, `placement`, `naming`, `tests`, `examples`, `libraries`) are
  refused as unknown keys, with no word of where they went.
- The profile has no format version: the top-level key `xarch` is gone from the format, from the bundled `cli` and
  `web` profiles, from the copy `profile new` writes, and from `profile explain` (its overview no longer says a format
  number, and its JSON no longer has `format`). A profile that still starts with `xarch: 2` is refused as an unknown
  key: delete the line.

## [0.1.1] - 2026-11-17

### Changed

- The bundled `cli` and `web` profiles pass their own placement calibration for all 12 parts (it was 3 and 5 in
  0.1.0), measured with `jev-1.14.0` with every comment cut from what is sent. The litmus texts of `domain`,
  `controller`, `adapters`, `platform`, `cli`/`web`, `bootstrap`, `contract` and `kernel` say more exactly what decides
  a case (where an id and a module's errors are defined, who fetches a controller for a command or a route and who
  starts the program, what is a primitive and what is a shared function, an adapter that wraps another module's
  controller), and eight short example files show it in their code.
- In the bundled example files, and so in the docs `init` writes from them, every comment sits on a line of its
  own, above the code it explains, never at the end of a code line; the words of each are kept.
- `xarch review` and `xarch review calibrate` cut every comment from what they send: a file, a piece and the opening
  lines sent before it, the text an eval reads, placement's examples and an eval's own, in a run and its dry run
  alike. A comment would tell the decision model what its writer thought of the code, often where it belongs. What a
  comment is, the language's reader says (a `#` inside a string is none, a docstring is no comment): it hands each
  comment's place in its line through rules to review. A comment is cut with the blanks before it, and a line that
  held only a comment stays as an empty line, so the lines of a piece do not move. A dry run says so where it lists
  what is masked: in text, "masked in each text: every comment (cut from its line, the line kept), ...", now in
  `review calibrate --dry-run` too; in JSON, `"masked": ["own-imports", "e-mail", "comments"]` beside `mask`.
  `chars` is still the length of the text sent; whether a file is judged at all (800 to 200,000 characters) is counted
  on the file as it is, `small` and the sizes of pieces on the text sent. What a calibration record is held as now
  names what review always masks, so every record of placement or of an eval made before this is stale: run
  `xarch review calibrate` again.

## [0.1.0] - 2026-11-17

The first release.

### Added

- Commands:
  - `xarch init` creates a project's top-level skeleton, records the profile (and the app folder, when it is not
    `app/`) in `pyproject.toml`, and writes the project docs and files; it never overwrites.
  - `xarch new` creates one instance of a profile's repeating folder, such as a module, with its skeleton.
  - `xarch check` reports every violation in the app and its tests, each with its fix, then the state of the check's own
    enforcement. It prints text or JSON, and `--strict` also fails on an enforcement finding.
  - `xarch where` says what a path is and what code there may do before it is written.
  - `xarch profile migrate`, `explain`, `new` and `check` convert a profile of format 1 to format 2, explain the
    format (a key, or a profile's folder tree and import table), copy a bundled profile into the project, and validate a
    profile without an app.
- Two bundled profiles, `cli` and `web`, each describing the top-level layout, the parts, which part may import which,
  the test tiers and the guards that can be switched on. A project may bring a profile file of its own (`.yaml` or
  `.json`).
- Profile format 2: one YAML file that states each fact once, on the thing it is about.
- A profile's own checks, written under `checks`, each held to its words, its facts and its examples.
- Python, read through the interpreter's own syntax tree, with pytest as the testing preset.
- `xarch review`, experimental and advisory: a decision model's reading of where each file chosen (as paths, with `--files-from -`, or
  `--all`) belongs, by the litmus tests of the profile's parts, ranked, a file below its part's line (0.3, or the
  part's own) read as doubtful there, in text and JSON. A file whose answer falls within 0.15 of its part's line is
  asked again in two other orders of the options and read on the mean; a file under 2,000 characters is marked small;
  every reading ends with how the files of each part read, and a part with at least 3 doubtful files, more than a
  quarter of those read, gets a note pointing at its litmus. `--pieces` also ranks the pieces of each file chosen
  (functions and classes of 1,000 characters or more, a large class as its methods), inside that file only, the
  lowest 3 shown, with no line and no doubt; `--context imports` sends the file's opening lines before each piece;
  `--all --pieces` is refused. It sends each file's masked text to the decision model whenever its key is set in
  the environment, and refuses without one; `--dry-run` shows exactly what would be sent and sends nothing;
  answers are kept in the project's `.xarch/cache/review/` (or `--cache`), holding no code, and `--offline` reads them
  only. Exit 0 when it ran, 2 when it refused, 3 when a file has no answer. A request the decision model refuses as
  its own fault (malformed, too large, a field it cannot accept) leaves that file, piece or example unanswered with
  the decision model's words and the rest is still sent; any other failure stops the sending. It never changes what
  `check` finds. A file over 200,000 characters is left out as too large, in a dry run too, and never sent. A
  file reached through a link to a file outside the app, or to no source file, is left out and never read. The key
  is read without the whitespace around it; one a request header cannot carry refuses a run that would send (exit 2)
  before anything is sent, and blocks no run that sends nothing: `--dry-run` says, in text and in JSON
  (`sends.unusable`), that the key is set but cannot be used, and why, and `--offline` runs as usual; the key is in
  no message; a redirect is never followed. An answer kept that does not answer its question
  is asked again; the cache and the record are never read or written through a link; a cache folder that is a file,
  a record that cannot be read, a record or cache that cannot be written, and a `--files-from` list that is not UTF-8
  are refused (exit 2), never a traceback; the header names the model versions that answered when they are not the
  model asked alone.
- A profile's `review` key: `review.never`, the paths below the app of files review never sends (matched against a
  link and the file it links to), the profile's own examples included: `review calibrate`, its dry run too, never
  sends an example of `docs.examples`, `evals.placement.examples` or an eval of its own that one matches, lists it as
  held back with the path (in JSON `held_back`), and holds placement and each eval to (and as) the examples that
  remain, an eval left with fewer than 2 of a kind not held and failed; and `review.mask`,
  texts it hides before it sends. `check` never acts on either (a value written wrong makes the profile invalid for
  every command, `check` included; no finding and no exit code of `check` depends on them); `profile explain` says
  them, `profile check` lists an entry the base profile has and the profile drops as looser, and the dry run lists
  the `never` paths in force, saying of each that matched nothing that it did.
- A profile's `evals.placement.lines`: the line of a part, set by hand. `check` never acts on it (its enforcement
  lists a line set lower as looser, for information only); `profile explain`
  says it, and `profile check` lists a part whose line is below the base profile's as looser.
- A profile's own evals under `evals.<id>`: one short question (`ask`), its answer form (`yes-no` with `yes` and
  `no`, a score of five levels 0 to 4 with `flagged_from`, or a choice of three options or more with `flagged`), what
  it is asked of (`reads`: file, class or function) and where (`in`, `keep`), its `line`, `message` and `fix`, and at
  least 2 flagged and 2 clean examples. `profile check` refuses each slot written wrong at its address, a `keep` filter
  of no word of the vocabulary, and an example in which the eval reads nothing, under its own heading, `evals`;
  `profile explain evals.<id>.<slot>` says each. The bundled profiles write none.
- `xarch review calibrate [--eval ID ...]` holds the evals of the profile's own to their examples (every flagged one
  above every clean one, by 0.4 on the mean, on the right side of the line, which it sets when the profile writes
  none) and records the verdicts in `.xarch/calibration.json`, to commit; exit 1 when an eval fails. Review runs an
  eval only when it is calibrated as written now by the model asked, lists its readings at or above its line with its
  message and fix, and says of any other why it does not run (uncalibrated, failed, stale) and what to run. The same
  run holds placement to the docs' examples and to `evals.placement.examples`, part by part (a sanity check of the
  litmus texts), its examples masked as written for the docs' example app; an example of `evals.placement.examples`
  lying in no part is refused at its address; review never marks doubtful a file of a part whose examples disagree,
  and lists such files under their own heading. A record that cannot be read is refused, never rewritten.
- The generated `AGENTS.md` says in one paragraph how to use `xarch review` and that it never replaces `xarch check`;
  that with no key set it refuses (exit 2), so the agent skips it, or runs it with `--offline` when the project commits
  its answer cache; and that `xarch review calibrate` is the maintainer's to run, not the agent's.

### Not in this release

- Languages other than Python.
- A stable check vocabulary: the words a profile's checks are written in may change.

[0.5.0]: https://github.com/paulomtts/xarch/compare/v0.4.1...v0.5.0
[0.4.1]: https://github.com/paulomtts/xarch/compare/v0.4.0...v0.4.1
[0.4.0]: https://github.com/paulomtts/xarch/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/paulomtts/xarch/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/paulomtts/xarch/compare/v0.1.1...v0.2.0
[0.1.1]: https://github.com/paulomtts/xarch/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/paulomtts/xarch/releases/tag/v0.1.0
