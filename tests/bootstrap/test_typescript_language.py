"""TypeScript as a language a profile names, read through the wired app; without its extra, a check of a TypeScript
app is refused in one line that says how to install it."""
from functools import partial
from importlib import resources
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from xarch.bootstrap import wiring
from xarch.bootstrap.wiring import build_controllers
from xarch.cli.app import build
from xarch.modules.spec.contract import CheckProfile, ProfileChecked, ProfileView

PROFILE = "name: p\nlanguage: typescript\nparts:\n  core/: {role: the rules}\n"
TYPESCRIPT = resources.files("xarch").joinpath("architectures", "presets", "language", "typescript.yaml")
SPEC_SUPPLIES = {
    "file": "exact",
    "file.lines": "exact",
    "syntax": {"partial": "tree-sitter's grammar accepts some text the TypeScript compiler refuses, and its message "
                          "says where the error is, not what is wrong"},
    "import": "exact",
    "import.relative": "exact",
    "import.standard": "exact",
    "import.type_only": {"partial": "an import used only as a type but not written `import type` (or with every name "
                                    "marked `type`) is read as one made when the code runs; under verbatimModuleSyntax "
                                    "the two agree"},
    "import.aliases": "exact",
    "import.resolved": "exact",
    "import.mentioned": "exact",
    "comment": "exact",
    "comment.doc": "exact",
    "public": "exact",
    "use": "exact",
    "call": "exact",
    "call.positional": "exact",
    "call.type_arguments": "exact",
    "call.function": "exact",
    "method_call": "exact",
    "parameter_call": "exact",
    "callback": {"partial": "a parameter annotated by a type alias or an interface that is callable is not marked "
                            "annotated as a callable"},
    "class": "exact",
    "class.methods": "exact",
    "class.attributes": "exact",
    "class.fields": "exact",
    "class.types": "exact",
    "class.exception": "exact",
    "class.named": "exact",
    "class.bases": "exact",
    "class.immutable": "exact",
    "class.interface": "exact",
    "class.record": "exact",
    "function": "exact",
    "function.top_level": "exact",
    "function.statements": "exact",
    "function.shape": "exact",
    "function.signature": "exact",
    "function.parameters": "exact",
    "function.return_annotation": "exact",
    "function.sole_call": "exact",
    "function.decorated": "exact",
    "function.forwards": "exact",
    "function.returns": "exact",
    "function.blocks": "exact",
    "function.expressions": "exact",
    "function.asserts": {"partial": "TypeScript has no assert statement: a call of what node:assert or "
                                    "node:assert/strict exports is read as one, an assertion library's call is not"},
    "function.mentions": "exact",
    "function.named": "exact",
    "function.tables.loop": "exact",
    "test.function": "exact",
    "test.call": "exact",
    "union": "exact",
    "module_functions": "exact",
    "constant": "exact",
    "named": "exact",
    "piece": "exact",
}
"""The grades of the TypeScript reader as its design gives them (spec 5.1), the loader adding file.package itself."""


def missing():
    raise ImportError("No module named 'tree_sitter'")



def check_problems(tmp_path: Path, text: str) -> tuple[str, ...]:
    """What `profile check` finds wrong with the profile text, written to a file below tmp_path."""
    (tmp_path / "p.yaml").write_text(text)
    found = build_controllers().spec.check_profile(CheckProfile(Path("app"), str(tmp_path / "p.yaml")))
    assert isinstance(found, ProfileChecked)
    return tuple(problem.text for problem in found.problems)


def checked(tmp_path, monkeypatch, readers):
    (tmp_path / "p.yaml").write_text(PROFILE)
    (tmp_path / "src" / "core").mkdir(parents=True)
    (tmp_path / "src" / "core" / "a.ts").write_text("export const a = 1;\n")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(wiring, "READERS", readers)
    controllers = build_controllers()
    app = build(controllers.rules, controllers.scaffold, controllers.spec, controllers.review, lambda: None)
    return CliRunner().invoke(app, ["check", "--app", "src", "--profile", "p.yaml"])


def test_typescript_is_a_language_a_profile_may_name(tmp_path):
    (tmp_path / "p.yaml").write_text(PROFILE)
    view = build_controllers().spec.profile(str(tmp_path / "p.yaml"))
    assert isinstance(view, ProfileView)
    assert (view.language.name, view.language.extensions, view.language.member) == (
        "typescript", (".ts", ".tsx", ".mts", ".cts"), "#")


def test_a_profile_that_names_no_language_is_read_as_python(tmp_path):
    (tmp_path / "p.yaml").write_text("name: p\nparts:\n  core/: {role: the rules}\n")
    view = build_controllers().spec.profile(str(tmp_path / "p.yaml"))
    assert isinstance(view, ProfileView)
    assert view.language.name == "python"


def test_a_typescript_app_is_checked_with_the_extra_installed(tmp_path, monkeypatch):
    result = checked(tmp_path, monkeypatch, wiring.READERS)
    assert (result.exit_code, result.output.splitlines()[0]) == (0, "OK: no violations")


def test_without_the_extra_a_check_is_refused_in_one_line_saying_how_to_install_it(tmp_path, monkeypatch):
    without_extra = partial(wiring.READERS["typescript"], grammars=missing)
    result = checked(tmp_path, monkeypatch, {**wiring.READERS, "typescript": without_extra})
    assert (result.exit_code, result.output) == (2, (
        "error: the profile's language, typescript, needs its reader, which is not installed: install xarch with the "
        "extra, `uv tool install 'xarch[typescript] @ git+https://github.com/paulomtts/xarch'` or "
        "`pip install 'xarch[typescript] @ git+https://github.com/paulomtts/xarch'`\n"))


def test_node_test_is_read_under_typescript_and_refused_under_python(tmp_path):
    profile = "name: p\nlanguage: {}\ntesting: node-test\nparts:\n  core/: {{role: the rules}}\n"
    assert check_problems(tmp_path, profile.format("typescript")) == ()
    problems = check_problems(tmp_path, profile.format("python"))
    assert any("testing.declared.0.call: its check reads test.call" in problem for problem in problems)


@pytest.mark.parametrize("form", [
    pytest.param("{decorator: x.parametrize, columns_from: {position: 0}, rows: {position: 1}, row: literal, "
                 "id: {position: 0}}", id="decorator"),
    pytest.param("{call: x.each, columns_from: {position: 0}, rows: {position: 1}, row: literal, id: {position: 0}}",
                 id="call"),
])
def test_a_table_form_typescript_does_not_read_is_refused_at_its_entry(tmp_path, form):
    text = (f"name: p\nlanguage: typescript\ntesting:\n  files: ['*.test.ts']\n  declared: [{{function: 'test*'}}]\n"
            f"  tables: [{form}]\nparts:\n  core/: {{role: the rules}}\n")
    kind = "decorator" if form.startswith("{decorator") else "call"
    assert any(f"testing.tables.0.{kind}: its check reads function.tables.{kind}" in problem
               for problem in check_problems(tmp_path, text))


CALL_FORM = "{call: ['node:test#test'], title: %s, body: %s}"


@pytest.mark.parametrize("testing, address", [
    pytest.param("declared: [%s]" % (CALL_FORM % ("{keyword: name}", "{position: -1}")),
                 "testing.declared.0.title.keyword", id="a title by a keyword"),
    pytest.param("declared: [%s]" % (CALL_FORM % ("{position: 0}", "{keyword: fn}")),
                 "testing.declared.0.body.keyword", id="a body by a keyword"),
    pytest.param("declared: [%s]\n  tables: [{loop: true, columns_from: bound, row: 'node:test#test', id: {keyword: id}}]"
                 % (CALL_FORM % ("{position: 0}", "{position: -1}")), "testing.tables.0.id.keyword", id="a row id by a keyword"),
    pytest.param("declared: [%s]\n  mocks: {calls: ['node:test#mock.fn'], specs: [{keyword: spec}]}"
                 % (CALL_FORM % ("{position: 0}", "{position: -1}")), "testing.mocks.specs.0.keyword",
                 id="a mock spec by a keyword"),
])
def test_a_key_that_reads_keyword_arguments_is_refused_under_typescript_at_its_entry(tmp_path, testing, address):
    text = f"name: p\nlanguage: typescript\ntesting:\n  files: ['*.test.ts']\n  {testing}\nparts:\n  core/: {{role: the rules}}\n"
    assert any(f"{address}: its check reads call.keywords" in problem for problem in check_problems(tmp_path, text))


def test_the_typescript_reader_s_grades_are_those_its_design_gives():
    supplies = yaml.safe_load(TYPESCRIPT.read_text(encoding="utf-8"))["supplies"]
    assert supplies == SPEC_SUPPLIES
