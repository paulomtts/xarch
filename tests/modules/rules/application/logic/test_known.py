"""The public names a profile accepts as only the tests' (guards.dead-code.known), on hand-made source files: a name
the tests-only check lists that an entry names is accepted and no longer listed, and an entry that no longer holds is
listed itself."""
from dataclasses import replace

import pytest

from tests.modules.rules.application.logic.checks import accepting
from tests.modules.rules.builders import BRACE, imp, in_tests, profile, source
from xarch.kernel.source import Import
from xarch.modules.rules.domain.outcomes import Accepting
from xarch.modules.rules.domain.parsed import Class, Constant, Function, Surface
from xarch.modules.rules.domain.published import KnownName, Weak

LOGIC = "modules/docs/application/logic/rule.py"
DEFINED = source(LOGIC, classes=(Class(3, "Rule"), Class(5, "_Hidden"), Class(7, "Refused", exception=True)),
                 functions=(Function(9, "decide"), Function(11, "_helper"), Function(13, "run", owner="Rule")),
                 named=frozenset({"Rule", "decide", "_helper", "run"}))
USER = source("modules/docs/application/services/doc.py", named=frozenset({"decide"}))
KEY = "guards.dead-code.known"
TEST = "modules/docs/application/logic/test_rule.py"
TESTED = in_tests(TEST, functions=(Function(3, "test_rule", named=frozenset({"Rule", "decide"})),))
"""A test that names Rule and decide in its code."""


def listed(name: str, line: int) -> Weak:
    """What the tests-only check lists of a name of LOGIC."""
    return Weak("dead-code", f"app/{LOGIC}", line, f"{name} is public, but no other file of the app names it: only the "
                                                   "tests, or nothing, use it (guards.dead-code.tests_only)",
                f"delete {name} and what tests it alone, or make it private when its own file uses it, or use it where "
                "the app needs it")


def untested(name: str, line: int) -> Weak:
    """An entry the tests-only check lists that no test names."""
    return Weak("dead-code", f"app/{LOGIC}", line, f"{name} is listed by {KEY} as only the tests', but no test names it "
                                                   f"either ({KEY})",
                f"make it private when its own file uses it, or delete it, and drop {LOGIC}:{name} from {KEY}")


def absent(path: str, name: str) -> Weak:
    """An entry whose file defines no public class or top-level function of its name."""
    return Weak("dead-code", f"app/{path}", 0, f"{path} defines no public class or top-level function {name}, which "
                                               f"{KEY} lists ({KEY})",
                f"drop {path}:{name} from {KEY}, or name the file and the name as they are now")


@pytest.mark.parametrize("app, known, then", [
    pytest.param([DEFINED], (), Accepting((listed("Rule", 3), listed("decide", 9)), ()),
                 id="with no entry the check lists what it finds"),
    pytest.param([DEFINED], (f"{LOGIC}:Rule",), Accepting((listed("decide", 9),), (KnownName(f"app/{LOGIC}", 3, "Rule"),)),
                 id="a class an entry names is accepted and no longer listed"),
    pytest.param([DEFINED], (f"{LOGIC}:decide", f"{LOGIC}:Rule"),
                 Accepting((), (KnownName(f"app/{LOGIC}", 9, "decide"), KnownName(f"app/{LOGIC}", 3, "Rule"))),
                 id="a top-level function too, each in the order of the entries"),
    pytest.param([DEFINED], (f"{LOGIC}:Gone",), Accepting((listed("Rule", 3), listed("decide", 9), absent(LOGIC, "Gone")), ()),
                 id="an entry whose file defines no such name is listed after what the check lists"),
    pytest.param([DEFINED], ("modules/docs/gone.py:Rule",),
                 Accepting((listed("Rule", 3), listed("decide", 9), absent("modules/docs/gone.py", "Rule")), ()),
                 id="an entry whose file the app does not hold is listed at that file"),
    pytest.param([DEFINED], (f"{LOGIC}:_helper", f"{LOGIC}:Refused", f"{LOGIC}:run"),
                 Accepting((listed("Rule", 3), listed("decide", 9), absent(LOGIC, "_helper"), absent(LOGIC, "Refused"),
                            absent(LOGIC, "run")), ()),
                 id="a private name, an exception and a method are none of what the check reads"),
    pytest.param([DEFINED, USER], (f"{LOGIC}:decide",),
                 Accepting((listed("Rule", 3), Weak("dead-code", f"app/{LOGIC}", 9,
                                                    f"decide is listed by {KEY} as only the tests', but another file of "
                                                    f"the app names it ({KEY})", f"drop {LOGIC}:decide from {KEY}: the app uses it")), ()),
                 id="an entry whose name another file of the app names is listed at the name"),
])
def test_the_names_a_profile_accepts_as_only_the_tests_are_taken_out_and_those_that_no_longer_are_listed(app, known, then):
    assert accepting(app, profile(dead_code=True, tests_only=True, tests_only_known=known), "app", [TESTED]) == then


@pytest.mark.parametrize("tests, then", [
    pytest.param([], Accepting((listed("decide", 9), untested("Rule", 3)), ()), id="an entry no test names is listed"),
    pytest.param([in_tests(TEST, functions=(Function(3, "test_rule", named=frozenset({"decide"})),))],
                 Accepting((listed("decide", 9), untested("Rule", 3)), ()),
                 id="an entry a test names no part of is listed though the test names another name of the file"),
    pytest.param([in_tests(TEST, named=frozenset({"Rule"}), constants=(Constant(1, "KNOWN"),))],
                 Accepting((listed("decide", 9), untested("Rule", 3)), ()),
                 id="a name only a string of a test holds is named by no test"),
    pytest.param([in_tests(TEST, Import(1, ("app", "modules", "docs", "application", "logic", "rule"), ("Rule",)))],
                 Accepting((listed("decide", 9),), (KnownName(f"app/{LOGIC}", 3, "Rule"),)),
                 id="a test that imports it names it"),
    pytest.param([in_tests(TEST, constants=(Constant(1, "RULE", frozenset({"Rule"})),))],
                 Accepting((listed("decide", 9),), (KnownName(f"app/{LOGIC}", 3, "Rule"),)),
                 id="so does a top-level assignment of a test that mentions it"),
])
def test_an_entry_holds_only_when_a_test_names_it_in_its_code(tests, then):
    assert accepting([DEFINED], profile(dead_code=True, tests_only=True, tests_only_known=(f"{LOGIC}:Rule",)), "app",
                     tests) == then


def test_with_the_tests_only_check_off_nothing_is_listed_or_accepted():
    assert accepting([DEFINED], profile(dead_code=True, tests_only_known=(f"{LOGIC}:Rule",)), "app") == Accepting((), ())


BRACED = "modules/docs/application/logic/rule.ts"


@pytest.mark.parametrize("public, then", [
    pytest.param(False, Accepting((absent(BRACED, "Rule"),), ()),
                 id="an entry naming a class the reader says is not public names none"),
    pytest.param(True, Accepting((), (KnownName(f"app/{BRACED}", 3, "Rule"),)),
                 id="one naming a class it says is public is accepted"),
])
def test_under_a_language_with_no_private_prefix_an_entry_is_held_to_what_the_reader_says_is_public(public, then):
    defined = source(BRACED, classes=(Class(3, "Rule", public=public),), language=BRACE)
    tested = in_tests("modules/docs/application/logic/test_rule.ts",
                      functions=(Function(3, "test_rule", named=frozenset({"Rule"})),), language=BRACE)
    checked = profile(dead_code=True, tests_only=True, tests_only_known=(f"{BRACED}:Rule",), language=BRACE)
    assert accepting([defined], checked, "app", [tested]) == then


ENTRY = "guards.dead-code.entry_points"


def no_longer_called(path: str, name: str, line: int) -> Weak:
    """An entry point whose name another file of the app names."""
    return Weak("dead-code", f"app/{path}", line, f"{name} is listed by {ENTRY} as called from outside the app, but "
                                                 f"another file of the app names it ({ENTRY})",
                f"drop {path}:{name} from {ENTRY}: the app calls it")


def no_entry(path: str, name: str) -> Weak:
    """An entry point whose file defines no public class or top-level function of its name."""
    return Weak("dead-code", f"app/{path}", 0, f"{path} defines no public class or top-level function {name}, which "
                                               f"{ENTRY} lists ({ENTRY})",
                f"drop {path}:{name} from {ENTRY}, or name the file and the name as they are now")


@pytest.mark.parametrize("app, entries, tests, then", [
    pytest.param([DEFINED], (f"{LOGIC}:decide",), [],
                 Accepting((listed("Rule", 3),), (), (KnownName(f"app/{LOGIC}", 9, "decide"),)),
                 id="a name something outside the app calls is accepted though no test names it"),
    pytest.param([DEFINED], (f"{LOGIC}:decide",), [TESTED],
                 Accepting((listed("Rule", 3),), (), (KnownName(f"app/{LOGIC}", 9, "decide"),)),
                 id="and though a test names it"),
    pytest.param([DEFINED], (f"{LOGIC}:Rule", f"{LOGIC}:decide"), [],
                 Accepting((), (), (KnownName(f"app/{LOGIC}", 3, "Rule"), KnownName(f"app/{LOGIC}", 9, "decide"))),
                 id="a class too, each in the order of the entries"),
    pytest.param([DEFINED], (f"{LOGIC}:gone",), [],
                 Accepting((listed("Rule", 3), listed("decide", 9), no_entry(LOGIC, "gone")), ()),
                 id="an entry whose file defines no such name is listed after what the check lists"),
    pytest.param([DEFINED], ("modules/docs/gone.py:decide",), [],
                 Accepting((listed("Rule", 3), listed("decide", 9), no_entry("modules/docs/gone.py", "decide")), ()),
                 id="an entry whose file the app does not hold is listed at that file"),
    pytest.param([DEFINED], (f"{LOGIC}:_helper", f"{LOGIC}:Refused", f"{LOGIC}:run"), [],
                 Accepting((listed("Rule", 3), listed("decide", 9), no_entry(LOGIC, "_helper"),
                            no_entry(LOGIC, "Refused"), no_entry(LOGIC, "run")), ()),
                 id="a private name, an exception and a method are none of what the check reads"),
    pytest.param([DEFINED, USER], (f"{LOGIC}:decide",), [],
                 Accepting((listed("Rule", 3), no_longer_called(LOGIC, "decide", 9)), ()),
                 id="an entry whose name another file of the app names is listed at the name"),
])
def test_the_names_a_profile_says_something_outside_the_app_calls_are_taken_out_with_no_test_and_stale_ones_listed(
        app, entries, tests, then):
    checked = profile(dead_code=True, tests_only=True, tests_only_entry_points=entries)
    assert accepting(app, checked, "app", tests) == then


def test_known_and_entry_points_each_accept_their_own_names_side_by_side():
    checked = profile(dead_code=True, tests_only=True, tests_only_known=(f"{LOGIC}:Rule",),
                      tests_only_entry_points=(f"{LOGIC}:decide",))
    assert accepting([DEFINED], checked, "app", [TESTED]) == Accepting(
        (), (KnownName(f"app/{LOGIC}", 3, "Rule"),), (KnownName(f"app/{LOGIC}", 9, "decide"),))


def test_with_the_tests_only_check_off_no_entry_point_is_listed_or_accepted():
    assert accepting([DEFINED], profile(dead_code=True, tests_only_entry_points=(f"{LOGIC}:decide",)), "app") == \
        Accepting((), ())


SHAPES = "modules/docs/application/logic/shapes.ts"
"""A file of the app whose public Shape only the surface of its public make reaches, which another file names."""
STRUCTURAL = replace(BRACE, structural=True)


@pytest.mark.parametrize("key, entry, message, fix", [
    pytest.param(KEY, "tests_only_known", f"Shape is listed by {KEY} as only the tests', but what its file exports "
                 f"that another file of the app names reaches it by its type ({KEY})",
                 f"drop {SHAPES}:Shape from {KEY}: the app uses it by its shape", id="known"),
    pytest.param(ENTRY, "tests_only_entry_points", f"Shape is listed by {ENTRY} as called from outside the app, but "
                 f"what its file exports that another file of the app names reaches it by its type ({ENTRY})",
                 f"drop {SHAPES}:Shape from {ENTRY}: the app uses it by its shape", id="entry_points"),
])
def test_an_entry_the_check_does_not_list_because_the_surface_of_a_used_declaration_reaches_it_says_so(
        key, entry, message, fix):
    shapes = source(SHAPES, classes=(Class(3, "Shape", record=True),), functions=(Function(5, "make"),),
                    surface=(Surface("Shape", True, True), Surface("make", True, False, frozenset({"Shape"}))),
                    language=STRUCTURAL)
    user = source("modules/docs/application/services/doc.ts", named=frozenset({"make"}), language=STRUCTURAL)
    tested = in_tests("modules/docs/application/logic/test_shapes.ts",
                      functions=(Function(3, "test_shape", named=frozenset({"Shape"})),))
    checked = profile(dead_code=True, tests_only=True, language=STRUCTURAL, **{entry: (f"{SHAPES}:Shape",)})
    assert accepting([shapes, user], checked, "app", [tested]) == Accepting(
        (Weak("dead-code", f"app/{SHAPES}", 3, message, fix),), ())


def test_an_entry_point_can_accept_a_shape_itself():
    shapes = source(SHAPES, classes=(Class(3, "Shape", record=True),), surface=(Surface("Shape", True, True),),
                    language=STRUCTURAL)
    checked = profile(dead_code=True, tests_only=True, language=STRUCTURAL,
                      tests_only_entry_points=(f"{SHAPES}:Shape",))
    assert accepting([shapes], checked, "app", []) == Accepting((), (), (KnownName(f"app/{SHAPES}", 3, "Shape"),))


def test_an_entry_another_file_reaches_by_an_import_is_said_to_be_named_by_it_not_reached_by_its_type():
    anonymous = source(SHAPES, classes=(Class(3, "default"),), exported=(("default", "default"),), language=STRUCTURAL)
    user = source("modules/docs/application/services/doc.ts",
                  imp(1, "app.modules.docs.application.logic.shapes", "default", language=STRUCTURAL),
                  language=STRUCTURAL)
    tested = in_tests("modules/docs/application/logic/test_shapes.ts",
                      functions=(Function(3, "test_shape", named=frozenset({"default"})),))
    checked = profile(dead_code=True, tests_only=True, language=STRUCTURAL, tests_only_known=(f"{SHAPES}:default",))
    assert accepting([anonymous, user], checked, "app", [tested]) == Accepting((
        Weak("dead-code", f"app/{SHAPES}", 3, f"default is listed by {KEY} as only the tests', but another file of the "
                                              f"app names it ({KEY})", f"drop {SHAPES}:default from {KEY}: the app uses it"),
    ), ())


def test_an_entry_of_a_file_with_no_surface_is_never_said_to_be_reached_by_its_type():
    rule = source(LOGIC, classes=(Class(3, "Rule"),), functions=(Function(5, "Rule"),))
    package = source("modules/docs/application/logic/__init__.py", named=frozenset({"Rule"}))
    found = accepting([rule, package], profile(dead_code=True, tests_only=True, tests_only_known=(f"{LOGIC}:Rule",)),
                      "app", [TESTED])
    assert all("by its type" not in item.message for item in found.listed)
