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
"""An exported interface the rows of the surface refer to."""


@pytest.mark.parametrize("text, refers", [
    pytest.param(P, {"P": set()}, id="nothing refers to it"),
    pytest.param(P + "export function f(p: P): void {}", {"f": {"P"}}, id="a parameter of an exported function"),
    pytest.param(P + "export function f(): Promise<Map<string, P[]>> {}", {"f": {"P"}}, id="a return type, nested"),
    pytest.param(P + "export function f(a: P): void;\nexport function f(a: P | 1): void {}", {"f": {"P"}},
                 id="overloads"),
    pytest.param(P + "export interface T { x: 1 }\nexport function f(t: T & { p: P }) {}", {"f": {"P", "T"}},
                 id="an intersection and an object type written in place"),
    pytest.param(P + "export const f = (p: P): void => {};", {"f": {"P"}}, id="an exported const arrow"),
    pytest.param(P + "type Spawn = () => P;\nexport const spawn: Spawn = make;", {"Spawn": {"P"}, "spawn": {"Spawn"}},
                 id="the annotation of a const and a type alias"),
    pytest.param(P + "export const s = {} satisfies P;", {"s": {"P"}}, id="what a const satisfies"),
    pytest.param(P + "export class C { constructor(o: P) {} }", {"C": {"P"}}, id="a constructor parameter"),
    pytest.param(P + "export class C { constructor(private o: P) {} }", {"C": {"P"}},
                 id="a constructor parameter that is a private property"),
    pytest.param(P + "export class C { on(p: P): void {} }", {"C": {"P"}}, id="a public method's parameter"),
    pytest.param(P + "export class C { get g(): P { return x; } }", {"C": {"P"}}, id="a getter's type"),
    pytest.param(P + "export class C { field: P | null = null; }", {"C": {"P"}}, id="a public field"),
    pytest.param(P + "export class C implements P { a = 1; }", {"C": {"P"}}, id="what a class implements"),
    pytest.param(P + "export class C { private last: P | null = null; }", {"C": set()}, id="a private field"),
    pytest.param(P + "export class C { #n(p: P) {} private o(p: P) {} }", {"C": set()},
                 id="methods that are private"),
    pytest.param(P + "export class C { private constructor(p: P) {} }", {"C": set()}, id="a private constructor"),
    pytest.param(P + "export function f() { const p: P = { a: 1 }; return p; }", {"f": set()},
                 id="a body is no signature"),
    pytest.param(P + "function f(p: P) {}\nclass H { m(p: P) {} }", {"f": {"P"}, "H": {"P"}},
                 id="declarations that are not exported"),
    pytest.param(P + "type Outcome = { failure: P } | { ok: true };\nexport function run(): Outcome {}",
                 {"Outcome": {"P"}, "run": {"Outcome"}}, id="a type alias that is no object type"),
    pytest.param(P + "export interface Q { p: P }", {"Q": {"P"}}, id="an interface's property"),
    pytest.param("export interface Q { m(p: P): R; (x: S): void; new (y: U): V; [k: string]: W }\n"
                 + "".join(f"export interface {name} {{ a: 1 }}\n" for name in "PRSUVW"),
                 {"Q": set("PRSUVW")}, id="every member of an interface"),
    pytest.param(P + "export interface Q extends P { m(): void }", {"Q": {"P"}}, id="what an interface extends"),
    pytest.param(P + "export type O = { p: P };", {"O": {"P"}}, id="an object type"),
    pytest.param("export interface N { next: N | null; m(): void }", {"N": {"N"}}, id="a reference to itself"),
    pytest.param("export interface A { b: B }\nexport interface B { a: A }", {"A": {"B"}, "B": {"A"}},
                 id="two that refer to each other"),
    pytest.param("export class T { on(k: K): void {} }\nexport interface K { t: T }", {"T": {"K"}, "K": {"T"}},
                 id="a class and an interface that refer to each other"),
    pytest.param(P + "export function f<P>(p: P): P {}", {"f": set()}, id="a type parameter of the same name"),
    pytest.param(P + "export function f(p: ns.P): void {}", {"f": set()}, id="a member of a namespace is another name"),
    pytest.param(P + "export class C {}\nexport function f(c: C, p: P) {}", {"f": {"C", "P"}}, id="a class"),
])
def test_the_surface_of_a_declaration_refers_to_the_declarations_of_its_file_its_signature_and_its_types_name(
        tmp_path, text, refers):
    surface = read_ts(tmp_path, {"src/a.ts": text}, "a.ts").surface
    declared = {declaration.name for declaration in surface}
    assert {s.name: s.refers & declared for s in surface if s.name in refers} == refers


@pytest.mark.parametrize("text, flags", [
    pytest.param(P, {"P": (True, True)}, id="an exported interface"),
    pytest.param("interface P { m(): void }", {"P": (False, True)}, id="an interface not exported"),
    pytest.param("export type O = { a: 1 };\nexport type U = A | B;", {"O": (True, True), "U": (True, False)},
                 id="a type alias of an object type is a shape, one of a union is not"),
    pytest.param("export class C {}", {"C": (True, False)}, id="a class is no shape"),
    pytest.param("function f() {}\nexport { f };", {"f": (True, False)}, id="exported by an export list"),
    pytest.param("function f() {}\nexport { f as g };", {"f": (True, False)}, id="exported under another name"),
    pytest.param("function f() {}\nexport default f;", {"f": (True, False)}, id="exported as the default"),
    pytest.param("export default function (p: P) {}", {"default": (True, False)}, id="an anonymous default function"),
    pytest.param("export const a = 1, b = 2;\nconst { c, d } = o;\nexport { d };",
                 {"a": (True, False), "b": (True, False), "c": (False, False), "d": (True, False)},
                 id="each name a variable statement binds"),
])
def test_each_declaration_of_the_surface_says_whether_its_file_exports_it_and_whether_it_is_a_shape(
        tmp_path, text, flags):
    surface = read_ts(tmp_path, {"src/a.ts": text}, "a.ts").surface
    assert {s.name: (s.public, s.shape) for s in surface if s.name in flags} == flags


Q = "export interface Q { b: number }\nexport interface R { c: number }\n"
"""Two exported interfaces more, for the rows that refer to several."""


@pytest.mark.parametrize("text, refers", [
    pytest.param(P + "export function f<T extends P>(x: T): T {}", {"f": {"P"}}, id="a type parameter's constraint"),
    pytest.param(P + "export function f<T = P>(): T {}", {"f": {"P"}}, id="a type parameter's default"),
    pytest.param(P + "export interface I<T extends P> { t: T }", {"I": {"P"}}, id="an interface's type parameter"),
    pytest.param(P + "export type A<T extends P = P> = T[];", {"A": {"P"}}, id="a type alias's type parameter"),
    pytest.param(P + "export class C<T extends P> {}", {"C": {"P"}}, id="a class's type parameter"),
    pytest.param(P + "export class C { m<T extends P>(x: T): void {} }", {"C": {"P"}},
                 id="a method's type parameter"),
    pytest.param(P + "export const handlers = { run(o: P): void {} };", {"handlers": {"P"}},
                 id="a method of an exported object literal"),
    pytest.param(P + "export const h = { a: { b: (o: P) => 1 } };", {"h": {"P"}},
                 id="an arrow in an object literal nested in one"),
    pytest.param(P + "export const z = [{} as P];", {"z": {"P"}}, id="an as in an array literal"),
    pytest.param(P + "export class C { public handler = (o: P): void => {}; }", {"C": {"P"}},
                 id="an arrow a public field holds"),
    pytest.param(P + "export class C { m = new Map<string, P>(); }", {"C": {"P"}},
                 id="the type arguments of what a public field holds"),
    pytest.param(P + "export class C { static s: P; }", {"C": {"P"}}, id="a static member"),
    pytest.param(P + "export class C { protected m(p: P) {} }", {"C": {"P"}},
                 id="a protected member, which a subclass in another file uses"),
    pytest.param(P + "export abstract class C { abstract m(): P; }", {"C": {"P"}}, id="an abstract method"),
    pytest.param(P + "export class C { [k: string]: P }", {"C": {"P"}}, id="an index signature of a class"),
    pytest.param(P + "export class C { static { const p: P = x; } m() { const q: P = x; } }", {"C": set()},
                 id="a static block and a method's body are bodies"),
    pytest.param(P + "export default class { m(o: P) {} }", {"default": {"P"}}, id="an anonymous default class"),
    pytest.param(P + Q + "import { Base } from './base.ts';\nexport class C extends Base<P> implements Q, X<R> {}",
                 {"C": {"P", "Q", "R"}}, id="the type arguments of what a class extends and implements"),
    pytest.param(P + "export declare function amb(o: P): void;", {"amb": {"P"}}, id="an ambient function"),
    pytest.param(P + "export declare const c: P;", {"c": {"P"}}, id="an ambient const"),
    pytest.param(P + "export declare class D { m(o: P): void }", {"D": {"P"}}, id="an ambient class"),
    pytest.param(P + "declare function create<X>(): X;\nexport const x = create<P>(), y = new Map<string, P>();",
                 {"x": {"P", "create"}, "y": {"P"}}, id="the type arguments of a call and a new an exported const holds"),
    pytest.param(P + "export default { m: () => 1 } satisfies P;", {"default": {"P"}},
                 id="what an exported default expression satisfies"),
    pytest.param(P + "export default {} as P;", {"default": {"P"}}, id="what an exported default expression is cast to"),
    pytest.param(P + "const d: P = x;\nexport default d;", {"d": {"P"}, "default": {"d"}},
                 id="a default that names a declaration"),
    pytest.param(P + Q + "export type M<T> = T extends P ? Q : { [K in keyof T]: R };", {"M": {"P", "Q", "R"}},
                 id="a conditional type and a mapped type"),
    pytest.param(P + "export type K = keyof P | P['a'] | [P, number?] | ((p: P) => void) | (new () => P);",
                 {"K": {"P"}}, id="keyof, an indexed access, a tuple, a function type and a constructor type"),
    pytest.param(P + "export function is(x: unknown): x is P {}", {"is": {"P"}}, id="a type predicate"),
    pytest.param(P + "const sys: P = x;\nexport function f(): typeof sys {}", {"f": {"sys"}, "sys": {"P"}},
                 id="typeof names a declaration of the file"),
    pytest.param(P + "function make(): P { return x; }\nexport const m = make();", {"m": {"make"}, "make": {"P"}},
                 id="a call an exported const holds names what it calls"),
    pytest.param(P + "const a: P = x;\nexport const o = { a, ...b };", {"o": {"a"}},
                 id="a shorthand property and a spread"),
    pytest.param(P + "const D: P = x;\nexport function f(o = D) {}", {"f": {"D"}}, id="a parameter's default"),
    pytest.param(P + "export const K = class { m(o: P) {} };", {"K": {"P"}}, id="a class expression"),
    pytest.param(P + "function make(): P { return x; }\nexport const f = (o: number) => make();", {"f": set()},
                 id="an arrow's expression is its body"),
    pytest.param(P + "const o = 1;\nexport function f(o: number, { a }: { a: 1 }) {}", {"f": set()},
                 id="what a parameter binds is no reference"),
    pytest.param(P + "export namespace N { export function f(o: P): void {} }", {"N": {"P"}},
                 id="an exported member of a namespace"),
    pytest.param(P + "export namespace N { function g(o: P) {} }", {"N": set()},
                 id="a member a namespace does not export"),
    pytest.param(P + "export declare namespace N { function g(o: P): void; }", {"N": {"P"}},
                 id="every member of an ambient namespace"),
    pytest.param(P + "namespace N { export interface J { p: P } }\nexport function f(x: N.J): void {}",
                 {"f": {"N"}, "N": {"P"}}, id="a member of a namespace of the file leads to the namespace"),
    pytest.param(P + "export enum E { A = 1 }", {"E": set()}, id="an enum"),
])
def test_the_surface_reads_every_type_position_a_declaration_shows_its_files_users(tmp_path, text, refers):
    surface = read_ts(tmp_path, {"src/a.ts": text}, "a.ts").surface
    declared = {declaration.name for declaration in surface}
    assert {s.name: s.refers & declared for s in surface if s.name in refers} == refers


@pytest.mark.parametrize("text", [
    pytest.param(P + "declare global { interface Window { k: P } }", id="a global augmentation"),
    pytest.param(P + 'declare module "x" { export function g(o: P): void }', id="a module augmentation"),
])
def test_an_augmentation_is_public_surface_that_binds_no_name(tmp_path, text):
    surface = read_ts(tmp_path, {"src/a.ts": text}, "a.ts").surface
    assert [(s.name, s.public, s.shape, "P" in s.refers) for s in surface] == [("P", True, True, False),
                                                                             ("", True, False, True)]


def test_a_statement_that_declares_nothing_is_no_declaration_of_the_surface(tmp_path):
    text = 'import { a } from "./b.ts";\nexport * from "./c.ts";\nexport { a };\nf();\nif (a) {}\n' + P
    assert [s.name for s in read_ts(tmp_path, {"src/a.ts": text}, "a.ts").surface] == ["P"]
