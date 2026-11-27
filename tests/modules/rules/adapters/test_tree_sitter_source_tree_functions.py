"""TreeSitterSourceTree's functions: their signature, parameters and return annotation, the statements of their body,
its blocks and choices, its shape, its sole call and what a method forwards to, its asserts, and the names it uses."""
import pytest

from tests.modules.rules.adapters.ts_files import read_ts
from xarch.modules.rules.domain.parsed import Parameter, Signature, SoleCall


def test_a_function_s_signature_parameters_and_return(tmp_path):
    text = "export function f(a: number, b = 2, c?: string, ...rest: T[]): Promise<void> {\n  if (a) {\n    return;\n  }\n}\n"
    (f,) = read_ts(tmp_path, {"src/a.ts": text}, "a.ts").functions
    assert (f.signature, f.parameters, f.returns, f.returns_named, f.blocks, f.statements, f.public, f.owner) == (
        Signature(("a", "b", "c"), star="rest"),
        (Parameter("a", "number"), Parameter("b", "", True), Parameter("c", "string", True), Parameter("rest", "T[]")),
        "Promise<void>", frozenset({"Promise"}), ((2, "if"),), 2, True, "")


def test_a_method_has_this_first_and_forwards_to_a_chain_of_this(tmp_path):
    text = "class A {\n  m(x: number, ...args: T[]): void { this.repo.get(x, ...args); }\n  static s(y) { return y; }\n}\n"
    m, s = read_ts(tmp_path, {"src/a.ts": text}, "a.ts").functions
    assert (m.owner, m.signature.positional, m.parameters[0], m.forwards, s.signature.positional) == (
        "A", ("this", "x"), Parameter("this"), "this.repo.get", ("y",))
    assert m.sole_call == SoleCall(("this", "repo", "get"), ("x", "...args"))


@pytest.mark.parametrize("text", [
    pytest.param("class A {\n  m(x) { this.repo.get(); }\n}\n", id="a parameter not passed on"),
    pytest.param("class A {\n  m(x) { this.get(x); }\n}\n", id="a call on this itself"),
    pytest.param("class A {\n  @log\n  m(x) { this.repo.get(x); }\n}\n", id="a decorated method"),
    pytest.param("class A {\n  m(x) { this.repo.get(x.y); }\n}\n", id="an argument that is no bare name"),
    pytest.param("class A {\n  static m(x) { this.repo.get(x); }\n}\n", id="a static method has no this"),
])
def test_a_method_that_does_more_than_pass_its_parameters_on_forwards_nothing(tmp_path, text):
    (m,) = read_ts(tmp_path, {"src/a.ts": text}, "a.ts").functions
    assert m.forwards == ""


def test_a_getter_with_no_parameters_forwards(tmp_path):
    (v,) = read_ts(tmp_path, {"src/a.ts": "class A {\n  get v() { return this.a.b(); }\n}\n"}, "a.ts").functions
    assert v.forwards == "this.a.b"


@pytest.mark.parametrize("text, returns_named", [
    pytest.param("function f(x): x is B { return true; }", frozenset({"B"}), id="a type predicate"),
    pytest.param("function f(x): asserts x is B {}", frozenset({"B"}), id="an asserts predicate"),
    pytest.param("function f(x): asserts x {}", frozenset(), id="asserts alone"),
])
def test_the_names_a_return_annotation_mentions_leave_out_the_parameter_a_predicate_names(tmp_path, text, returns_named):
    (f,) = read_ts(tmp_path, {"src/a.ts": text}, "a.ts").functions
    assert f.returns_named == returns_named


def test_a_this_pseudo_parameter_is_dropped(tmp_path):
    (f,) = read_ts(tmp_path, {"src/a.ts": "function f(this: Window, a: number) {}"}, "a.ts").functions
    assert (f.signature.positional, f.parameters) == (("a",), (Parameter("a", "number"),))


def test_a_destructuring_parameter_is_named_by_its_text(tmp_path):
    (f,) = read_ts(tmp_path, {"src/a.ts": "const f = ({ a, b }: P, [c] = [], d) => a;"}, "a.ts").functions
    assert f.parameters == (Parameter("{ a, b }", "P"), Parameter("[c]", "", True), Parameter("d"))


def test_bodies_that_differ_only_in_local_names_comments_and_types_share_a_shape(tmp_path):
    text = ("function a(x) { return x + 1; }\nfunction b(y) { return y + 1; }\n"
            "function c(y) { return y + 2; }\nfunction d(z: number): number { /* c */ return z + 1; }\n")
    a, b, c, d = read_ts(tmp_path, {"src/a.ts": text}, "a.ts").functions
    assert a.shape and a.shape == b.shape == d.shape != c.shape


def test_formatting_does_not_show_in_a_shape_but_what_a_body_calls_does(tmp_path):
    text = ("function a(x) {\n  const v = g(x, 'k');\n  return v\n}\n"
            "function b(y) { const w = g(y, \"k\",); return w; }\n"
            "function c(y) { const w = h(y, 'k'); return w; }\n"
            "async function d(y) { const w = g(y, 'k'); return w; }\n"
            "function e(y, z) { const w = g(y, 'k'); return w; }\n"
            "function f(y) { const w = g.x(y, 'k'); return w; }\n")
    a, b, c, d, e, f = read_ts(tmp_path, {"src/a.ts": text}, "a.ts").functions
    assert a.shape == b.shape
    assert len({a.shape, c.shape, d.shape, e.shape, f.shape}) == 5


@pytest.mark.parametrize("first, second, same", [
    pytest.param("function a({ name }) { return g(name); }", "function b({ email }) { return g(email); }", False,
                 id="the keys a destructured parameter takes show"),
    pytest.param("function a({ name: n }) { return g(n); }", "function b({ name: m }) { return g(m); }", True,
                 id="the name a key is bound to does not"),
    pytest.param("function a({ name = 1 }: P) { return g(name); }", "function b({ name = 2 }: Q) { return g(name); }",
                 True, id="a parameter's defaults and annotation do not"),
    pytest.param("function a({ x = g() }) { return x; }", "function b({ x = h() }) { return x; }", True,
                 id="a call in a parameter's default does not"),
    pytest.param("function a(o) { const { x = g() } = o; return x; }", "function b(o) { const { x = h() } = o; return x; }",
                 False, id="a default of a destructuring in the body does"),
    pytest.param("function a(o) { const [x = g()] = o; return x; }", "function b(o) { const [x = h()] = o; return x; }",
                 False, id="a default of an array destructuring in the body does"),
    pytest.param("function a(x) { return x as number; }", "function b(y) { return y as string; }", True,
                 id="the type an as casts to does not"),
    pytest.param("function a(x) { return x satisfies A; }", "function b(y) { return y satisfies B; }", True,
                 id="the type satisfies checks against does not"),
    pytest.param("function a(x) { return g<A>(x); }", "function b(y) { return g<B>(y); }", True,
                 id="type arguments do not"),
    pytest.param("function a(x) { type T = A; return g(x); }", "function b(y) { interface I {} return g(y); }", True,
                 id="a declaration of a type alone does not"),
])
def test_what_a_shape_reads_of_parameters_and_types(tmp_path, first, second, same):
    a, b = read_ts(tmp_path, {"src/a.ts": f"{first}\n{second}\n"}, "a.ts").functions
    assert (a.shape == b.shape) is same


def test_a_shape_is_the_reader_s_own_and_a_body_of_inert_statements_has_none(tmp_path):
    text = 'function f(x) { return x; }\nfunction g() { "use strict"; ; }\n'
    f, g = read_ts(tmp_path, {"src/a.ts": text}, "a.ts").functions
    assert f.shape.startswith("typescript:") and g.shape == ""


def test_a_deep_expression_has_a_shape_without_recursion(tmp_path):
    text = "function f(x) { return " + "(" * 3000 + "x" + ")" * 3000 + "; }\n"
    (f,) = read_ts(tmp_path, {"src/a.ts": text}, "a.ts").functions
    assert f.shape


@pytest.mark.parametrize("text, statements, inert, sole_call", [
    pytest.param('function f() { "use strict"; ; return 1; }', 3, 2, None, id="directives and empty statements are inert"),
    pytest.param("const f = () => 1;", 1, 0, None, id="an expression body is one statement"),
    pytest.param('import { g } from "m";\nconst f = async (x) => await g(x);', 1, 0, SoleCall(("g",), ("x",)),
                 id="a sole awaited call"),
    pytest.param("function f(a) { return g(a, 1).b.c; }", 1, 0, SoleCall(("g",), ("a", ""), then=("b", "c")),
                 id="a chain read on the call's result"),
    pytest.param("function f() { g(); h(); }", 2, 0, None, id="two calls"),
    pytest.param("function f(x) { return (((g(x)))); }", 1, 0, SoleCall(("g",), ("x",)), id="a call in parentheses"),
    pytest.param("async function f(x) { return (await (g(x))); }", 1, 0, SoleCall(("g",), ("x",)),
                 id="an awaited call in parentheses"),
    pytest.param("function f() { for (let i = 0; ; i++) {} }", 1, 0, None, id="a for head holds no statement"),
])
def test_statements_and_a_sole_call(tmp_path, text, statements, inert, sole_call):
    (f,) = read_ts(tmp_path, {"src/a.ts": text}, "a.ts").functions
    assert (f.statements, f.inert, f.sole_call) == (statements, inert, sole_call)


def test_blocks_by_keyword_and_choices(tmp_path):
    text = ("function f(xs, o, a, b, c, d, e) {\n  for (const x of xs) {}\n  for (const k in o) {}\n  for (;;) {}\n  while (a) {}\n"
            "  do {} while (b);\n  switch (c) {}\n  try {} catch {}\n  if (d) {} else if (e) {}\n  const v = a ? b : c && d;\n}\n")
    (f,) = read_ts(tmp_path, {"src/a.ts": text}, "a.ts").functions
    assert (f.blocks, f.expressions) == (((2, "for"), (3, "for"), (4, "for"), (5, "while"), (6, "do"), (7, "switch"),
                                          (8, "try"), (9, "if"), (9, "if")), ((10, "?"),))


@pytest.mark.parametrize("text, asserts", [
    pytest.param('import assert from "node:assert/strict";\nfunction t() { assert.equal(1, 1); }', True, id="node:assert/strict"),
    pytest.param('import { strictEqual } from "node:assert";\nfunction t() { strictEqual(1, 1); }', True, id="node:assert by name"),
    pytest.param('import * as assert from "assert";\nfunction t() { [1].forEach(() => assert.ok(1)); }', True,
                 id="written without node:, in a nested arrow"),
    pytest.param('import { expect } from "chai";\nfunction t() { expect(1); }', False,
                 id="an assertion library is not: the partial grade's miss"),
    pytest.param('function t(assert) { assert(1); }', False, id="a name no import binds"),
])
def test_a_call_of_node_assert_is_an_assert(tmp_path, text, asserts):
    (t,) = read_ts(tmp_path, {"src/a.ts": text}, "a.ts").functions
    assert t.asserts is asserts


def test_overloads_are_one_function_and_interface_methods_have_empty_bodies(tmp_path):
    text = "export function f(x: string): void;\nexport function f(x: any): number { g(); }\ninterface P { read(): string; }\n"
    f, read = read_ts(tmp_path, {"src/a.ts": text}, "a.ts").functions
    assert ((f.name, f.line, f.statements, f.returns), (read.name, read.owner, read.statements, read.shape)) == (
        ("f", 1, 1, "number"), ("read", "P", 0, ""))
    assert read.signature.positional == ("this",)


def test_mentions_named_and_decorated(tmp_path):
    text = "class K {\n  @log\n  m(a: A): B { return c(d); }\n}\n"
    (m,) = read_ts(tmp_path, {"src/a.ts": text}, "a.ts").functions
    assert m.decorated and m.mentions == frozenset({"c", "d"}) and {"A", "B", "c", "d", "log"} <= m.named
    assert "m" not in m.named and "a" not in m.named


def test_a_body_mentions_the_members_it_reads_but_not_an_object_s_keys(tmp_path):
    (f,) = read_ts(tmp_path, {"src/a.ts": "function f(o) { return { k: o.v, s }; }"}, "a.ts").functions
    assert f.mentions == frozenset({"o", "v", "s"})


def test_a_const_s_annotation_is_named_by_the_function(tmp_path):
    (f,) = read_ts(tmp_path, {"src/a.ts": "const f: FC<Props> = (p) => g(p);"}, "a.ts").functions
    assert {"FC", "Props", "g", "p"} <= f.named and "f" not in f.named
