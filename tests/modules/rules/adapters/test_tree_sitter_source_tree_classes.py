"""TreeSitterSourceTree's declarations of the top level: classes, interfaces and object types read as classes, unions,
constants and enums, the functions the top level binds, which names are public, and the pieces of a file."""
import pytest

from tests.modules.rules.adapters.ts_files import read_ts
from xarch.modules.rules.domain.parsed import Method, Union
from xarch.modules.rules.domain.published import CLASS, FUNCTION, METHOD, Piece

BASE = {"src/base.ts": "export class Base {}\n"}
"""The file beside src/a.ts that the rows import."""


@pytest.mark.parametrize("text, name, fields, expected", [
    pytest.param('import { Base } from "./base.ts";\nexport class S extends Base implements Port, Other {}', "S",
                 ("bases", "base_names", "public"),
                 ((("src", "base", "Base"), ("Port",), ("Other",)), ("Base", "Port", "Other"), True),
                 id="extends then implements, each followed through its import or kept as written"),
    pytest.param("class B<T> extends Base<T> {}", "B", ("base_names", "public"), (("Base",), False),
                 id="generics dropped, not exported"),
    pytest.param("export default class {}", "default", ("public",), (True,), id="an anonymous default class"),
    pytest.param("export interface Port { read(): string; }", "Port", ("interface", "record", "methods"),
                 (True, False, (Method(1, "read", "string"),)), id="an interface with a method is a port"),
    pytest.param("export interface Shape { a: number; b: string }", "Shape", ("interface", "record", "fields", "types"),
                 (False, True, ("a", "b"), ("number", "string")), id="an interface of fields is a record"),
    pytest.param("interface Run { (x: number): void }", "Run", ("interface",), (True,), id="a call signature is a port"),
    pytest.param("export type Opts = { a: number; readonly b: string };", "Opts", ("record", "fields"), (True, ("a", "b")),
                 id="an object type"),
    pytest.param("export type R = Readonly<{ a: number }>;", "R", ("immutable",), (True,), id="Readonly<...>"),
    pytest.param("class P { constructor(private readonly x: X, public y: number) {} }", "P", ("fields", "types", "immutable"),
                 (("x", "y"), ("X", "number"), False), id="parameter properties"),
    pytest.param("class Q { readonly a: number; constructor(readonly b: string) {} }", "Q", ("immutable", "record"),
                 (True, True), id="every field readonly, no method but the constructor"),
    pytest.param("class N {}", "N", ("immutable",), (False,), id="no field is not immutable"),
    pytest.param("class S { static n: number = 1; m = new Map(); a: string; constructor() { this.z = 1; } }", "S",
                 ("fields", "attributes"), (("a",), ("n", "m", "a", "z")), id="static and unannotated are attributes only"),
    pytest.param("class A { constructor() {} get v(): number { return 1; } m(): void {} #p() {} }", "A", ("methods",),
                 ((Method(1, "constructor", None), Method(1, "v", "number"), Method(1, "m", "void"), Method(1, "#p", None)),),
                 id="methods"),
    pytest.param("export class BlockError extends Error {}", "BlockError", ("exception",), (True,), id="a builtin error"),
    pytest.param("class E extends Error {}\nclass F extends E {}", "F", ("exception",), (True,), id="a class earlier that is one"),
    pytest.param('import { Error } from "m";\nclass X extends Error {}', "X", ("exception",), (False,),
                 id="an Error the module binds"),
    pytest.param("class C extends Base { x: T = make(); m(p: U): V { return this.y; } }", "C", ("named",),
                 (frozenset({"Base", "x", "T", "make", "U", "V", "y"}),),
                 id="named: what its bases and body mention, but its own name, its methods' and its parameters'"),
    pytest.param("class E {}\nclass F extends E {}", "F", ("bases", "base_names"), ((None,), ("E",)),
                 id="a base the file binds as a class of its own is none, named by its name"),
    pytest.param("class C { readonly a = 1 }", "C", ("record", "immutable"), (True, True),
                 id="a readonly property with no annotation is enough to be immutable"),
    pytest.param("class C { readonly a: number; b = 1 }", "C", ("immutable",), (False,),
                 id="a property not readonly, annotated or not, is not immutable"),
    pytest.param("interface I extends Error { m(): void }", "I", ("exception",), (False,), id="an interface is no exception"),
    pytest.param('class O {\n  m(): void;\n  m(x?: number): string { return ""; }\n}', "O", ("methods",),
                 ((Method(2, "m", "string"),),), id="overloads as one, at the first line, with the last return annotation"),
    pytest.param("class T { m() { const g = () => { this.a = 1; }; function h() { this.b = 2; } } }", "T", ("attributes",),
                 (("a",),), id="this in a nested arrow, not in a nested function"),
    pytest.param("class X {}\nexport = X;", "X", ("public",), (True,), id="export = makes it public"),
    pytest.param("class X {}\nexport { X };", "X", ("public",), (True,), id="an export list makes it public"),
])
def test_a_class_is_read_as_its_declaration_says(tmp_path, text, name, fields, expected):
    read = read_ts(tmp_path, {**BASE, "src/a.ts": text}, "a.ts")
    (found,) = [klass for klass in read.classes if klass.name == name]
    assert tuple(getattr(found, field) for field in fields) == expected


def test_an_enum_is_a_constant_not_a_class(tmp_path):
    read = read_ts(tmp_path, {**BASE, "src/a.ts": "export enum E { X }"}, "a.ts")
    assert read.classes == ()
    assert read.constants[0].name == "E"


@pytest.mark.parametrize("text, unions", [
    pytest.param("export type Kind = Alpha | Beta;", (Union(1, "Kind", ("Alpha", "Beta")),), id="a union of types"),
    pytest.param('type L = "a" | "b";', (), id="a union of literals is none"),
])
def test_a_union(tmp_path, text, unions):
    assert read_ts(tmp_path, {**BASE, "src/a.ts": text}, "a.ts").unions == unions


def test_the_top_level_binds_constants_and_functions(tmp_path):
    text = ("export const A = 1, B = 2;\nlet c = x;\nexport enum E { X }\nexport default 3;\nconst { d, e } = o;\n"
            "const fn = () => 1;\nexport function f(x: string): void;\nexport function f(x: any): void {}\nfunction g() {}\n"
            "export { g };\n")
    read = read_ts(tmp_path, {"src/a.ts": text}, "a.ts")
    assert [(k.name, k.public) for k in read.constants] == [("A", True), ("B", True), ("c", False), ("E", True),
                                                            ("default", True), ("d", False), ("e", False)]
    assert read.module_functions == ("fn", "f", "g")
    assert [(f.name, f.public) for f in read.functions] == [("fn", False), ("f", True), ("g", True)]


def test_a_member_is_public_unless_private_protected_or_hash_named(tmp_path):
    text = "export class A {\n  private a() {}\n  protected b() {}\n  #c() {}\n  public d() {}\n  e() {}\n}\n"
    functions = read_ts(tmp_path, {"src/a.ts": text}, "a.ts").functions
    assert [(f.name, f.owner, f.public) for f in functions] == [
        ("a", "A", False), ("b", "A", False), ("#c", "A", False), ("d", "A", True), ("e", "A", True)]


def test_pieces_are_the_top_level_declarations_and_the_methods_of_classes(tmp_path):
    text = "export function f() {\n}\nclass A {\n  m() {\n  }\n}\ninterface P { a: number }\n"
    assert read_ts(tmp_path, {"src/a.ts": text}, "a.ts").pieces == (
        Piece(FUNCTION, "f", 1, 2), Piece(CLASS, "A", 3, 6), Piece(METHOD, "m", 4, 5, "A"), Piece(CLASS, "P", 7, 7))


def test_a_piece_starts_at_its_decorator(tmp_path):
    text = "@d\nexport class A {\n  @m\n  x() {}\n}\n"
    assert read_ts(tmp_path, {"src/a.ts": text}, "a.ts").pieces == (Piece(CLASS, "A", 1, 5), Piece(METHOD, "x", 3, 4, "A"))
