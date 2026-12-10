"""pjx-ls at commit 3fb8a9c, a VS Code extension written in TypeScript, checked against the profile of the design
(section 6.2, `corpora/pjx-ls-3fb8a9c.yaml`), gives exactly the findings recorded beside it
(`corpora/pjx-ls-3fb8a9c.json`): each finding's rule, file, line, message and fix, the violations in order of file,
line and rule, then the weak findings in the order found, and the enforcement lists of what is dynamic, approximate,
unresolved and ungoverned. Its source is kept beside this test as data (`corpora/pjx-ls-3fb8a9c.tar.xz`, from
`git archive 3fb8a9c`): its src/, the tests that cover each case of reading, its tsconfig.json and package.json, which
the reader reads there, and its LICENSE.

Since no oracle reads TypeScript, the findings were written by hand from the design's section 6.3 and reviewed line by
line against the source; they are never dumped from the code under test. A difference is either a bug of the reader,
fixed in the reader with a row in the unit test of its group of facts, or a wrong prediction, corrected by hand in the
one finding after reading the source at its file and line.
"""
import json
import tarfile
from pathlib import Path

from tests.bootstrap.recorded import CORPORA, archived, first_difference
from xarch.bootstrap.wiring import build_controllers
from xarch.modules.rules.contract import AppChecked, CheckApp

PROFILE = CORPORA / "pjx-ls-3fb8a9c.yaml"
RECORDED = CORPORA / "pjx-ls-3fb8a9c.json"


def check(project: Path) -> AppChecked:
    checked = build_controllers().rules.check_app(CheckApp(project / "src", str(PROFILE), project, project / "test", True))
    assert isinstance(checked, AppChecked)
    return checked


def test_pjx_ls_at_3fb8a9c_gives_the_findings_written_by_hand(tmp_path):
    checked = check(archived("pjx-ls-3fb8a9c", tmp_path))
    recorded = json.loads(RECORDED.read_text(encoding="utf-8"))
    found = ([["V", v.rule, v.file, v.line, v.message, v.fix] for v in checked.violations]
             + [["W", w.rule, w.file, w.line, w.message, w.fix] for w in checked.enforcement.weak])
    assert first_difference(found, recorded["findings"]) == ""


def test_pjx_ls_s_enforcement_lists_are_those_written_by_hand(tmp_path):
    enforcement = check(archived("pjx-ls-3fb8a9c", tmp_path)).enforcement
    recorded = json.loads(RECORDED.read_text(encoding="utf-8"))
    assert ([f"{at.file}:{at.line}" for at in enforcement.dynamic], list(enforcement.approximate),
            list(enforcement.unresolved), list(enforcement.ungoverned)) == (
        recorded["dynamic"], recorded["approximate"], recorded["unresolved"], recorded["ungoverned"])


def test_the_archive_keeps_the_license_and_the_settings_the_reader_reads_and_no_profile():
    with tarfile.open(CORPORA / "pjx-ls-3fb8a9c.tar.xz") as archive:
        names = archive.getnames()
    assert {"LICENSE", "tsconfig.json", "package.json"} <= set(names) and "architecture.yaml" not in names
