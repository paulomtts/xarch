"""Small TypeScript projects checked through the wired app: each rule fires on TypeScript as it does on Python (an
import a part may not make, an outside package it does not list, a global it may never use, a test in no tier, a file
of a part imported only as a package, a file in no part, an export only the tests name, a name of a shared part one
user imports), a type used by its shape is no dead code (structural: true), a computed import is listed unresolved
and breaks no libraries rule, and `xarch where` answers for a .ts path. A name an import takes is never read as a
file (spec B2, corrected: the language's data file says names_files: false): a name imported from a file beside a
folder of that name is a name of that file (whose path the engine reads as the folder's, so the folder's part claims
it), and one imported from a folder is a name of its index file, though the folder holds a file of that name."""
from pathlib import Path

import pytest

from tests.bootstrap.project import app_check, write
from xarch.bootstrap.wiring import build_controllers
from xarch.modules.rules.contract import AppChecked, CoveringTest, InPart, Locate, Located

PROFILE = """\
name: t
language: typescript
testing: node-test
parts:
  core/:
    role: the rules
    imports: {may: [], libraries: []}
    uses: {never: ambient}
    tests: unit
  vscode/:
    role: the editor's side
    imports: {may: [parts.core], libraries: [vscode]}
    tests: unit
  extension.ts:
    role: the entry point
    imports: {may: [parts.core, parts.vscode]}
    untested: the editor runs it
never:
  ambient: ["globalThis#Date.now", "globalThis#process"]
tiers:
  unit:
    proves: one file's rules
guards:
  closed-tree: {}
"""

FILES = {
    "src/core/a.ts": "export function a(): number {\n  return 1;\n}\n",
    "src/vscode/v.ts": 'import { a } from "../core/a.ts";\n\nexport const v = a();\n',
    "src/extension.ts": 'import { v } from "./vscode/v.ts";\n\nexport function activate(): number {\n  return v;\n}\n',
    "test/core/a.test.ts": ('import { test } from "node:test";\n\nimport { a } from "../../src/core/a.ts";\n\n'
                            'test("a is one", () => {\n  a();\n});\n'),
}
"""A project that follows every rule of the profile: core, the editor's side importing it, the entry point and a test
of core."""

PACKAGE_ONLY = PROFILE.replace("    uses: {never: ambient}\n", "    uses: {never: ambient}\n    package_only: true\n")
INNER = PROFILE.replace("    uses: {never: ambient}\n",
                        "    uses: {never: ambient}\n    x/:\n      name: inner\n      role: the inner rules\n      tests: unit\n")
DEAD_CODE = PROFILE + "  dead-code: {tests_only: true}\nfakes: {folder: fakes, for: [core]}\n"
"""The profile with dead-code's tests-only check on; dead-code also reads the fakes (a port no other file names, a
fake no test uses), so a profile that switches it on must say where they are, and this one names a folder of none."""


def checked(tmp_path: Path, files: dict[str, str], profile: str = PROFILE) -> AppChecked:
    """What `xarch check` finds of the project, its files those of FILES with files written over them."""
    write(tmp_path, {**FILES, **files, "t.yaml": profile})
    return app_check(tmp_path / "src", str(tmp_path / "t.yaml"), tmp_path / "test")


def found(result: AppChecked) -> list[tuple[str, int, str]]:
    return [(v.file, v.line, v.rule) for v in result.violations]


def test_the_project_as_written_follows_every_rule(tmp_path):
    result = checked(tmp_path, {})
    assert (found(result), result.enforcement.unresolved, result.enforcement.weak) == ([], (), ())


def test_an_import_a_part_may_not_make_is_found(tmp_path):
    core = 'import { v } from "../vscode/v.ts";\n\nexport function a(): number {\n  return v;\n}\n'
    assert found(checked(tmp_path, {"src/core/a.ts": core})) == [("src/core/a.ts", 1, "may-import")]


def test_an_outside_package_a_part_does_not_list_is_found(tmp_path):
    core = 'import * as vscode from "vscode";\n\nexport function a(): number {\n  return vscode.x;\n}\n'
    assert found(checked(tmp_path, {"src/core/a.ts": core})) == [("src/core/a.ts", 1, "libraries")]


def test_a_global_a_part_may_never_use_is_found_and_a_local_one_is_not(tmp_path):
    core = ('import { spawn } from "node:child_process";\n\nexport function a(): number {\n'
            '  const process = spawn("ls");\n  process.kill();\n  return Date.now();\n}\n')
    assert found(checked(tmp_path, {"src/core/a.ts": core})) == [("src/core/a.ts", 6, "never-use")]


def test_a_test_in_no_tier_is_found(tmp_path):
    stray = 'import { test } from "node:test";\n\ntest("x", () => {});\n'
    assert found(checked(tmp_path, {"test/stray.test.ts": stray})) == [("test/stray.test.ts", 0, "tiers")]


def test_a_part_imported_only_as_a_package_is_reached_through_its_index_file(tmp_path):
    files = {"src/core/index.ts": 'export { a as one } from "./a.ts";\n',
             "src/vscode/v.ts": 'import { a } from "../core/a.ts";\nimport { one } from "../core";\n\nexport const v = a() + one();\n',
             "test/core/a.test.ts": ('import { test } from "node:test";\n\nimport { one } from "../../src/core";\n\n'
                                     'test("one is one", () => {\n  one();\n});\n')}
    assert found(checked(tmp_path, files, PACKAGE_ONLY)) == [("src/vscode/v.ts", 1, "package-only")]


def test_a_file_in_no_part_is_found_when_the_tree_is_closed(tmp_path):
    assert found(checked(tmp_path, {"src/stray.ts": "export const s = 1;\n"})) == [("src/stray.ts", 0, "closed-tree")]


def test_an_export_no_other_file_names_is_weak_dead_code(tmp_path):
    core = "export function a(): number {\n  return 1;\n}\n\nexport function unused(): number {\n  return 2;\n}\n"
    result = checked(tmp_path, {"src/core/a.ts": core}, DEAD_CODE)
    assert (found(result), [(w.file, w.line, w.rule) for w in result.enforcement.weak]) == (
        [], [("src/core/a.ts", 5, "dead-code"), ("src/extension.ts", 3, "dead-code")])


@pytest.mark.parametrize("core, imported", [
    pytest.param("export default function a(): number {\n  return 1;\n}\n", "one", id="a default export"),
    pytest.param("function a(): number {\n  return 1;\n}\n\nexport { a as b };\n", "{ b as one }", id="an alias"),
])
def test_a_declaration_another_file_imports_by_the_name_it_is_exported_under_is_no_dead_code(tmp_path, core, imported):
    files = {"src/core/a.ts": core, "src/vscode/v.ts": f'import {imported} from "../core/a.ts";\n\nexport const v = one();\n'}
    result = checked(tmp_path, files, DEAD_CODE)
    assert (found(result), [(w.file, w.line, w.rule) for w in result.enforcement.weak]) == (
        [], [("src/extension.ts", 3, "dead-code")])


@pytest.mark.parametrize("core, dead, weak", [
    pytest.param("interface Pending { resolve(): void }\n\nexport function a(): number {\n  return 1;\n}\n", [], [],
                 id="an interface its file does not export is no port"),
    pytest.param("export interface Lookups { exists(p: string): boolean }\n\n"
                 "export function a(l: Lookups): number {\n  return 1;\n}\n", [], [],
                 id="an exported port its file's exported function takes is used by its shape"),
    pytest.param("export interface Shape { a: number }\n\nexport function a(): Shape[] {\n  return [];\n}\n", [], [],
                 id="an exported shape its file's exported function returns is not only the tests'"),
    pytest.param("export interface Lookups { exists(p: string): boolean }\n\nexport function a(): number {\n"
                 "  return 1;\n}\n", [("src/core/a.ts", 1, "dead-code")], [("src/core/a.ts", 1, "dead-code")],
                 id="an exported port nothing refers to is still a port nothing names, and only the tests'"),
    pytest.param("export interface Clock { now(): number }\n\nexport const SYSTEM: Clock = { now: () => 0 };\n\n"
                 "export function a(): number {\n  return 1;\n}\n", [("src/core/a.ts", 1, "dead-code")],
                 [("src/core/a.ts", 1, "dead-code")],
                 id="a port only an exported const nothing uses refers to is a port nothing names"),
    pytest.param("export interface Inner { m(): number }\nexport interface Outer { n(): number; i: Inner }\n\n"
                 "export function a(): number {\n  return 1;\n}\n",
                 [("src/core/a.ts", 1, "dead-code"), ("src/core/a.ts", 2, "dead-code")],
                 [("src/core/a.ts", 1, "dead-code"), ("src/core/a.ts", 2, "dead-code")],
                 id="a chain of ports nothing uses is reported whole"),
    pytest.param("export interface Lookups { exists(p: string): boolean }\n\n"
                 "export function a<T extends Lookups>(l?: T): number {\n  return 1;\n}\n", [], [],
                 id="an exported port a used function's type parameter is constrained by"),
])
def test_a_typescript_type_used_by_its_shape_is_no_dead_code(tmp_path, core, dead, weak):
    result = checked(tmp_path, {"src/core/a.ts": core}, DEAD_CODE)
    assert (found(result), [(w.file, w.line, w.rule) for w in result.enforcement.weak if w.file != "src/extension.ts"]) == (
        dead, weak)


def test_a_declaration_imported_by_its_exported_name_through_a_barrel_of_every_name_is_no_dead_code(tmp_path):
    files = {"src/core/a.ts": "function a(): number {\n  return 1;\n}\n\nexport { a as b };\n",
             "src/core/index.ts": 'export * from "./a.ts";\n',
             "src/vscode/v.ts": 'import { b as one } from "../core/index.ts";\n\nexport const v = one();\n'}
    result = checked(tmp_path, files, DEAD_CODE)
    assert (found(result), [(w.file, w.line, w.rule) for w in result.enforcement.weak]) == (
        [], [("src/extension.ts", 3, "dead-code")])


@pytest.mark.parametrize("barrel", [
    pytest.param('export * from "./a.ts";\n', id="every name"),
    pytest.param('export { b } from "./a.ts";\n', id="by name"),
    pytest.param('export { b as c } from "./a.ts";\n', id="under another name"),
])
def test_a_declaration_imported_by_its_exported_name_through_a_barrel_that_is_no_index_file_is_no_dead_code(tmp_path,
                                                                                                         barrel):
    imported = "c as one" if " as c" in barrel else "b as one"
    files = {"src/core/a.ts": "function a(): number {\n  return 1;\n}\n\nexport { a as b };\n",
             "src/core/all.ts": barrel,
             "src/vscode/v.ts": f'import {{ {imported} }} from "../core/all.ts";\n\nexport const v = one();\n'}
    result = checked(tmp_path, files, DEAD_CODE)
    assert (found(result), [(w.file, w.line, w.rule) for w in result.enforcement.weak]) == (
        [], [("src/extension.ts", 3, "dead-code")])


def test_a_declaration_of_a_barrel_of_every_name_shadows_the_name_it_passes_on(tmp_path):
    files = {"src/core/a.ts": "function a(): number {\n  return 1;\n}\n\nexport { a as b };\n",
             "src/core/all.ts": 'export * from "./a.ts";\n\nexport function b(): number {\n  return 2;\n}\n',
             "src/vscode/v.ts": 'import { b } from "../core/all.ts";\n\nexport const v = b();\n'}
    result = checked(tmp_path, files, DEAD_CODE)
    assert [(w.file, w.line, w.rule) for w in result.enforcement.weak] == [
        ("src/core/a.ts", 1, "dead-code"), ("src/extension.ts", 3, "dead-code")]


def test_an_anonymous_default_is_used_only_by_an_import_of_it_not_by_one_of_another_files(tmp_path):
    files = {"src/core/h.ts": "export interface Cfg { go(): number }\n\nexport default { go: () => 1 } satisfies Cfg;\n",
             "src/core/anon.ts": "export default { n: 1 };\n",
             "src/extension.ts": 'import anon from "./core/anon.ts";\nimport { v } from "./vscode/v.ts";\n\n'
                                 'export function activate(): number {\n  return v + anon.n;\n}\n'}
    result = checked(tmp_path, files, DEAD_CODE)
    assert (found(result), [(w.file, w.line) for w in result.enforcement.weak]) == (
        [("src/core/h.ts", 1, "dead-code")], [("src/core/h.ts", 1), ("src/extension.ts", 4)])


def test_a_name_a_barrel_passes_on_under_another_is_followed_to_the_declaration_it_names(tmp_path):
    files = {"src/core/p5.ts": "export interface P5 { go(): number }\n\nexport const S5: P5 = { go: () => 1 };\n",
             "src/core/m.ts": "export function make3(): number {\n  return 3;\n}\n",
             "src/core/index.ts": 'export { S5 as DEFAULT5 } from "./p5.ts";\nimport { make3 as m3 } from "./m.ts";\n\n'
                                  "export { m3 as build3 };\n",
             "src/vscode/v.ts": 'import { DEFAULT5, build3 } from "../core/index.ts";\n\n'
                                "export const v = DEFAULT5.go() + build3();\n"}
    result = checked(tmp_path, files, DEAD_CODE)
    assert (found(result), [(w.file, w.line) for w in result.enforcement.weak]) == (
        [], [("src/core/a.ts", 1), ("src/extension.ts", 3)])


def test_an_entry_point_accepts_a_shape_itself(tmp_path):
    files = {"src/core/api.ts": "export interface Opts { n: number }\n\nexport type Alias = { m: number };\n"}
    profile = DEAD_CODE.replace("{tests_only: true}",
                                "{tests_only: true, entry_points: [core/api.ts:Opts, core/api.ts:Alias]}")
    result = checked(tmp_path, files, profile)
    assert ([(w.file, w.line) for w in result.enforcement.weak],
            [(e.file, e.line) for e in result.enforcement.entry_points]) == (
        [("src/extension.ts", 3)], [("src/core/api.ts", 1), ("src/core/api.ts", 3)])


PAGE = "export interface Port { go(): number }\n\nexport default function (p: Port): number {\n  return p.go();\n}\n"
"""A file whose default export, with no name of its own, takes a port."""


@pytest.mark.parametrize("extra, imports, taking", [
    pytest.param({}, "", '  const m = await import("./core/page.ts");\n  return m.default({ go: () => 1 });\n',
                 id="a literal dynamic import"),
    pytest.param({}, 'import * as page from "./core/page.ts";\n', "  return page.default({ go: () => 1 });\n",
                 id="a namespace import"),
    pytest.param({}, "", '  const r = require("./core/page.ts");\n  return r.default({ go: () => 1 });\n',
                 id="a require"),
    pytest.param({"src/core/index.ts": 'export * as ns from "./page.ts";\n'}, 'import { ns } from "./core/index.ts";\n',
                 "  return ns.default({ go: () => 1 });\n", id="a namespace a barrel passes on"),
])
def test_an_anonymous_default_of_a_file_taken_whole_is_used(tmp_path, extra, imports, taking):
    files = {**extra, "src/core/page.ts": PAGE,
             "src/extension.ts": f"{imports}export async function activate(): Promise<number> {{\n{taking}}}\n"}
    assert found(checked(tmp_path, files, DEAD_CODE)) == []


def test_a_default_export_is_not_passed_on_by_a_barrel_of_every_name_as_tsc_does_not(tmp_path):
    files = {"src/core/a.ts": "export default function a(): number {\n  return 1;\n}\n",
             "src/core/index.ts": 'export * from "./a.ts";\n',
             "src/vscode/v.ts": 'import one from "../core/index.ts";\n\nexport const v = one();\n'}
    result = checked(tmp_path, files, DEAD_CODE)
    assert [(w.file, w.line, w.rule) for w in result.enforcement.weak] == [
        ("src/core/a.ts", 1, "dead-code"), ("src/extension.ts", 3, "dead-code")]


def test_a_computed_import_is_unresolved_and_no_libraries_finding(tmp_path):
    core = ("export async function a(name: string): Promise<number> {\n  const m = await import(name);\n"
            "  return m.n;\n}\n")
    result = checked(tmp_path, {"src/core/a.ts": core})
    assert (found(result), [(u.item.file, u.item.line) for u in result.enforcement.unresolved]) == (
        [], [("src/core/a.ts", 2)])


def test_a_name_imported_from_a_file_beside_a_folder_of_that_name_is_a_name_of_that_file_not_the_folder_s_file(tmp_path):
    files = {"src/core/x.ts": "export const y = 1;\n", "src/core/x/y.ts": "export const y = 2;\n",
             "src/vscode/a.ts": 'import { y } from "../core/x.ts";\n\nexport const b = y;\n'}
    assert [str(v) for v in checked(tmp_path, files, INNER).violations] == [
        "src/vscode/a.ts:1: vscode/ may not import inner/ (src.core.x)"]


def test_a_name_imported_from_a_folder_is_a_name_of_its_index_file_though_the_folder_holds_a_file_of_that_name(tmp_path):
    files = {"src/core/index.ts": 'export { a } from "./a.ts";\n',
             "src/vscode/v.ts": 'import { a } from "../core";\n\nexport const v = a();\n',
             "test/core/a.test.ts": 'import { a } from "../../src/core/index.ts";\n'}
    assert found(checked(tmp_path, files, PACKAGE_ONLY)) == []


def test_a_name_of_a_shared_part_one_user_imports_relatively_is_found(tmp_path):
    shared = PROFILE.replace("    uses: {never: ambient}\n", "    uses: {never: ambient}\n    shared: 2\n")
    assert found(checked(tmp_path, {}, shared)) == [("src/core/a.ts", 1, "shared")]


def test_where_answers_for_a_typescript_path(tmp_path, monkeypatch):
    write(tmp_path, {**FILES, "t.yaml": PROFILE})
    monkeypatch.chdir(tmp_path)
    located = build_controllers().rules.locate(Locate(Path("src/core/new.ts"), tmp_path, tmp_path / "src", "t.yaml",
                                                      tmp_path / "test"))
    assert isinstance(located, Located), located
    assert isinstance(located.where, InPart) and isinstance(located.where.tested, CoveringTest), located.where
    assert (located.where.part.name, located.where.tested.folder, located.where.tested.file) == (
        "core", "test/core/", "new.test.ts")
