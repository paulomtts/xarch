"""The TypeScript project's settings through the wired check: an import through a tsconfig alias, written in the
tsconfig or in a base it extends (a file of the project or a package in node_modules), through package.json's imports
or the package's own name, is checked as an import of the file it reaches; an import those settings cannot follow is
listed unresolved; and an edited tsconfig is read afresh through the cache."""
import json
from pathlib import Path

from tests.bootstrap.project import app_check, write
from xarch.bootstrap.wiring import CACHE, build_controllers
from xarch.modules.rules.contract import AppChecked, CheckApp

PROFILE = """\
name: s
language: typescript
parts:
  core/:
    role: the rules
    imports: {may: []}
  vscode/:
    role: the editor's side
    imports: {may: [parts.core]}
"""


def TS(options: dict) -> str:
    return json.dumps({"compilerOptions": options})


def project(tmp_path: Path, files: dict[str, str], import_line: str) -> Path:
    """The app src of a project at tmp_path with the profile, the settings files and src/core/a.ts importing on its
    second line; returns the app's folder."""
    write(tmp_path, {"s.yaml": PROFILE, "src/vscode/v.ts": "export const v = 1;\n",
                     "src/core/a.ts": f"export const a = 1;\n{import_line}\n", **files})
    return tmp_path / "src"


def found(result: AppChecked) -> list[tuple[str, int, str]]:
    return [(v.file, v.line, v.rule) for v in result.violations]


def unresolved(result: AppChecked) -> list[tuple[str, int]]:
    return [(u.item.file, u.item.line) for u in result.enforcement.unresolved]


def checked(tmp_path: Path, files: dict[str, str], import_line: str) -> AppChecked:
    return app_check(project(tmp_path, files, import_line), str(tmp_path / "s.yaml"))


def test_a_paths_alias_across_parts_is_found_at_the_alias_line(tmp_path):
    result = checked(tmp_path, {"tsconfig.json": TS({"paths": {"@app/*": ["src/*"]}})}, 'import { v } from "@app/vscode/v";')
    assert (found(result), unresolved(result)) == ([("src/core/a.ts", 2, "may-import")], [])


def test_paths_written_in_an_extended_base_are_followed(tmp_path):
    result = checked(tmp_path, {"tsconfig.json": '{"extends": "./tsconfig.base.json"}',
                                "tsconfig.base.json": TS({"paths": {"@app/*": ["src/*"]}})}, 'import { v } from "@app/vscode/v";')
    assert found(result) == [("src/core/a.ts", 2, "may-import")]


def test_an_extends_of_a_package_present_is_followed_and_one_absent_lists_every_bare_import_unresolved(tmp_path):
    files = {"tsconfig.json": '{"extends": "@acme/tsconfig"}',
             "node_modules/@acme/tsconfig/tsconfig.json": TS({"paths": {"@app/*": ["../../../src/*"]}})}
    present = checked(tmp_path / "present", files, 'import { v } from "@app/vscode/v";')
    absent = checked(tmp_path / "absent", {"tsconfig.json": '{"extends": "@acme/tsconfig"}'},
                     'import { v } from "@app/vscode/v";\nimport * as vscode from "vscode";\nimport "node:fs";')
    assert (found(present), unresolved(absent)) == (
        [("src/core/a.ts", 2, "may-import")], [("src/core/a.ts", 2), ("src/core/a.ts", 3)])


def test_an_allowed_package_under_an_unfollowable_extends_is_listed_unresolved_and_breaks_no_libraries_rule(tmp_path):
    files = {"tsconfig.json": '{"extends": "./nope.json"}',
             "s.yaml": PROFILE.replace("imports: {may: []}", "imports: {may: [], libraries: [vscode]}")}
    result = checked(tmp_path, files, 'import { window } from "vscode/sub";\nimport { x } from "@x/m";')
    assert (found(result), unresolved(result)) == ([], [("src/core/a.ts", 2), ("src/core/a.ts", 3)])


def test_a_settings_file_that_does_not_parse_is_named_beside_each_import_it_leaves_unresolved(tmp_path):
    result = checked(tmp_path, {"tsconfig.json": "{}", "package.json": '{"name": '}, 'import * as vscode from "vscode";')
    assert [u.sentence for u in result.enforcement.unresolved] == [
        'src/core/a.ts:2: import "vscode" names no file of the app: the settings that govern its file cannot be '
        "followed: package.json does not parse as JSONC: Expecting value: line 1 column 10 (char 9)"]


def test_a_hash_import_to_source_is_followed_and_one_to_built_output_is_unresolved(tmp_path):
    imports = {"imports": {"#vscode/*": "./src/vscode/*.ts", "#built": "./dist/built.js"}}
    result = checked(tmp_path, {"package.json": json.dumps(imports)},
                     'import { v } from "#vscode/v";\nimport { b } from "#built";')
    assert (found(result), unresolved(result)) == ([("src/core/a.ts", 2, "may-import")], [("src/core/a.ts", 3)])


def test_a_self_reference_by_package_name_is_followed(tmp_path):
    package = {"name": "pjx", "exports": {"./vscode": {"types": "./src/vscode/v.ts", "default": "./dist/vscode/v.js"}}}
    result = checked(tmp_path, {"package.json": json.dumps(package)}, 'import { v } from "pjx/vscode";')
    assert found(result) == [("src/core/a.ts", 2, "may-import")]


def test_jsonc_settings_with_comments_and_trailing_commas_are_read(tmp_path):
    settings = '{\n  // the aliases\n  "compilerOptions": {"paths": {"@app/*": ["src/*",],}, /* none else */},\n}\n'
    result = checked(tmp_path, {"tsconfig.json": settings}, 'import { v } from "@app/vscode/v";')
    assert found(result) == [("src/core/a.ts", 2, "may-import")]


def test_an_edited_tsconfig_is_read_afresh_through_the_cache(tmp_path, monkeypatch):
    app = project(tmp_path / "p", {"tsconfig.json": TS({"paths": {"@app/*": ["src/core/*"]}}),
                                   "src/core/v.ts": "export const v = 2;\n"}, 'import { v } from "@app/v";')
    controllers = build_controllers(environment={CACHE: str(tmp_path / "cache")})
    first = controllers.rules.check_app(CheckApp(app, str(tmp_path / "p" / "s.yaml"), app.parent, None))
    (tmp_path / "p" / "tsconfig.json").write_text(TS({"paths": {"@app/*": ["src/vscode/*"]}}))
    second = build_controllers(environment={CACHE: str(tmp_path / "cache")}).rules.check_app(
        CheckApp(app, str(tmp_path / "p" / "s.yaml"), app.parent, None))
    assert isinstance(first, AppChecked) and isinstance(second, AppChecked)
    assert (found(first), found(second), list((tmp_path / "cache").iterdir()) != []) == (
        [], [("src/core/a.ts", 2, "may-import")], True)
