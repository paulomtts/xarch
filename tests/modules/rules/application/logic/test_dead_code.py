"""The dead-code check on hand-made source files: a port no other file of the app names, and a fake no test names."""
from dataclasses import replace

import pytest

from tests.modules.rules.application.logic.checks import checked as run_checks
from tests.modules.rules.application.logic.checks import dead_code as violations
from tests.modules.rules.application.logic.checks import only_by_tests, untested
from tests.modules.rules.builders import BRACE, imp, in_tests, profile, source
from xarch.modules.rules.application.logic import expansion
from xarch.modules.rules.domain.parsed import Class, Function, Method, Surface
from xarch.modules.rules.domain.published import Weak

PROTOCOL = ("typing", "Protocol")
PORT_FILE = "modules/docs/application/ports/repo.py"
REPO = Class(3, "Repo", (PROTOCOL,), (Method(4, "get", "int"),), interface=True)
NOTIFIER = Class(8, "Notifier", (PROTOCOL,), (Method(9, "send", "None"),), interface=True)
ON = profile(dead_code=True)
PORTS = source(PORT_FILE, classes=(REPO, NOTIFIER), named=frozenset({"Repo", "Notifier", "Protocol"}))
SERVICE = "modules/docs/application/services/doc.py"
DEAD_PORT = "app/{path}:{line}: {name} is a port that nothing else in the app names (dead-code)"


def uses(path: str, *names: str):
    return source(path, named=frozenset(names))


def fake(name: str, line: int = 1, *names: str) -> Class:
    return Class(line, name, (), (), (), frozenset(names))


def problems(app, tests=(), checked=ON, has_tests=True) -> list[str]:
    return [str(v) for v in violations(list(app), list(tests), checked, has_tests)]


def dead_port(name: str, line: int) -> str:
    return DEAD_PORT.format(path=PORT_FILE, line=line, name=name)


@pytest.mark.parametrize("other, expected", [
    pytest.param(uses(SERVICE, "Repo", "Notifier"), [], id="a service that names both"),
    pytest.param(uses(SERVICE, "Repo"), ["Notifier"], id="a port no one names is reported"),
    pytest.param(uses("modules/docs/adapters/db.py", "Repo", "Notifier"), [],
                 id="an adapter that names a port uses it"),
    pytest.param(uses("bootstrap/app.py", "Repo", "Notifier"), ["Repo", "Notifier"],
                 id="the part that may import everything only wires, and is no use"),
    pytest.param(uses("modules/docs/application/ports/__init__.py", "Repo", "Notifier"), ["Repo", "Notifier"],
                 id="a package file that re-exports is no use"),
    pytest.param(uses("modules/docs/domain/doc.py", "Other"), ["Repo", "Notifier"], id="a name that is another"),
])
def test_a_port_is_used_when_another_file_of_the_app_names_it(other, expected):
    lines = {"Repo": 3, "Notifier": 8}
    assert problems([PORTS, other]) == [dead_port(name, lines[name]) for name in expected]


def test_the_port_s_own_file_does_not_use_it_and_another_port_file_does():
    other = source("modules/docs/application/ports/more.py", named=frozenset({"Repo"}))
    assert problems([PORTS, other]) == [dead_port("Notifier", 8)]


def test_only_the_ports_of_the_parts_the_fakes_stand_in_for_are_read():
    elsewhere = source("modules/docs/domain/thing.py", classes=(REPO,), named=frozenset({"Repo"}))
    assert problems([elsewhere]) == []


@pytest.mark.parametrize("tests, expected", [
    pytest.param([in_tests("fakes/repo.py", classes=(fake("FakeRepo"),)),
                  in_tests("modules/docs/application/test_doc.py", named=frozenset({"FakeRepo"}))], [],
                 id="a fake a test names"),
    pytest.param([in_tests("fakes/repo.py", classes=(fake("FakeRepo"),))], ["FakeRepo"], id="a fake no test names"),
    pytest.param([in_tests("fakes/repo.py", classes=(fake("FakeRepo"), fake("Recorder", 5)))], ["FakeRepo"],
                 id="a class of the fakes folder that does not start with the prefix is no fake"),
    pytest.param([in_tests("fakes/repo.py", classes=(fake("FakeRepo", 1, "FakeNotifier"), fake("FakeNotifier", 6))),
                  in_tests("conftest.py", named=frozenset({"FakeRepo"}))], [],
                 id="a fake a used fake names is used"),
    pytest.param([in_tests("fakes/repo.py", classes=(fake("FakeRepo", 1, "FakeNotifier"), fake("FakeNotifier", 6)))],
                 ["FakeRepo", "FakeNotifier"], id="a fake only an unused fake names is not used"),
    pytest.param([in_tests("fakes/repo.py", classes=(fake("FakeA", 1, "FakeB"), fake("FakeB", 6, "FakeA")))],
                 ["FakeA", "FakeB"], id="two fakes that name each other are not used"),
    pytest.param([in_tests("fakes/repo.py", classes=(fake("FakeRepo"),)),
                  in_tests("fakes/__init__.py", named=frozenset({"FakeRepo"}))], ["FakeRepo"],
                 id="a file of the fakes folder with no class does not use a fake"),
    pytest.param([in_tests("fakes/repo.py", classes=(fake("FakeRepo"),)),
                  in_tests("builders.py", named=frozenset({"FakeRepo"}))], [], id="a helper of the tests uses it"),
])
def test_a_fake_is_used_when_a_test_file_outside_the_fakes_names_it_or_a_fake_that_is_used_does(tests, expected):
    names = {"FakeRepo": ("fakes/repo.py", 1), "FakeNotifier": ("fakes/repo.py", 6), "FakeA": ("fakes/repo.py", 1),
             "FakeB": ("fakes/repo.py", 6)}
    used = uses(SERVICE, "Repo", "Notifier")
    assert problems([PORTS, used], tests) == [
        f"tests/{names[name][0]}:{names[name][1]}: {name} is a fake that no test names (dead-code)"
        for name in expected]


def test_without_tests_the_fakes_are_not_looked_for_and_with_the_check_off_nothing_is():
    assert problems([PORTS], has_tests=False) == [dead_port("Repo", 3), dead_port("Notifier", 8)]
    assert problems([PORTS], checked=profile()) == []


def test_the_violations_say_what_to_do():
    port, = [v for v in violations([PORTS, uses(SERVICE, "Notifier")], [], ON, True)]
    assert (port.rule, port.fix) == ("dead-code", "delete Repo and its fake, or add the code that uses it")
    gone = in_tests("fakes/repo.py", classes=(fake("FakeRepo"),))
    [unused] = violations([PORTS, uses(SERVICE, "Repo", "Notifier")], [gone], ON, True)
    assert unused.fix == "delete FakeRepo, or write the test that uses it"


UNTESTED = profile(dead_code=True, untested=True)
CODE = (Function(3, "run", statements=2),)


def untested_files(app, tests, checked=UNTESTED) -> list[str]:
    return [f"{w.file}: {w.message}" for w in untested(app, tests, checked, "app", "tests")]


def test_a_file_of_a_tiered_part_that_no_test_of_its_tier_imports_is_listed_with_what_to_do():
    rule = source("modules/docs/domain/rule.py", functions=CODE)
    assert untested([rule], [], UNTESTED, "app", "tests") == [Weak(
        "dead-code", "app/modules/docs/domain/rule.py", 0,
        "a file of domain/ of modules/docs that no unit test reaches (guards.dead-code.untested)",
        "write its unit test in tests/modules/docs/domain/, or delete what nothing uses")]


def test_a_file_a_test_of_its_tier_imports_is_reached_and_so_is_what_it_imports_in_parts_of_that_tier():
    rule = source("modules/docs/domain/rule.py", imp(1, "app.modules.docs.domain.helper", "x"), functions=CODE)
    helper = source("modules/docs/domain/helper.py", imp(1, "app.modules.docs.application.logic", "deep"),
                    functions=CODE)
    deep = source("modules/docs/application/logic/deep.py", functions=CODE)
    test = in_tests("modules/docs/domain/test_rule.py", imp(1, "app.modules.docs.domain", "rule"))
    assert untested_files([rule, helper, deep], [test]) == []


def test_what_a_reached_file_of_another_tier_imports_is_not_reached():
    controller = source("modules/docs/application/controller.py", imp(1, "app.modules.docs.domain.rule", "x"),
                        functions=CODE)
    rule = source("modules/docs/domain/rule.py", functions=CODE)
    test = in_tests("modules/docs/application/test_publish.py", imp(1, "app.modules.docs.application", "controller"))
    assert untested_files([controller, rule], [test]) == [
        "app/modules/docs/domain/rule.py: a file of domain/ of modules/docs that no unit test reaches "
        "(guards.dead-code.untested)"]


def test_a_test_of_another_tier_does_not_reach_it():
    rule = source("modules/docs/domain/rule.py", functions=CODE)
    test = in_tests("modules/docs/application/test_publish.py", imp(1, "app.modules.docs.domain", "rule"))
    assert len(untested_files([rule], [test])) == 1


def test_test_code_that_is_no_test_reaches_it_too():
    rule = source("modules/docs/domain/rule.py", functions=CODE)
    builder = in_tests("modules/docs/domain/builders.py", imp(1, "app.modules.docs.domain.rule", "make"))
    assert untested_files([rule], [builder]) == []


@pytest.mark.parametrize("file", [
    pytest.param(source("modules/docs/domain/__init__.py", functions=CODE), id="a package file"),
    pytest.param(source("modules/docs/domain/values.py"), id="a file with no code"),
    pytest.param(source("platform/sql.py", functions=CODE), id="a part with no tier"),
    pytest.param(source("modules/docs/domain/errors.py", classes=(Class(3, "Gone", exception=True),),
                        functions=(Function(4, "__init__", owner="Gone", statements=1),)), id="a file of exceptions"),
    pytest.param(source("scripts/seed.py", functions=CODE), id="a file in no part"),
])
def test_what_has_no_code_or_no_tier_is_not_listed(file):
    assert untested_files([file], []) == []


def test_it_is_off_unless_asked():
    rule = source("modules/docs/domain/rule.py", functions=CODE)
    assert untested_files([rule], [], checked=profile(dead_code=True)) == []


ONLY = profile(dead_code=True, tests_only=True)
LOGIC = "modules/docs/application/logic/rule.py"
DEFINED = source(LOGIC, classes=(Class(3, "Rule"), Class(5, "_Hidden"), Class(7, "Refused", exception=True)),
                 functions=(Function(9, "decide"), Function(11, "_helper"), Function(13, "run", owner="Rule")),
                 named=frozenset({"Rule", "decide", "_helper", "run"}))


def listed_only(*files, checked=ONLY) -> list[str]:
    return [f"{w.file}:{w.line}: {w.message.split(' ')[0]}" for w in only_by_tests(list(files), checked)
            if isinstance(w, Weak)]


def test_a_public_class_or_top_level_function_no_other_file_of_the_app_names_is_listed_with_what_to_do():
    assert only_by_tests([DEFINED], ONLY) == [
        Weak("dead-code", f"app/{LOGIC}", 3, "Rule is public, but no other file of the app names it: only the tests, "
                                             "or nothing, use it (guards.dead-code.tests_only)",
             "delete Rule and what tests it alone, or make it private when its own file uses it, or use it where the "
             "app needs it"),
        Weak("dead-code", f"app/{LOGIC}", 9, "decide is public, but no other file of the app names it: only the "
                                             "tests, or nothing, use it (guards.dead-code.tests_only)",
             "delete decide and what tests it alone, or make it private when its own file uses it, or use it where the "
             "app needs it")]


def test_a_name_another_file_names_is_not_listed_but_a_package_file_s_re_export_is_no_use():
    assert listed_only(DEFINED, uses(SERVICE, "Rule", "decide")) == []
    assert listed_only(DEFINED, uses("modules/docs/application/logic/__init__.py", "Rule", "decide")) == [
        f"app/{LOGIC}:3: Rule", f"app/{LOGIC}:9: decide"]


def test_nothing_is_listed_unless_the_guard_asks_for_it():
    assert listed_only(DEFINED, checked=profile(dead_code=True)) == []


@pytest.mark.parametrize("cls, expected", [
    pytest.param(Class(3, "Rule", public=False), [], id="a class the reader says is not public is not read"),
    pytest.param(Class(3, "_Rule"), ["app/modules/docs/application/logic/rule.ts:3: _Rule"],
                 id="one it says is public is, whatever its spelling"),
])
def test_under_a_language_with_no_private_prefix_the_reader_alone_says_which_names_only_the_tests_use(cls, expected):
    braced = profile(dead_code=True, tests_only=True, language=BRACE)
    file = source("modules/docs/application/logic/rule.ts", classes=(cls,), language=BRACE)
    assert listed_only(file, checked=braced) == expected


def test_with_several_prefixes_a_fake_of_any_of_them_no_test_names_is_reported():
    two = profile(dead_code=True, fakes=replace(ON.fakes, prefix="InMemory", prefixes=("InMemory", "Fake")))
    tests = [in_tests("fakes/repo.py", classes=(fake("FakeRepo"), fake("InMemoryStore", 4, "FakeRepo"),
                                                fake("Recorder", 8), fake("InMemory", 9))),
             in_tests("modules/docs/application/test_doc.py", named=frozenset({"InMemoryStore"}))]
    assert problems([PORTS, uses(SERVICE, "Repo", "Notifier")], tests, two) == []
    assert problems([PORTS, uses(SERVICE, "Repo", "Notifier")], tests[:1], two) == [
        "tests/fakes/repo.py:1: FakeRepo is a fake that no test names (dead-code)",
        "tests/fakes/repo.py:4: InMemoryStore is a fake that no test names (dead-code)"]


STRUCTURAL = replace(BRACE, structural=True)
"""A language whose types match by their shape, as TypeScript's data file says."""
BRACE_PORTS = "modules/docs/application/ports/repo.ts"


def reaching(name: str, *more: Surface) -> tuple[Surface, ...]:
    """A surface on which a public function of the file, make, refers to name, a shape."""
    return Surface(name, True, True), Surface("make", True, False, frozenset({name})), *more


TS_SERVICE = SERVICE.replace(".py", ".ts")
"""The file of the services the rows of BRACE_PORTS name it from."""


def brace_ports(*classes: Class, language=STRUCTURAL, surface: tuple[Surface, ...] = (), named: tuple[str, ...] = (),
                by: str = TS_SERVICE, entry_points: tuple[str, ...] = (), tests: tuple[str, ...] = ()) -> list[str]:
    """The names of the ports dead-code reports of BRACE_PORTS, its surface given, another file (by; BRACE_PORTS itself
    when it is so) naming named, and a test naming tests."""
    checked = profile(dead_code=True, language=language, tests_only=bool(entry_points),
                      tests_only_entry_points=entry_points)
    own = frozenset(named) if by == BRACE_PORTS else frozenset()
    ports = source(BRACE_PORTS, classes=classes, language=language, surface=surface, named=own)
    others = [source(by, language=language, named=frozenset(named))] if by != BRACE_PORTS else []
    test = in_tests("modules/docs/test_repo.ts", named=frozenset(tests))
    return [v.message.split(" ")[0] for v in violations([ports, *others], [test], checked, True)]


@pytest.mark.parametrize("language, cls, surface, named, expected", [
    pytest.param(STRUCTURAL, replace(REPO, public=False), (), (), [],
                 id="structural: one its file does not export is no port"),
    pytest.param(STRUCTURAL, REPO, reaching("Repo"), ("make",), [],
                 id="structural: one the surface of a declaration of its file that another file names reaches is used"),
    pytest.param(STRUCTURAL, REPO, reaching("Repo"), (), ["Repo"],
                 id="structural: one the surface of a declaration no other file names reaches is not"),
    pytest.param(STRUCTURAL, REPO, (), (), ["Repo"], id="structural: an exported one that nothing refers to is still a port"),
    pytest.param(BRACE, replace(REPO, public=False), (), (), ["Repo"], id="by name: one not public is still a port"),
    pytest.param(BRACE, REPO, reaching("Repo"), ("make",), ["Repo"], id="by name: the surface is not read"),
])
def test_under_a_language_whose_types_match_by_shape_a_port_is_one_its_file_exports_and_its_surface_does_not_use(
        language, cls, surface, named, expected):
    assert brace_ports(cls, language=language, surface=surface, named=named) == expected


def test_a_port_reached_only_through_a_declaration_nothing_uses_is_reported_with_its_message():
    checked = profile(dead_code=True, language=STRUCTURAL)
    ports = source(BRACE_PORTS, classes=(REPO,), language=STRUCTURAL, surface=reaching("Repo"))
    assert [str(v) for v in violations([ports, source(TS_SERVICE, language=STRUCTURAL)], [], checked, True)] == [
        f"app/{BRACE_PORTS}:3: Repo is a port that nothing else in the app names (dead-code)"]


INNER = Surface("Notifier", True, True)
"""The shape a row's Repo refers to."""
OUTER = Surface("Repo", True, True, frozenset({"Notifier"}))
"""Repo, referring to Notifier."""


@pytest.mark.parametrize("surface, named, by, expected", [
    pytest.param((OUTER, INNER), (), TS_SERVICE, ["Repo", "Notifier"], id="a chain of shapes nothing uses, whole"),
    pytest.param((OUTER, INNER), ("Repo",), TS_SERVICE, [], id="a shape another file names leads to those it refers to"),
    pytest.param((OUTER, INNER, Surface("make", True, False, frozenset({"Repo"}))), ("make",), TS_SERVICE, [],
                 id="a declaration another file names leads through each shape"),
    pytest.param((Surface("Repo", True, True), INNER, Surface("T", False, False, frozenset({"Repo"})),
                  Surface("make", True, False, frozenset({"T"}))), ("make",), TS_SERVICE, ["Notifier"],
                 id="through a declaration its file does not export, and only to what it reaches"),
    pytest.param((Surface("Repo", True, True), INNER, Surface("make", False, False, frozenset({"Repo"}))), ("make",),
                 TS_SERVICE, ["Repo", "Notifier"], id="a declaration its file does not export is used by no other file"),
    pytest.param(reaching("Repo", INNER), ("make",), BRACE_PORTS, ["Repo", "Notifier"],
                 id="its own file naming the declaration is no use"),
    pytest.param(reaching("Repo", INNER), ("make",), "bootstrap/wiring.ts", ["Repo", "Notifier"],
                 id="nor is a file that may import everything"),
])
def test_a_shape_is_used_by_its_files_surface_only_through_a_declaration_of_its_file_another_file_names(
        surface, named, by, expected):
    assert brace_ports(REPO, NOTIFIER, surface=surface, named=named, by=by) == expected


def test_a_port_reached_through_a_declaration_only_a_test_names_is_reported():
    assert brace_ports(REPO, surface=reaching("Repo"), tests=("make",)) == ["Repo"]


def test_a_port_reached_through_a_declaration_entry_points_lists_is_used():
    assert brace_ports(REPO, surface=reaching("Repo"), entry_points=(f"{BRACE_PORTS}:make",)) == []
    assert brace_ports(REPO, surface=reaching("Repo"), entry_points=(f"{BRACE_PORTS}:other",)) == ["Repo"]


RULE_TS = "modules/docs/application/logic/rule.ts"
"""A file of the app whose Shape the rows of tests_only list or not."""


@pytest.mark.parametrize("language, surface, named, entry_points, expected", [
    pytest.param(STRUCTURAL, reaching("Shape"), ("make",), (), [],
                 id="structural: one the surface of a declaration another file names reaches is used"),
    pytest.param(STRUCTURAL, reaching("Shape"), (), (), ["Shape"],
                 id="structural: one the surface of a declaration no other file names reaches is listed"),
    pytest.param(STRUCTURAL, reaching("Shape"), (), (f"{RULE_TS}:make",), [],
                 id="structural: one the surface of a declaration entry_points lists reaches is used"),
    pytest.param(STRUCTURAL, (), ("make",), (), ["Shape"], id="structural: one nothing refers to is listed"),
    pytest.param(BRACE, reaching("Shape"), ("make",), (), ["Shape"], id="by name: the surface is not read"),
])
def test_under_a_language_whose_types_match_by_shape_tests_only_passes_over_a_type_its_surface_uses(
        language, surface, named, entry_points, expected):
    file = source(RULE_TS, classes=(Class(3, "Shape", record=True),), language=language, surface=surface)
    checked = profile(dead_code=True, tests_only=True, language=language, tests_only_entry_points=entry_points)
    assert listed_only(file, uses(SERVICE, *named), checked=checked) == [f"app/{RULE_TS}:3: {name}" for name in expected]


ANONYMOUS = (Surface("Repo", True, True), Surface("default", True, False, frozenset({"Repo"})))
"""A surface on which the file's default export, which has no name of its own, refers to Repo."""


@pytest.mark.parametrize("user, expected", [
    pytest.param(source(TS_SERVICE, imp(1, "app.modules.docs.application.ports.repo", "default", language=STRUCTURAL),
                        language=STRUCTURAL), [], id="an import of the file's default reaches what its surface does"),
    pytest.param(source(TS_SERVICE, imp(1, "app.modules.docs.application.ports.other", "default", language=STRUCTURAL),
                        named=frozenset({"default"}), language=STRUCTURAL), ["Repo"],
                 id="another file's default, or the spelling default, does not"),
])
def test_a_default_with_no_name_of_its_own_is_used_only_by_an_import_that_resolves_to_it(user, expected):
    checked = profile(dead_code=True, language=STRUCTURAL)
    ports = source(BRACE_PORTS, classes=(REPO,), language=STRUCTURAL, surface=ANONYMOUS,
                   exported=(("default", "default"),))
    other = source("modules/docs/application/ports/other.ts", exported=(("default", "default"),), language=STRUCTURAL)
    found = run_checks(expansion.book(checked)["dead-code"], checked, [ports, other, user], root="app")
    assert [v.message.split(" ")[0] for v in found] == expected


def test_a_class_with_no_name_of_its_own_that_no_import_reaches_is_listed_however_often_default_is_spelled():
    file = source(RULE_TS, classes=(Class(3, "default"),), exported=(("default", "default"),), language=STRUCTURAL)
    checked = profile(dead_code=True, tests_only=True, language=STRUCTURAL)
    assert listed_only(file, uses(SERVICE, "default"), checked=checked) == [f"app/{RULE_TS}:3: default"]
