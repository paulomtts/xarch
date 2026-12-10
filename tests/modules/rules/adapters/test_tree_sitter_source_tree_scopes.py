"""TreeSitterSourceTree's scopes: each name read in the scope TypeScript gives it, a type apart from a value, as the use,
call, method call, parameter call and callback it is, and every name the file mentions."""
import pytest

from tests.modules.rules.adapters.ts_files import read_ts
from xarch.modules.rules.domain.parsed import Call, Callback, ParameterCall, SourceFile, Use

FILES = {"src/lane.ts": "export class Lane {}\n", "src/store.ts": "export interface Store {}\n",
         "src/foo.tsx": "export const Foo = () => null;\n"}
"""The files beside src/a.ts that the rows import."""


def read_a(tmp_path, text, name="a.ts") -> SourceFile:
    """src/<name> holding text, read beside the files the rows import."""
    return read_ts(tmp_path, {**FILES, f"src/{name}": text}, name)


def test_a_local_process_is_never_the_global_one(tmp_path):
    text = 'import { spawn } from "node:child_process";\nexport function run() {\n  const process = spawn("x");\n  process.kill();\n}\n'
    uses = read_a(tmp_path, text).uses
    assert Use(3, ("node:child_process", "spawn"), 2) in uses
    assert not [u for u in uses if u.name[:2] == ("globalThis", "process")]


def test_a_type_and_a_value_of_one_name_are_read_each_in_its_space(tmp_path):
    text = 'import { X } from "m";\ninterface X { a: number }\nlet v: X;\nexport const w = X;\n'
    assert [u for u in read_a(tmp_path, text).uses if u.name == ("m", "X")] == [Use(4, ("m", "X"), 2)]


@pytest.mark.parametrize("name, text, use", [
    pytest.param("a.ts", "export function f() { return process.env.X; }", Use(1, ("globalThis", "process", "env", "X"), 0),
                 id="a global"),
    pytest.param("a.ts", "const t = Date.now();", Use(1, ("globalThis", "Date", "now"), 0), id="a global's member"),
    pytest.param("a.ts", "const e = globalThis.process.env;", Use(1, ("globalThis", "process", "env"), 0), id="through globalThis"),
    pytest.param("a.ts", 'import * as vscode from "vscode";\nvscode.window.show();', Use(2, ("vscode", "window", "show"), 1),
                 id="a namespace import"),
    pytest.param("a.ts", 'import * as vscode from "vscode";\nvscode["window"].x;', Use(2, ("vscode", "window", "x"), 1),
                 id="a literal index"),
    pytest.param("a.ts", 'import * as vscode from "vscode";\nvscode.workspace.folders![0].uri;',
                 Use(2, ("vscode", "workspace", "folders", "0", "uri"), 1), id="a number index"),
    pytest.param("a.ts", 'import * as vscode from "vscode";\nvscode.workspace.folders?.[0]?.uri;',
                 Use(2, ("vscode", "workspace", "folders", "0", "uri"), 1), id="a number index on an optional chain"),
    pytest.param("a.ts", 'import { now } from "m";\nconst clock = now;\nclock();', Use(3, ("m", "now"), 2), id="a plain rebinding"),
    pytest.param("a.tsx", 'import { Foo } from "./foo.tsx";\nconst e = <Foo />;', Use(2, ("src", "foo", "Foo"), 0), id="a JSX element"),
    pytest.param("a.ts", 'import * as cp from "node:child_process";\ncp[name]();',
                 Use(2, ("globalThis", "Reflect", "get"), 0, ("node:child_process",)), id="a computed member"),
    pytest.param("a.ts", 'import * as cp from "node:child_process";\ncp[name].x();',
                 Use(2, ("globalThis", "Reflect", "get"), 0, ("node:child_process",)), id="a computed member a chain goes on from"),
    pytest.param("a.ts", 'import * as cp from "node:child_process";\ncp[name]!;',
                 Use(2, ("globalThis", "Reflect", "get"), 0, ("node:child_process",)), id="a computed member under !"),
])
def test_a_name_reaches_what_binds_it(tmp_path, name, text, use):
    assert use in read_a(tmp_path, text, name).uses


@pytest.mark.parametrize("index", ["0", "12"])
def test_a_member_read_by_a_number_written_whole_is_no_computed_member(tmp_path, index):
    text = f'import * as vscode from "vscode";\nvscode.workspace.folders![{index}].uri;'
    assert not [u for u in read_a(tmp_path, text).uses if u.name == ("globalThis", "Reflect", "get")]


@pytest.mark.parametrize("index", ["0x1", "1.5", "1_0", "-1", "1e3", "i + 1"])
def test_a_member_read_by_a_number_in_another_form_is_a_computed_member(tmp_path, index):
    text = f'import * as vscode from "vscode";\nvscode.workspace.folders[{index}];'
    assert Use(2, ("globalThis", "Reflect", "get"), 0, ("vscode", "workspace", "folders")) in read_a(tmp_path, text).uses


@pytest.mark.parametrize("text, never", [
    pytest.param('import { a } from "m";\nfunction f() { { const a = 1; a; } }', ("m", "a"), id="a block's own binding"),
    pytest.param('import * as vscode from "vscode";\nconst { window } = vscode;\nwindow.show();', ("vscode", "window", "show"),
                 id="destructuring"),
    pytest.param('import { e } from "m";\ntry {} catch (e) { e; }', ("m", "e"), id="a catch parameter"),
    pytest.param('import { f } from "m";\nfunction g() { f(); function f() {} }', ("m", "f"), id="a hoisted declaration"),
    pytest.param('import { v } from "m";\nfunction g() { v; var v = 1; }', ("m", "v"), id="a hoisted var"),
    pytest.param('import { a } from "m";\nnamespace a {}\na.b;', ("m", "a", "b"), id="a namespace"),
    pytest.param('import { a } from "m";\nmodule a {}\na.b;', ("m", "a", "b"), id="a namespace by the older keyword"),
])
def test_a_name_another_binding_shadows_is_no_use(tmp_path, text, never):
    assert not [u for u in read_a(tmp_path, text).uses if u.name == never]


def test_uses_are_found_in_a_deep_expression(tmp_path):
    text = 'import { a } from "m";\nconst x = ' + " + ".join(["a"] * 5000) + ";\n"
    assert len(read_a(tmp_path, text).uses) == 5000


@pytest.mark.parametrize("text, calls", [
    pytest.param('import { spawn } from "node:child_process";\nspawn("python", ["-m"], { a: 1 });',
                 (Call(2, ("node:child_process", "spawn"), (None, None, None), literals=((0, '"python"'),)),), id="a call"),
    pytest.param('import { Lane } from "./lane.ts";\nnew Lane(1);',
                 (Call(2, ("src", "lane", "Lane"), (None,), literals=((0, "1"),)),), id="new"),
    pytest.param('import { mock } from "m";\nimport type { Store } from "./store.ts";\nmock<Store, number>();',
                 (Call(3, ("m", "mock"), types=(("src", "store", "Store"), None)),), id="type arguments"),
    pytest.param('import { f } from "m";\nf("a", \'b\', `c`, `${x}`, 1, -2, true, false, null, undefined);',
                 (Call(2, ("m", "f"), (None,) * 10, literals=((0, '"a"'), (1, "'b'"), (2, "`c`"), (4, "1"), (5, "-2"), (6, "true"),
                                                              (7, "false"), (8, "null"), (9, "undefined"))),),
                 id="literals as written"),
    pytest.param('import { g } from "m";\nexport const run = () => { g(); };', (Call(2, ("m", "g"), function="run"),),
                 id="in a top-level arrow"),
    pytest.param('import { g } from "m";\nclass A { m() { g(); } }', (Call(2, ("m", "g"), function="m"),), id="in a method"),
    pytest.param('import { tag } from "m";\ntag`x`;', (), id="a tagged template is no call"),
])
def test_a_call_whose_callee_an_import_binds(tmp_path, text, calls):
    assert read_a(tmp_path, text).calls == calls


def test_undefined_as_an_argument_is_a_literal_and_no_use(tmp_path):
    read = read_a(tmp_path, 'import { f } from "m";\nf(undefined);')
    assert (read.calls, [u.name for u in read.uses]) == ((Call(2, ("m", "f"), (None,), literals=((0, "undefined"),)),),
                                                         [("m", "f")])


def test_this_holds_a_method_s_calls_through_arrows_but_not_nested_functions(tmp_path):
    text = "class A {\n  m() {\n    this.repo.get(1);\n    const f = () => this.x();\n    function g() { this.y(); }\n  }\n}\n"
    assert [(c.name, c.held) for c in read_a(tmp_path, text).method_calls] == [("get", True), ("x", True), ("y", False)]


@pytest.mark.parametrize("text, found", [
    pytest.param("export function f(p: P) { p.read(); }", (ParameterCall(1, "p", "read"),), id="a parameter's method"),
    pytest.param("export function f(p: P) { p = q; p.read(); }", (), id="a rebound parameter is not read"),
])
def test_a_parameter_s_method_call(tmp_path, text, found):
    assert read_a(tmp_path, text).parameter_calls == found


@pytest.mark.parametrize("text, callback", [
    pytest.param("function f(cb: (x: number) => void) { cb(1); }", Callback(1, "f", "cb", False, True), id="a function type"),
    pytest.param("function h(fn: Function) { fn(); }", Callback(1, "h", "fn", False, True), id="Function"),
    pytest.param("type Spawn = () => void;\nfunction g(s: Spawn) { s(); }", Callback(2, "g", "s", False, False),
                 id="an alias is not read as callable: the partial grade's miss"),
])
def test_a_call_of_a_parameter_by_its_bare_name(tmp_path, text, callback):
    assert read_a(tmp_path, text).callbacks == (callback,)


def test_an_object_literal_s_method_binds_this_anew(tmp_path):
    text = "class A {\n  m() {\n    const o = { n() { this.y(); } };\n    this.z();\n  }\n}\n"
    assert [(c.name, c.held) for c in read_a(tmp_path, text).method_calls] == [("y", False), ("z", True)]


def test_the_file_names_every_name_it_mentions_types_included_but_what_a_declaration_declares(tmp_path):
    text = ('import { a as b } from "m";\nclass C {\n  x: T;\n  m(p: P) { b.c({ d }); }\n}\nfunction f(q) {}\n'
            "interface I { s(): void; t: U }\ntype Z = V;\nenum E { K }\nnamespace N {}\n")
    assert read_a(tmp_path, text).named == frozenset({"a", "b", "x", "T", "P", "c", "d", "t", "U", "V", "K"})


def test_a_class_of_the_file_binds_its_name(tmp_path):
    uses = read_a(tmp_path, "class Map {}\nexport const m = new Map();\n").uses
    assert not [u for u in uses if u.name[:2] == ("globalThis", "Map")]
