"""TreeSitterSourceTree's tests: those a call of the framework declares, at any depth, with their title and the
function that is their body, those a function form declares, and the tables a loop of a function's body runs."""
import pytest

from tests.modules.rules.adapters.ts_files import NODE_TEST, read_ts
from xarch.modules.rules.domain.parsed import Row, Table
from xarch.profile_values.testing import Place, RowId, TableForm
from xarch.profile_values.testing import TestForm as DeclaredForm

LOOP = TableForm("bound", None, (), RowId(position=0), loop=True)


@pytest.mark.parametrize("text, tests", [
    pytest.param('import { test } from "node:test";\ntest("adds", () => {});', [(2, "adds", 0, True)], id="a test"),
    pytest.param('import { test } from "node:test";\ntest("x", { skip: true }, async () => {});', [(2, "x", 0, True)],
                 id="options before the body"),
    pytest.param('import { it } from "node:test";\nfor (const c of cases) { it(`golden: ${c}`, () => {}); }',
                 [(2, "", 0, False)], id="a title with a substitution"),
    pytest.param('import { it } from "node:test";\nit(`plain`, () => {});', [(2, "plain", 0, True)],
                 id="a template with no substitution"),
    pytest.param('import { it } from "node:test";\nit(title, () => {});', [(2, "", 0, False)], id="a title by a name"),
    pytest.param('import { describe, test } from "node:test";\ndescribe("g", () => { test("inner", () => {}); });',
                 [(2, "inner", 0, True)], id="describe declares none"),
    pytest.param('import { test } from "node:test";\ntest("o", (t) => { t.test("sub", () => {}); });',
                 [(2, "o", 0, True)], id="a context's test is none"),
    pytest.param('import test from "node:test";\ntest("d", () => {});', [(2, "d", 0, True)], id="the default export"),
    pytest.param('import { test } from "node:test";\ntest.skip("s", () => {});', [(2, "s", 0, True)], id="test.skip"),
    pytest.param('import test from "node:test";\ntest.skip("s", () => {});\ntest.only("o", () => {});\ntest.todo("t");',
                 [(2, "s", 0, True), (3, "o", 0, True), (4, "t", 0, True)], id="the default export's skip, only and todo"),
    pytest.param('import { test } from "node:test";\ntest(\'it\\\'s\', () => {});\ntest("tab\\there \\\\ \\u{1F600}", () => {});',
                 [(2, "it's", 0, True), (3, "tab\there \\ \U0001F600", 0, True)], id="a title's escapes are decoded"),
    pytest.param('import { test } from "node:test";\ntest.todo("later");', [(2, "later", 0, True)],
                 id="a todo with no body"),
    pytest.param('import { test as check } from "node:test";\ncheck("a", () => {});', [(2, "a", 0, True)],
                 id="an alias"),
    pytest.param('function test(n, f) {}\ntest("mine", () => {});', [], id="a test of the file's own"),
])
def test_a_test_is_declared_by_a_call_of_the_framework(tmp_path, text, tests):
    found = read_ts(tmp_path, {"test/a.test.ts": text}, "a.test.ts", root="test", declared=(NODE_TEST,)).tests
    assert [(t.line, t.name, t.form, t.titled) for t in found] == tests


def test_the_body_is_the_last_argument_read_as_a_function(tmp_path):
    text = ('import { test } from "node:test";\nimport assert from "node:assert/strict";\n'
            'test("x", {}, () => { assert.equal(1, 1); });\n')
    (found,) = read_ts(tmp_path, {"test/a.test.ts": text}, "a.test.ts", root="test", declared=(NODE_TEST,)).tests
    assert found.body.asserts and found.body.statements == 1


def test_a_test_with_no_function_at_its_body_has_an_empty_body(tmp_path):
    text = 'import { test } from "node:test";\ntest.todo("later");\n'
    (found,) = read_ts(tmp_path, {"test/a.test.ts": text}, "a.test.ts", root="test", declared=(NODE_TEST,)).tests
    assert (found.body.line, found.body.statements, found.body.asserts) == (2, 0, False)


def test_a_test_is_of_the_first_form_whose_call_it_is(tmp_path):
    forms = (DeclaredForm(function="check*"), DeclaredForm(call=(("node:test", "it"),), title=Place(0), body=Place(1)), NODE_TEST)
    text = 'import { it, test } from "node:test";\nfunction checkA() {}\nit("i", () => {});\ntest("t", () => {});\n'
    found = read_ts(tmp_path, {"test/a.test.ts": text}, "a.test.ts", root="test", declared=forms).tests
    assert [(t.line, t.name, t.form, t.titled) for t in found] == [(2, "checkA", 0, False), (3, "i", 1, True),
                                                                   (4, "t", 2, True)]


def test_a_function_form_declares_the_functions_its_name_matches(tmp_path):
    text = "export function testAdds() {}\nfunction helper() {}\nclass A {\n  testM() {}\n}\n"
    found = read_ts(tmp_path, {"test/a.test.ts": text}, "a.test.ts", root="test",
                    declared=(DeclaredForm(function="test*"),)).tests
    assert [(t.line, t.name, t.form, t.titled, t.body.name) for t in found] == [
        (1, "testAdds", 0, False, "testAdds"), (4, "testM", 0, False, "testM")]


def test_a_file_read_with_no_form_holds_no_test(tmp_path):
    text = 'import { test } from "node:test";\ntest("adds", () => {});'
    assert read_ts(tmp_path, {"test/a.test.ts": text}, "a.test.ts", root="test").tests == ()


@pytest.mark.parametrize("text, tables", [
    pytest.param('import { test } from "node:test";\nconst CASES = [["a", go(1)], ["b", go(2)]];\n'
                 'test("t", () => {\n  for (const [name, when] of CASES) {}\n});',
                 (Table(4, ("name", "when"), (Row(2, True, "a", (None, "go")), Row(2, True, "b", (None, "go"))),
                        form=0, runs=4),),
                 id="a loop over a top-level const of rows"),
    pytest.param('import { test } from "node:test";\ntest("t", () => {\n  for (const [a, b] of [[1, 2]]) {}\n});',
                 (Table(3, ("a", "b"), (Row(3, True, None, (None, None)),), form=0, runs=3),),
                 id="a loop over an array written in it"),
    pytest.param('import { test } from "node:test";\ntest("t", () => {\n  for (const c of ["x", y.z, 3]) {}\n});',
                 (Table(3, ("c",), (Row(3, False, None, ()), Row(3, False, None, ()), Row(3, False, None, ())),
                        form=0, runs=3),),
                 id="one name over values that are no rows"),
    pytest.param('import { test } from "node:test";\ntest("t", () => {\n  for (const [n] of [[1], [-2]]) {}\n});',
                 (Table(3, ("n",), (Row(3, True, None, (None,)), Row(3, True, None, (None,))), form=0, runs=3),),
                 id="a number is no id"),
    pytest.param('import { test } from "node:test";\ntest("t", () => {\n  for (const [n] of [["it\\x27s \\"a\\"\\n\\u00e9"]]) {}\n});',
                 (Table(3, ("n",), (Row(3, True, "it's \"a\"\n\u00e9", (None,)),), form=0, runs=3),),
                 id="an id's escapes are decoded"),
    pytest.param('import { test } from "node:test";\nconst CASES = [["a"], ...more];\n'
                 'test("t", () => {\n  for (const [n] of CASES) {}\n});',
                 (Table(4, ("n",), None, form=0, runs=4),), id="a spread leaves the rows unread"),
    pytest.param('import { test } from "node:test";\nlet CASES = [["a"]];\nCASES = [];\n'
                 'test("t", () => {\n  for (const [n] of CASES) {}\n});',
                 (Table(5, ("n",), None, form=0, runs=5),), id="a top-level name bound twice leaves the rows unread"),
    pytest.param('import { test } from "node:test";\nconst CASES = [["a"]] as const;\n'
                 'test("t", () => {\n  for (const [n] of CASES) {}\n});',
                 (Table(4, ("n",), (Row(2, True, "a", (None,)),), form=0, runs=4),), id="an array cast as const"),
    pytest.param('import { test } from "node:test";\ntest("t", () => {\n  const cases = [["a", 1]];\n'
                 '  for (const [n, v] of cases) {}\n});',
                 (), id="a local const is no table"),
    pytest.param('import { test } from "node:test";\nconst CASES = [["a"]];\n'
                 'test("t", (CASES) => {\n  for (const [n] of CASES) {}\n});',
                 (), id="a name the function binds is no table"),
    pytest.param('import { test } from "node:test";\ntest("t", () => {\n  for (const [a, [b]] of [[1, [2]]]) {}\n});',
                 (), id="a nested pattern is no table"),
    pytest.param('import { test } from "node:test";\ntest("t", () => {\n  for (const [a, ...b] of [[1, 2]]) {}\n});',
                 (), id="a rest is no table"),
    pytest.param('import { test } from "node:test";\ntest("t", () => {\n  if (x) {\n    for (const a of [1]) {}\n  }\n});',
                 (), id="a loop in a block is not the body's own"),
    pytest.param('import { test } from "node:test";\ntest("t", () => {\n  for (const a of f()) {}\n'
                 '  for (const b of [1]) {}\n});',
                 (), id="no later loop is tried"),
    pytest.param('import { test } from "node:test";\ntest("t", () => {\n  for (let i = 0; i < 1; i++) {}\n'
                 '  for (const b of ["x"]) {}\n});',
                 (Table(4, ("b",), (Row(4, False, None, ()),), form=0, runs=4),), id="the first for-of"),
])
def test_a_loop_of_the_test_s_body_is_a_table(tmp_path, text, tables):
    (found,) = read_ts(tmp_path, {"test/a.test.ts": text}, "a.test.ts", root="test", declared=(NODE_TEST,),
                       tables=(LOOP,)).tests
    assert found.body.tables == tables


def test_a_function_of_the_file_holds_the_table_its_loop_runs(tmp_path):
    text = "export function check() {\n  for (const [a] of [[f(1)]]) {}\n}\n"
    (f,) = read_ts(tmp_path, {"test/a.test.ts": text}, "a.test.ts", root="test", tables=(LOOP,)).functions
    assert f.tables == (Table(2, ("a",), (Row(2, True, None, ("f",)),), form=0, runs=2),)


@pytest.mark.parametrize("form", [
    pytest.param(TableForm("bound", None, ("cases", "row"), RowId(keyword="id"), loop=True), id="a row by a call"),
    pytest.param(TableForm(Place(0), Place(1), (), RowId(position=0), decorator=("x",)), id="a decorator"),
    pytest.param(TableForm(Place(0), Place(1), (), RowId(position=0), call=(("node:test", "test"),)), id="a call"),
])
def test_a_form_the_reader_does_not_read_holds_no_table(tmp_path, form):
    text = 'import { test } from "node:test";\ntest("t", () => {\n  for (const [a] of [["x"]]) {}\n});'
    (found,) = read_ts(tmp_path, {"test/a.test.ts": text}, "a.test.ts", root="test", declared=(NODE_TEST,),
                       tables=(form, LOOP)).tests
    assert found.body.tables == (Table(3, ("a",), (Row(3, True, "x", (None,)),), form=1, runs=3),)
