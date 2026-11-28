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


P = "export interface P { a: number }\n"
"""An exported interface the rows of surfaced refer to."""


@pytest.mark.parametrize("text, surfaced", [
    pytest.param(P, {"P": False}, id="nothing refers to it"),
    pytest.param(P + "export function f(p: P): void {}", {"P": True}, id="a parameter of an exported function"),
    pytest.param(P + "export function f(): Promise<Map<string, P[]>> {}", {"P": True}, id="a return type, nested"),
    pytest.param(P + "export function f(a: P): void;\nexport function f(a: P | 1): void {}", {"P": True},
                 id="overloads"),
    pytest.param(P + "export interface T { x: 1 }\nexport function f(t: T & { p: P }) {}", {"P": True, "T": True},
                 id="an intersection and an object type written in place"),
    pytest.param(P + "export const f = (p: P): void => {};", {"P": True}, id="an exported const arrow"),
    pytest.param(P + "type Spawn = () => P;\nexport const spawn: Spawn = make;", {"P": True},
                 id="through the annotation of an exported const and a type alias that is not exported"),
    pytest.param(P + "export const s = {} satisfies P;", {"P": True}, id="what an exported const satisfies"),
    pytest.param(P + "export class C { constructor(o: P) {} }", {"P": True}, id="a constructor parameter"),
    pytest.param(P + "export class C { constructor(private o: P) {} }", {"P": True},
                 id="a constructor parameter that is a private property"),
    pytest.param(P + "export class C { on(p: P): void {} }", {"P": True}, id="a public method's parameter"),
    pytest.param(P + "export class C { get g(): P { return x; } }", {"P": True}, id="a getter's type"),
    pytest.param(P + "export class C { field: P | null = null; }", {"P": True}, id="a public field"),
    pytest.param(P + "export class C implements P { a = 1; }", {"P": True}, id="what an exported class implements"),
    pytest.param(P + "export class C { private last: P | null = null; }", {"P": False}, id="a private field"),
    pytest.param(P + "export class C { protected m(p: P) {} #n(p: P) {} private o(p: P) {} }", {"P": False},
                 id="methods that are not public"),
    pytest.param(P + "export class C { private constructor(p: P) {} }", {"P": False}, id="a private constructor"),
    pytest.param(P + "export function f() { const p: P = { a: 1 }; return p; }", {"P": False},
                 id="a body is no signature"),
    pytest.param(P + "function f(p: P) {}\nclass H { m(p: P) {} }", {"P": False},
                 id="declarations that are not exported, and that nothing exported reaches"),
    pytest.param(P + "type Outcome = { failure: P } | { ok: true };\nexport function run(): Outcome {}",
                 {"P": True}, id="a type alias not exported that an exported signature reaches"),
    pytest.param(P + "export type Outcome = { failure: P } | { ok: true };", {"P": True},
                 id="an exported type alias that is no object type"),
    pytest.param(P + "export interface Q { p: P }", {"P": True, "Q": False}, id="an exported interface's property"),
    pytest.param("export interface Q { m(p: P): R; (x: S): void; new (y: U): V; [k: string]: W }\n"
                 "export interface P { a: 1 }\nexport interface R { a: 1 }\nexport interface S { a: 1 }\n"
                 "export interface U { a: 1 }\nexport interface V { a: 1 }\nexport interface W { a: 1 }",
                 dict.fromkeys("PRSUVW", True) | {"Q": False}, id="every member of an interface"),
    pytest.param(P + "export interface Q extends P { m(): void }", {"P": True, "Q": False},
                 id="what an exported interface extends"),
    pytest.param(P + "export type O = { p: P };", {"P": True, "O": False}, id="an exported object type"),
    pytest.param("export interface N { next: N | null; m(): void }", {"N": False},
                 id="a reference from itself does not count"),
    pytest.param("export interface A { b: B }\nexport interface B { a: A }", {"A": False, "B": False},
                 id="two that refer only to each other do not count"),
    pytest.param("export interface A { b: B }\nexport interface B { a: A }\nexport function f(a: A) {}",
                 {"A": True, "B": True}, id="two that refer to each other, reached from outside their ring"),
    pytest.param("export class T { on(k: K): void {} }\nexport interface K { t: T }", {"K": True},
                 id="a class in a ring counts, being a declaration the checks hold to account itself"),
    pytest.param(P + "function f(p: P) {}\nexport { f };", {"P": True}, id="exported by an export list"),
    pytest.param(P + "function f(p: P) {}\nexport { f as g };", {"P": True}, id="exported under another name"),
    pytest.param(P + "function f(p: P) {}\nexport default f;", {"P": True}, id="exported as the default"),
    pytest.param(P + "export default function (p: P) {}", {"P": True}, id="an anonymous default function"),
    pytest.param(P + "export function f<P>(p: P): P {}", {"P": False}, id="a type parameter of the same name"),
    pytest.param(P + "export function f(p: ns.P): void {}", {"P": False}, id="a member of a namespace is another name"),
    pytest.param(P + "export class C {}\nexport function f(c: C, p: P) {}", {"P": True, "C": False},
                 id="a class is never surfaced: only an interface or an object type is"),
    pytest.param("interface P { m(): void }\nexport function f(p: P) {}", {"P": True},
                 id="an interface not exported is surfaced too"),
])
def test_an_interface_or_object_type_is_surfaced_when_the_exported_surface_of_its_file_refers_to_it(
        tmp_path, text, surfaced):
    read = read_ts(tmp_path, {"src/a.ts": text}, "a.ts")
    assert {c.name: c.surfaced for c in read.classes if c.name in surfaced} == surfaced
