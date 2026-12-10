"""TreeSitterSourceTree's imports: each statement and call that imports, a relative specifier named by the file it
finds as NodeNext and bundlers find it, a test's import of the app named from the project folder, a bare specifier as
its package then its subpath, what cannot be followed listed as unresolved, and which names an import takes the file
never mentions."""
import pytest

from tests.modules.rules.adapters.ts_files import DATA, STANDARD, parsed_ts, read_ts
from xarch.kernel.source import Import
from xarch.modules.rules.adapters.read_cache import ReadCache
from xarch.modules.rules.adapters.tree_sitter_source_tree import ENDINGS, INDEX, TreeSitterSourceTree
from xarch.platform.filesystem import FileSystem
from xarch.platform.jsonc import JsoncReader

FILES = {"src/vscode/config.ts": "", "src/core/manifest.ts": "", "src/core/index.ts": "", "src/core/view.tsx": "",
         "src/core/types.d.ts": "", "src/index.ts": "", "test/core/a.test.ts": "", "src/vscode/esm.mts": "",
         "src/vscode/common.cts": "", "src/widgets/index.tsx": ""}
"""The files of the project the tests' imports name."""


@pytest.mark.parametrize("specifier, module, relative, up, unresolved", [
    pytest.param("./config.ts", ("config",), True, 0, False, id="a sibling as written"),
    pytest.param("../core/manifest.ts", ("core", "manifest"), True, 1, False, id="one folder up and down"),
    pytest.param("./config.js", ("config",), True, 0, False, id="NodeNext's .js names the .ts"),
    pytest.param("../core/view.jsx", ("core", "view"), True, 1, False, id=".jsx names the .tsx"),
    pytest.param("../core/view.js", ("core", "view"), True, 1, False, id=".js names a .tsx when there is no .ts"),
    pytest.param("../core/types.js", ("core", "types.d"), True, 1, False, id=".js names a .d.ts"),
    pytest.param("./esm.mjs", ("esm",), True, 0, False, id=".mjs names the .mts"),
    pytest.param("./common.cjs", ("common",), True, 0, False, id=".cjs names the .cts"),
    pytest.param("../widgets", ("widgets",), True, 1, False, id="a folder by its index.tsx"),
    pytest.param("./config", ("config",), True, 0, False, id="no ending"),
    pytest.param("../core/types", ("core", "types.d"), True, 1, False, id="a declaration file"),
    pytest.param("../core", ("core",), True, 1, False, id="a folder by its index file"),
    pytest.param("../core/index.ts", ("core",), True, 1, False, id="the index file stands for its folder"),
    pytest.param("./gone.ts", ("gone",), True, 0, True, id="no file is unresolved"),
])
def test_a_relative_specifier_names_the_file_it_finds(tmp_path, specifier, module, relative, up, unresolved):
    files = FILES | {"src/vscode/x.ts": f'import {{ a }} from "{specifier}";\n'}
    (imported,) = read_ts(tmp_path, files, "vscode/x.ts").imports
    assert imported == Import(1, module, ("a",), relative, up, written=specifier, unresolved=unresolved)


@pytest.mark.parametrize("specifier, module, up", [
    pytest.param("./a/../gone.ts", ("gone",), 0, id="a folder entered and left again is no step"),
    pytest.param("../x/../../gone", ("gone",), 2, id="a climb after a step counts as a climb"),
    pytest.param("./gone.js", ("gone",), 0, id="NodeNext's .js names the file it stands for"),
    pytest.param("./gone.mjs", ("gone",), 0, id=".mjs too"),
    pytest.param("./gone/index.js", ("gone",), 0, id="an index file written compiled stands for its folder"),
    pytest.param("./gone.d.ts", ("gone",), 0, id="a declaration file names the module it declares"),
    pytest.param("./gone.d.mts", ("gone",), 0, id=".d.mts too"),
    pytest.param("./gone/index.d.ts", ("gone",), 0, id="a declaration file of an index stands for its folder"),
    pytest.param("./styles.css", ("styles.css",), 0, id="an ending of no file the language reads is kept"),
    pytest.param("./gone.js/", ("gone.js",), 0, id="a folder is named as written"),
    pytest.param("./gone.ts/..", (), 0, id="a folder left again names the folder climbed to"),
])
def test_an_unresolved_relative_specifier_is_named_by_where_it_climbs_to_and_the_file_it_names(tmp_path, specifier,
                                                                                               module, up):
    files = FILES | {"src/vscode/x.ts": f'import {{ a }} from "{specifier}";\n'}
    (imported,) = read_ts(tmp_path, files, "vscode/x.ts").imports
    assert (imported.module, imported.relative, imported.up, imported.unresolved) == (module, True, up, True)


@pytest.mark.parametrize("file, specifier, expected", [
    pytest.param("core/x.ts", ".", Import(1, (), ("a",), True, 0, written="."), id="this folder's index"),
    pytest.param("core/x.ts", "./", Import(1, (), ("a",), True, 0, written="./"), id="with a slash"),
    pytest.param("core/x.ts", "..", Import(1, (), ("a",), True, 1, written=".."), id="the folder above's index"),
])
def test_a_dot_specifier_names_the_folder_s_index_file(tmp_path, file, specifier, expected):
    files = FILES | {f"src/{file}": f'import {{ a }} from "{specifier}";\n'}
    assert read_ts(tmp_path, files, file).imports == (expected,)


def test_a_test_reaches_the_app_from_the_project_folder(tmp_path):
    files = FILES | {"test/core/a.test.ts": 'import { m } from "../../src/core/manifest.ts";\n'}
    assert read_ts(tmp_path, files, "core/a.test.ts", root="test").imports == (
        Import(1, ("src", "core", "manifest"), ("m",), written="../../src/core/manifest.ts"),)


def test_an_import_above_the_project_folder_is_unresolved(tmp_path):
    files = FILES | {"test/a.test.ts": 'import { x } from "../../outside/x.ts";\n'}
    (imported,) = read_ts(tmp_path, files, "a.test.ts", root="test").imports
    assert (imported.relative, imported.up, imported.unresolved, imported.module) == (True, 2, True, ("outside", "x"))


@pytest.mark.parametrize("specifier, module, standard", [
    pytest.param("vscode", ("vscode",), False, id="a package"),
    pytest.param("node:fs", ("node:fs",), True, id="a node: builtin"),
    pytest.param("fs", ("node:fs",), True, id="a bare builtin written as node:"),
    pytest.param("fs/promises", ("node:fs", "promises"), True, id="a builtin's subpath"),
    pytest.param("@scope/pkg/sub", ("@scope/pkg", "sub"), False, id="a scoped package and its subpath"),
    pytest.param("sqlite", ("sqlite",), False, id="a builtin Node has only with node: is a package without it"),
    pytest.param("test", ("test",), False, id="test without node: is a package"),
    pytest.param("node:test", ("node:test",), True, id="node:test is the builtin"),
])
def test_a_bare_specifier_is_its_package_then_its_subpath(tmp_path, specifier, module, standard):
    files = FILES | {"src/vscode/x.ts": f'import {{ a }} from "{specifier}";\n'}
    (imported,) = read_ts(tmp_path, files, "vscode/x.ts").imports
    assert imported == Import(1, module, ("a",), standard=standard, written=specifier)


@pytest.mark.parametrize("text, imports", [
    pytest.param('import x from "m";', (Import(1, ("m",), ("default",), written="m", aliases=(("default", "x"),)),),
                 id="default"),
    pytest.param('import { a, b as c } from "m";', (Import(1, ("m",), ("a", "b"), written="m", aliases=(("b", "c"),)),),
                 id="named"),
    pytest.param('import * as ns from "m";', (Import(1, ("m",), None, written="m"),), id="namespace"),
    pytest.param('import "m";', (Import(1, ("m",), None, written="m"),), id="for its effect"),
    pytest.param('import x = require("m");', (Import(1, ("m",), None, written="m"),), id="import-equals"),
    pytest.param('export { a } from "m";', (Import(1, ("m",), ("a",), written="m"),), id="a re-export"),
    pytest.param('export * from "m";', (Import(1, ("m",), ("*",), written="m", every=True,
                                               withheld=frozenset({"default"})),),
                 id="a star re-export, which passes every name on but default, as tsc does"),
    pytest.param('export * as ns from "m";', (Import(1, ("m",), None, written="m"),), id="a namespace re-export"),
    pytest.param('const m = await import("m");', (Import(1, ("m",), None, written="m"),), id="a literal import()"),
    pytest.param("import(name);", (Import(1, (), None, written="import(name)", unresolved=True),),
                 id="a computed import()"),
    pytest.param("require(name);", (Import(1, (), None, written="require(name)", unresolved=True),),
                 id="a computed require"),
    pytest.param('const fs = require("node:fs");', (Import(1, ("node:fs",), None, standard=True, written="node:fs"),),
                 id="require unbound"),
    pytest.param('function f(require) { require("m"); }', (), id="a require a scope binds is no import"),
    pytest.param('import type { X } from "m";', (Import(1, ("m",), ("X",), written="m", type_only=True),),
                 id="import type"),
    pytest.param('export type { X } from "m";', (Import(1, ("m",), ("X",), written="m", type_only=True),),
                 id="export type"),
    pytest.param('import { type A, B } from "m";', (Import(1, ("m",), ("B",), written="m"),
                                                    Import(1, ("m",), ("A",), written="m", type_only=True)),
                 id="one name marked type"),
    pytest.param('import { type A, type B } from "m";', (Import(1, ("m",), ("A", "B"), written="m", type_only=True),),
                 id="every name marked"),
    pytest.param('import {\n  a,\n  b,\n} from "m";', (Import(1, ("m",), ("a", "b"), written="m", last=4),),
                 id="over lines"),
    pytest.param("const m = await import(`m`);", (Import(1, ("m",), None, written="m"),),
                 id="a template with no substitution is a literal"),
    pytest.param('export { a as b } from "m";', (Import(1, ("m",), ("a",), written="m", aliases=(("a", "b"),)),),
                 id="a re-export under another name"),
    pytest.param('import { a } from "/abs/m.ts";',
                 (Import(1, ("/abs/m.ts",), ("a",), written="/abs/m.ts", unresolved=True),), id="a rooted specifier"),
    pytest.param('export {} from "m";', (Import(1, ("m",), None, written="m"),), id="an empty re-export list"),
    pytest.param('import { a } from "#internal";',
                 (Import(1, ("#internal",), ("a",), written="#internal", unresolved=True),),
                 id="a # specifier with no package.json"),
])
def test_each_statement_that_imports_gives_its_import(tmp_path, text, imports):
    assert read_ts(tmp_path, {"src/x.ts": text}, "x.ts").imports == imports


REQUIRED = (Import(1, ("m",), None, written="m"),)
"""What a call of require("m") on line 1 imports."""


@pytest.mark.parametrize("text, imports", [
    pytest.param('{ const require = f; }\nrequire("m");', (Import(2, ("m",), None, written="m"),),
                 id="a block's const binds only in the block"),
    pytest.param('{ const require = f; require("m"); }', (), id="a block's const binds in the block"),
    pytest.param('function f() { if (x) { var require = g; } require("m"); }', (), id="var binds in its function"),
    pytest.param('function f() { var require = g; }\nrequire("m");', (Import(2, ("m",), None, written="m"),),
                 id="var binds in no other function"),
    pytest.param('try {} catch (require) { require("m"); }', (), id="a catch clause binds what it catches"),
    pytest.param('const { require } = x;\nrequire("m");', (), id="destructuring binds"),
    pytest.param('function f({ a: require }) { require("m"); }', (), id="destructuring a parameter binds"),
    pytest.param('declare const require: any;\nrequire("m");', (Import(2, ("m",), None, written="m"),),
                 id="declare binds nothing"),
    pytest.param('const o = { require };\nrequire("m");', (Import(2, ("m",), None, written="m"),),
                 id="a shorthand property is no binding"),
    pytest.param('require("m");', REQUIRED, id="no scope binds it"),
])
def test_a_require_is_an_import_only_where_no_scope_binds_it(text, imports):
    assert parsed_ts(text).imports == imports


def test_the_reader_names_files_with_the_data_file_s_endings_and_index_files():
    assert (ENDINGS, INDEX) == (tuple(DATA["extensions"]), tuple(DATA["package_files"]))


@pytest.mark.parametrize("text, unmentioned", [
    pytest.param('import { a, b } from "m";\na();\n', {(1, "b")}, id="a name never mentioned"),
    pytest.param('import { a } from "m";\nexport { a };\n', {(1, "a")}, id="a name only re-exported"),
    pytest.param('import type { T } from "m";\nlet x: T;\n', set(), id="a type mention counts"),
])
def test_an_import_s_names_are_mentioned_or_not(tmp_path, text, unmentioned):
    assert read_ts(tmp_path, {"src/x.ts": text}, "x.ts").unmentioned == unmentioned


def test_a_text_in_no_file_reads_its_relative_imports_as_unresolved():
    assert parsed_ts('import { a } from "./x.ts";\n').imports[0].unresolved is True


def test_a_file_whose_import_finds_a_file_it_did_not_find_before_is_read_again(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "code").mkdir()
    (tmp_path / "code" / "reader.py").write_text("")
    (tmp_path / "src" / "a.ts").write_text('import { b } from "./b.ts";\n')
    tree = TreeSitterSourceTree(FileSystem(), ReadCache(FileSystem(), tmp_path / "cache", tmp_path / "code"), JsoncReader())
    found = []
    for _ in range(2):
        found += tree.read(tmp_path / "src", [("a.ts",)], standard=STANDARD, private="", special="",
                           language="typescript")
        (tmp_path / "src" / "b.ts").write_text("")
    assert [read.imports[0].unresolved for read in found] == [True, False]
