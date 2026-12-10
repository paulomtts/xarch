"""The TypeScript reader follows a bare import through the project's own settings as tsc does: the nearest
tsconfig.json with its extends chain, baseUrl and paths, the nearest package.json's imports and its own name through
exports; an import those settings match but cannot follow, and every bare import of a file whose extends chain cannot
be followed, is unresolved, never a package. No settings are read above the project folder, nor for a text in no
file."""
import json

import pytest

from tests.modules.rules.adapters.ts_files import parsed_ts, read_ts
from xarch.modules.rules.domain.parsed import Use

TARGETS = {"src/core/m.ts": "export const m = 1;\n", "src/b/m.ts": "export const m = 2;\n",
           "src/other/m.ts": "export const m = 3;\n"}
"""The files the settings' targets may find."""


def TS(options: dict) -> str:
    return json.dumps({"compilerOptions": options})


def imported(project, files: dict[str, str], text: str):
    """The imports of src/a.ts holding text, read below src after files and the targets are written below project."""
    return read_ts(project, {**TARGETS, **files, "src/a.ts": text}, "a.ts").imports


@pytest.mark.parametrize("files, specifier, expected", [
    pytest.param({"tsconfig.json": TS({"paths": {"@core/*": ["src/core/*"]}})}, "@core/m", (("src", "core", "m"), False, False),
                 id="paths"),
    pytest.param({"tsconfig.json": '{"extends": "./base.json"}', "base.json": TS({"paths": {"@core/*": ["src/core/*"]}})},
                 "@core/m", (("src", "core", "m"), False, False), id="extends, with or without .json"),
    pytest.param({"tsconfig.json": '{"extends": "./base"}', "base.json": TS({"paths": {"@core/*": ["src/core/*"]}})},
                 "@core/m", (("src", "core", "m"), False, False), id="extends without .json"),
    pytest.param({"tsconfig.json": '{"extends": ["./a.json", "./b.json"]}', "a.json": TS({"paths": {"@x/*": ["src/core/*"]}}),
                  "b.json": TS({"paths": {"@x/*": ["src/b/*"]}})}, "@x/m", (("src", "b", "m"), False, False),
                 id="a later base overrides"),
    pytest.param({"tsconfig.json": '{"extends": "./base.json", "compilerOptions": {"paths": {"@a/*": ["src/core/*"]}}}',
                  "base.json": TS({"paths": {"@b/*": ["src/core/*"]}})}, "@b/m", (("@b/m",), False, False),
                 id="paths replaced whole"),
    pytest.param({"tsconfig.json": '{"extends": "./config/base.json"}',
                  "config/base.json": TS({"baseUrl": "..", "paths": {"~/*": ["src/*"]}})},
                 "~/core/m", (("src", "core", "m"), False, False), id="baseUrl read from the config that writes it"),
    pytest.param({"tsconfig.json": '{"extends": "./config/base.json"}', "config/base.json": TS({"paths": {"~/*": ["../src/*"]}})},
                 "~/core/m", (("src", "core", "m"), False, False), id="paths read from their config's folder"),
    pytest.param({"tsconfig.json": TS({"paths": {"@/*": ["src/*"], "@/core/*": ["src/other/*"]}})}, "@/core/m",
                 (("src", "other", "m"), False, False), id="the longest prefix"),
    pytest.param({"tsconfig.json": TS({"paths": {"@/core/m": ["src/b/m.ts"], "@/core/*": ["src/core/*"]}})}, "@/core/m",
                 (("src", "b", "m"), False, False), id="an exact key over a pattern"),
    pytest.param({"tsconfig.json": TS({"paths": {"@x/*": ["src/missing/*", "src/core/*"]}})}, "@x/m",
                 (("src", "core", "m"), False, False), id="the first target that finds a file"),
    pytest.param({"tsconfig.json": TS({"paths": {"@x/*": ["src/missing/*"]}})}, "@x/m", (("@x/m",), False, False),
                 id="a match with no file goes on to the package"),
    pytest.param({"tsconfig.json": TS({"baseUrl": "src", "paths": {"core/*": ["missing/*"]}})}, "core/m",
                 (("src", "core", "m"), False, False), id="a match with no file goes on to baseUrl"),
    pytest.param({"tsconfig.json": TS({"paths": {"#x/*": ["src/missing/*"]}})}, "#x/m", (("#x/m",), False, True),
                 id="a match with no file and nothing after it is unresolved"),
    pytest.param({"tsconfig.json": TS({"baseUrl": "src"})}, "core/m", (("src", "core", "m"), False, False), id="baseUrl alone"),
    pytest.param({"tsconfig.json": TS({"baseUrl": "src"})}, "vscode", (("vscode",), False, False),
                 id="baseUrl alone, finding no file, leaves a package"),
    pytest.param({"package.json": '{"imports": {"#core/*": {"types": "./src/core/*.ts", "default": "./dist/core/*.js"}}}'},
                 "#core/m", (("src", "core", "m"), False, False), id="imports: types first"),
    pytest.param({"package.json": '{"imports": {"#d": {"import": "./src/b/m.ts", "node": "./src/core/m.ts"}}}'},
                 "#d", (("src", "b", "m"), False, False), id="imports: import before node"),
    pytest.param({"package.json": '{"imports": {"#d": {"node": "./src/core/m.ts", "import": "./src/b/m.ts"}}}'},
                 "#d", (("src", "core", "m"), False, False), id="imports: conditions in the order the object writes them"),
    pytest.param({"package.json": '{"imports": {"#d": {"default": "./src/b/m.ts", "types": "./src/core/m.ts"}}}'},
                 "#d", (("src", "b", "m"), False, False), id="imports: default written first is taken first"),
    pytest.param({"package.json": '{"imports": {"#d": {"require": "./src/core/m.ts", "node": "./src/other/m.ts"}}}'},
                 "#d", (("src", "other", "m"), False, False), id="imports: a condition not taken is passed over"),
    pytest.param({"package.json": '{"imports": {"#d": {"types": "./dist/d.d.ts", "default": "./src/b/m.ts"}}}'},
                 "#d", (("src", "b", "m"), False, False), id="imports: a condition that finds no file falls through"),
    pytest.param({"package.json": '{"imports": {"#d": {"node": {"require": "./src/core/m.ts", "import": "./src/b/m.ts"}}}}'},
                 "#d", (("src", "b", "m"), False, False), id="imports: nested conditions"),
    pytest.param({"package.json": '{"imports": {"#x/*": {"node": {"types": "./src/*/m.ts"}, "default": "./dist/*.js"}}}'},
                 "#x/other", (("src", "other", "m"), False, False), id="imports: a pattern with nested conditions"),
    pytest.param({"package.json": '{"imports": {"#d": "./dist/d.js"}}'}, "#d", (("#d",), False, True),
                 id="built output is unresolved"),
    pytest.param({"package.json": '{"imports": {"#e": "./src/core/m.ts"}}'}, "#d", (("#d",), False, True), id="no key matches"),
    pytest.param({"package.json": '{"name": "pjx", "exports": {".": "./src/index.ts", "./core": "./src/core/m.ts"}}'},
                 "pjx/core", (("src", "core", "m"), False, False), id="a self-reference through exports"),
    pytest.param({"package.json": '{"name": "pjx", "exports": {"./core": "./src/core/m.ts"}}'},
                 "pjx/other", (("pjx/other",), False, True), id="a self-reference exports does not resolve"),
    pytest.param({"tsconfig.json": '{"extends": "./missing.json"}'}, "vscode", (("vscode",), False, True),
                 id="an unfollowable chain"),
    pytest.param({"tsconfig.json": '{"extends": "./a.json"}', "a.json": '{"extends": "./tsconfig.json"}'}, "vscode",
                 (("vscode",), False, True), id="a cycle"),
    pytest.param({"tsconfig.json": '{"compilerOptions": {'}, "vscode", (("vscode",), False, True),
                 id="a tsconfig that does not parse"),
    pytest.param({"tsconfig.json": '{"extends": "@tsconfig/node22/tsconfig.json"}',
                  "node_modules/@tsconfig/node22/tsconfig.json": TS({"paths": {"@x/*": ["../../../src/core/*"]}})},
                 "@x/m", (("src", "core", "m"), False, False), id="a package extends found in node_modules"),
    pytest.param({"tsconfig.json": '{"extends": "@tsconfig/node22"}',
                  "node_modules/@tsconfig/node22/tsconfig.json": TS({"baseUrl": "../../..", "paths": {"@x/*": ["src/b/*"]}})},
                 "@x/m", (("src", "b", "m"), False, False), id="a bare package extends reads its tsconfig.json"),
    pytest.param({"tsconfig.json": '{"extends": "@tsconfig/node22"}'}, "vscode", (("vscode",), False, True),
                 id="a package extends absent"),
    pytest.param({"tsconfig.json": '{ // c\n "compilerOptions": {"paths": {"@core/*": ["src/core/*",],},}, }'}, "@core/m",
                 (("src", "core", "m"), False, False), id="JSONC"),
    pytest.param({"src/tsconfig.json": TS({"paths": {"@core/*": ["core/*"]}}), "tsconfig.json": TS({})}, "@core/m",
                 (("src", "core", "m"), False, False), id="the nearest tsconfig governs"),
])
def test_a_bare_specifier_is_resolved_as_tsc_resolves_it(tmp_path, files, specifier, expected):
    found = imported(tmp_path / "p", files, f'import {{ m }} from "{specifier}";\n')
    assert [(i.module, i.relative, i.unresolved) for i in found] == [expected]


@pytest.mark.parametrize("specifier, expected", [
    pytest.param("node:test", (("node:test",), True, False), id="node:test"),
    pytest.param("vscode", (("vscode",), False, False), id="an outside package"),
    pytest.param("fs", (("node:fs",), True, False), id="a builtin written bare"),
])
def test_a_catch_all_paths_pattern_that_finds_no_file_goes_on_as_tsc_does(tmp_path, specifier, expected):
    found = imported(tmp_path / "p", {"tsconfig.json": TS({"paths": {"*": ["types/*"]}})},
                     f'import {{ m }} from "{specifier}";\n')
    assert [(i.module, i.standard, i.unresolved) for i in found] == [expected]


def test_a_tsconfig_above_the_project_folder_is_never_read(tmp_path):
    (tmp_path / "tsconfig.json").write_text(TS({"paths": {"@core/*": ["p/src/core/*"]}}))
    found = imported(tmp_path / "p", {}, 'import { m } from "@core/m";\n')
    assert [(i.module, i.relative, i.unresolved) for i in found] == [(("@core/m",), False, False)]


def test_an_unfollowable_chain_leaves_standard_and_relative_imports_as_they_are(tmp_path):
    found = imported(tmp_path / "p", {"tsconfig.json": '{"extends": "./missing.json"}'},
                     'import "node:fs";\nimport { m } from "./core/m.ts";\n')
    assert [(i.module, i.standard, i.unresolved) for i in found] == [(("node:fs",), True, False), (("core", "m"), False, False)]


GOVERN = "the settings that govern its file cannot be followed: "
"""How the reader begins to say why a bare import of a file whose settings cannot be followed is unresolved."""


@pytest.mark.parametrize("files, why", [
    pytest.param({"tsconfig.json": '{"compilerOptions": {\n'},
                 "tsconfig.json does not parse as JSONC: Expecting property name enclosed in double quotes: line 2 "
                 "column 1 (char 22)", id="a tsconfig that does not parse"),
    pytest.param({"tsconfig.json": "{}", "package.json": '{"name": '},
                 "package.json does not parse as JSONC: Expecting value: line 1 column 10 (char 9)",
                 id="a package.json that does not parse"),
    pytest.param({"tsconfig.json": '{"extends": "./base.json"}', "base.json": "[1]"},
                 "base.json holds no JSON object", id="an extended config that holds no object"),
    pytest.param({"tsconfig.json": '{"extends": "./missing.json"}'},
                 'tsconfig.json extends "./missing.json", which is not found below the project folder',
                 id="an extends target not found"),
    pytest.param({"tsconfig.json": '{"extends": "./a.json"}', "a.json": '{"extends": "./tsconfig.json"}'},
                 'a.json extends "./tsconfig.json", which extends it in turn', id="a cycle"),
    pytest.param({"tsconfig.json": '{"extends": 1}'}, "tsconfig.json writes an extends that is no string or list of "
                 "strings", id="an extends tsc does not read"),
    pytest.param({"tsconfig.json": TS({"baseUrl": 1})}, "tsconfig.json writes a baseUrl that is no string",
                 id="a baseUrl tsc does not read"),
    pytest.param({"tsconfig.json": TS({"paths": {"@x/*": "src/*"}})},
                 "tsconfig.json writes paths that are not lists of strings by key", id="paths tsc does not read"),
    pytest.param({"tsconfig.json": '{"compilerOptions": []}'}, "tsconfig.json writes compilerOptions that are no "
                 "object", id="compilerOptions tsc does not read"),
    pytest.param({"tsconfig.json": TS({"baseUrl": "../.."})},
                 'tsconfig.json writes "../..", which lies outside the project folder', id="a path outside the project"),
])
def test_a_bare_import_of_a_file_whose_settings_cannot_be_followed_says_which_file_and_why(tmp_path, files, why):
    found = imported(tmp_path / "p", files, 'import * as vscode from "vscode";\nimport "node:fs";\n')
    assert [(i.module, i.unresolved, i.why) for i in found] == [(("vscode",), True, GOVERN + why),
                                                                (("node:fs",), False, "")]


def test_an_import_that_finds_no_file_says_no_more_than_that(tmp_path):
    found = imported(tmp_path / "p", {"package.json": '{"imports": {"#d": "./dist/d.js"}}'},
                     'import { d } from "#d";\nimport { g } from "./gone";\n')
    assert [(i.unresolved, i.why) for i in found] == [(True, ""), (True, "")]


def test_an_import_a_setting_resolves_binds_its_names_as_a_relative_import_does(tmp_path):
    files = {"tsconfig.json": TS({"paths": {"@/*": ["src/*"]}})}
    uses = read_ts(tmp_path / "p", {**TARGETS, **files, "src/a.ts": 'import { m } from "@/core/m";\nm();\n'}, "a.ts").uses
    assert Use(2, ("src", "core", "m", "m"), 0) in uses


def test_a_text_in_no_file_reads_no_settings(tmp_path):
    assert parsed_ts('import { m } from "@core/m";').imports[0].module == ("@core/m",)
