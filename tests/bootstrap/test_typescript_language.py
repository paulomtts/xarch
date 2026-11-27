"""TypeScript as a language a profile names, read through the wired app; without its extra, a check of a TypeScript
app is refused in one line that says how to install it."""
from typer.testing import CliRunner

from xarch.bootstrap import wiring
from xarch.bootstrap.wiring import build_controllers
from xarch.cli.app import build
from xarch.modules.rules.adapters.fs_source_tree import FsSourceTree
from xarch.modules.rules.adapters.tree_sitter_source_tree import TreeSitterSourceTree
from xarch.modules.spec.contract import ProfileView

PROFILE = "name: p\nlanguage: typescript\nparts:\n  core/: {role: the rules}\n"


def missing():
    raise ImportError("No module named 'tree_sitter'")


class WithoutExtra(TreeSitterSourceTree):
    """The reader of TypeScript as it is when the extra is not installed."""

    def __init__(self, fs, reads, jsonc):
        super().__init__(fs, reads, jsonc, grammars=missing)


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
    result = checked(tmp_path, monkeypatch, (FsSourceTree, TreeSitterSourceTree))
    assert (result.exit_code, result.output.splitlines()[0]) == (0, "OK: no violations")


def test_without_the_extra_a_check_is_refused_in_one_line_saying_how_to_install_it(tmp_path, monkeypatch):
    result = checked(tmp_path, monkeypatch, (FsSourceTree, WithoutExtra))
    assert (result.exit_code, result.output) == (2, (
        "error: the profile's language, typescript, needs its reader, which is not installed: install xarch with the "
        "extra, `uv tool install 'xarch[typescript] @ git+https://github.com/paulomtts/xarch'` or "
        "`pip install 'xarch[typescript] @ git+https://github.com/paulomtts/xarch'`\n"))
