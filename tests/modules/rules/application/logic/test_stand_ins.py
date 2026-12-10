"""The stand-ins guard on hand-made source files: a port is read or fire-only by its return annotations, a read port
has a fake, a mock in a test that may use the fakes names a spec that is not a read port (by the first of the
profile's specs it gives: a keyword, the argument at a place, or the type argument at a place), and a fake that does
not define every method of its port is weak."""
from dataclasses import replace

import pytest

from tests.modules.rules.builders import AUTOSPEC, BRACE, MOCK, PERCENT, PROFILE, in_tests, profile, source
from xarch.modules.rules.application.logic.stand_ins import violations, weak
from xarch.modules.rules.domain.parsed import Call, Class, Method, ParameterCall
from xarch.modules.rules.domain.published import Weak
from xarch.profile_values.testing import Fixture, SpecEntry, StandIns

PROTOCOL = ("typing", "Protocol")
PORT_FILE = "modules/docs/application/ports/repo.py"
REPO = ("app", "modules", "docs", "application", "ports", "repo", "Repo")
NOTIFIER = ("app", "modules", "docs", "application", "ports", "repo", "Notifier")
READ = Class(3, "Repo", (PROTOCOL,), (Method(4, "get", "str | None"), Method(5, "save", "None")), interface=True)
FIRE = Class(8, "Notifier", (PROTOCOL,), (Method(9, "send", "None"),), interface=True)
PORTS = source(PORT_FILE, classes=(READ, FIRE))
FAKE = in_tests("fakes/repo.py", classes=(Class(1, "FakeRepo", (), (Method(2, "get", None), Method(3, "save", None))),))
INTEGRATION_TEST = "modules/docs/application/test_publish.py"


def problems(app, tests=(FAKE,), checked=PROFILE, has_tests=True) -> list[str]:
    return [str(v) for v in violations(list(app), list(tests), checked, "app", "tests" if has_tests else None)]


def ported(*classes: Class, path: str = PORT_FILE):
    return source(path, classes=classes)


@pytest.mark.parametrize("classes, expected", [
    pytest.param([READ, FIRE], [], id="a read port with its fake and a fire-only port pass"),
    pytest.param([Class(3, "Repo", (), (Method(4, "get", "int"),), interface=True)], [],
                 id="a class the reader marks is a port, whatever its bases"),
    pytest.param([Class(3, "Store", (PROTOCOL,), (Method(4, "get", "int"),), interface=True)],
                 [f"app/{PORT_FILE}:3: Store is a read port with no fake (stand-ins)"],
                 id="a read port with no fake is reported at the port"),
    pytest.param([Class(3, "Store", (PROTOCOL,), (Method(4, "get", "None"), Method(5, "put", "None")), interface=True)],
                 [], id="a fire-only port needs no fake"),
    pytest.param([Class(3, "Store", (PROTOCOL,), (Method(4, "get", "int"),), interface=True),
                  Class(6, "Other", (PROTOCOL,), (Method(7, "get", "None"),), interface=True)],
                 [f"app/{PORT_FILE}:3: Store is a read port with no fake (stand-ins)"],
                 id="only the read ports of a file need fakes"),
    pytest.param([Class(3, "Store", (PROTOCOL,), (Method(4, "get", None), Method(5, "put", "int")), interface=True)],
                 [f"app/{PORT_FILE}:4: Store.get has no return annotation, and whether Store is fire-only or read "
                  "follows from it (stand-ins)"],
                 id="a method with no return annotation is reported, and the port then has no kind"),
    pytest.param([Class(3, "Store", (PROTOCOL,), (Method(4, "__init__", None), Method(5, "send", "None")),
                        interface=True)], [],
                 id="a dunder method is not one of the port's methods"),
    pytest.param([Class(3, "Store", (PROTOCOL,), (Method(4, "__call__", "int"),), interface=True)],
                 [f"app/{PORT_FILE}:3: Store is a read port with no fake (stand-ins)"],
                 id="__call__ is the method a callable port is"),
    pytest.param([Class(3, "Store", (PROTOCOL,), (), interface=True)], [], id="a port with no methods is neither kind"),
    pytest.param([Class(3, "Store", (PROTOCOL,), (Method(4, "get", "int"),))], [],
                 id="a class with a Protocol base the reader does not mark is no port"),
    pytest.param([Class(3, "Store", (("app", "Base"),), (Method(4, "get", "int"),))], [],
                 id="a class that is not a Protocol is not a port"),
    pytest.param([Class(3, "Store", (None,), (Method(4, "get", "int"),))], [],
                 id="a class whose base is not a name an import binds is not a port"),
])
def test_ports(classes, expected):
    assert problems([ported(*classes)]) == expected


def test_a_protocol_outside_the_parts_the_fakes_stand_in_for_is_not_a_port():
    store = Class(3, "Store", (PROTOCOL,), (Method(4, "get", None),), interface=True)
    assert problems([ported(store, path="modules/docs/domain/store.py"), ported(store, path="scripts/store.py")]) == []


@pytest.mark.parametrize("tests", [
    pytest.param([], id="no fakes at all"),
    pytest.param([in_tests("modules/docs/fakes.py", classes=(Class(1, "FakeRepo"),))],
                 id="a class of the fake's name outside the fakes' folder"),
    pytest.param([in_tests("fakes/repo.py", classes=(Class(1, "RepoFake"),))], id="a fake named otherwise"),
])
def test_a_read_port_without_a_fake_below_the_fakes_folder_is_reported(tests):
    assert problems([PORTS], tests) == [
        f"app/{PORT_FILE}:3: Repo is a read port with no fake (stand-ins)"]


def test_without_a_tests_root_missing_fakes_are_not_reported():
    assert problems([PORTS], [], has_tests=False) == []


def test_without_a_tests_root_ports_are_still_held_to_their_annotations():
    bare = Class(3, "Store", (PROTOCOL,), (Method(4, "get", None),), interface=True)
    assert problems([ported(bare)], [], has_tests=False) == [
        f"app/{PORT_FILE}:4: Store.get has no return annotation, and whether Store is fire-only or read follows from it (stand-ins)"]


@pytest.mark.parametrize("checked", [
    pytest.param(profile(stand_ins=None), id="the guard is off"),
    pytest.param(profile(fakes=None), id="the profile has no fakes"),
])
def test_without_the_guard_or_fakes_nothing_is_checked(checked):
    bare = Class(3, "Store", (PROTOCOL,), (Method(4, "get", None),), interface=True)
    tests = [in_tests(INTEGRATION_TEST, calls=(Call(5, MOCK),)), in_tests("fakes/x.py", classes=(Class(1, "FakeStore"),))]
    assert (problems([ported(bare)], tests, checked), weak([ported(bare)], tests, checked)) == ([], [])


NO_SPEC = (f"tests/{INTEGRATION_TEST}:5: Mock() names nothing it stands in for (stand-ins)")
AUTOSPEC_NO_SPEC = (f"tests/{INTEGRATION_TEST}:5: create_autospec() names nothing it stands in for (stand-ins)")


@pytest.mark.parametrize("call, expected", [
    pytest.param(Call(5, MOCK), [NO_SPEC], id="a mock with no spec is reported"),
    pytest.param(Call(5, MOCK, keywords=(("name", None),)), [NO_SPEC], id="a keyword that is not a spec names none"),
    pytest.param(Call(5, MOCK, (NOTIFIER,)), [], id="a fire-only port given first is a spec"),
    pytest.param(Call(5, MOCK, keywords=(("spec", NOTIFIER),)), [], id="a fire-only port by spec= is a spec"),
    pytest.param(Call(5, MOCK, keywords=(("spec_set", NOTIFIER),)), [], id="a fire-only port by spec_set= is a spec"),
    pytest.param(Call(5, ("unittest", "mock", "MagicMock")), [NO_SPEC.replace("Mock()", "MagicMock()", 1)],
                 id="every mock the profile lists is checked"),
    pytest.param(Call(5, AUTOSPEC, (NOTIFIER,)), [], id="create_autospec given its spec first passes"),
    pytest.param(Call(5, AUTOSPEC, keywords=(("spec", NOTIFIER),)), [], id="create_autospec by spec= passes"),
    pytest.param(Call(5, AUTOSPEC, keywords=(("spec_set", NOTIFIER),)), [AUTOSPEC_NO_SPEC],
                 id="spec_set is not a keyword create_autospec takes its spec by"),
    pytest.param(Call(5, AUTOSPEC), [AUTOSPEC_NO_SPEC], id="create_autospec with no spec is reported"),
    pytest.param(Call(5, MOCK, keywords=(("spec", REPO),)),
                 [f"tests/{INTEGRATION_TEST}:5: Mock(spec=Repo) stands in for Repo, a read port (stand-ins)"],
                 id="a mock of a read port by keyword is reported, pointing to its fake"),
    pytest.param(Call(5, MOCK, (REPO,)),
                 [f"tests/{INTEGRATION_TEST}:5: Mock(Repo) stands in for Repo, a read port (stand-ins)"],
                 id="a mock of a read port given first is reported as written"),
    pytest.param(Call(5, AUTOSPEC, (REPO,)),
                 [f"tests/{INTEGRATION_TEST}:5: create_autospec(Repo) stands in for Repo, a read port (stand-ins)"],
                 id="an autospec of a read port is reported"),
    pytest.param(Call(5, MOCK, unpacked=True), [], id="a mock that unpacks its arguments is not read"),
    pytest.param(Call(5, MOCK, (None,)), [], id="a spec that is not a name an import binds is not read"),
    pytest.param(Call(5, MOCK, (("app", "modules", "docs", "application", "ports", "Repo"),)), [],
                 id="a read port imported from a package that re-exports it is not followed"),
    pytest.param(Call(5, MOCK, (("other", "modules", "docs", "application", "ports", "repo", "Repo"),)), [],
                 id="a spec outside the app is no port"),
    pytest.param(Call(5, ("unittest", "mock", "patch"), ("x",)), [], id="patch is not one of the mocks"),
])
def test_mocks_in_a_test_that_may_use_the_fakes(call, expected):
    assert problems([PORTS], [FAKE, in_tests(INTEGRATION_TEST, calls=(call,))]) == expected


KEYWORDS = (SpecEntry(keyword="spec"), SpecEntry(keyword="spec_set"))
"""The keyword entries of pytest's specs, with no position."""


def placed(position: int | None):
    """PROFILE, its specs the keyword entries and, unless position is None, an entry of the argument at position."""
    assert PROFILE.stand_ins is not None
    specs = KEYWORDS if position is None else (*KEYWORDS, SpecEntry(position=position))
    return replace(PROFILE, stand_ins=replace(PROFILE.stand_ins, specs=specs))


@pytest.mark.parametrize("position, call, expected", [
    pytest.param(None, Call(5, MOCK, (NOTIFIER,)), [NO_SPEC], id="no position: an argument names no spec"),
    pytest.param(None, Call(5, MOCK, (REPO,)), [NO_SPEC], id="no position: a read port as an argument is no spec"),
    pytest.param(None, Call(5, MOCK, keywords=(("spec", NOTIFIER),)), [], id="no position: a keyword still names it"),
    pytest.param(None, Call(5, AUTOSPEC, (NOTIFIER,)), [AUTOSPEC_NO_SPEC],
                 id="no position: an autospec's argument names no spec"),
    pytest.param(1, Call(5, MOCK, (None, NOTIFIER)), [], id="the argument at the position names the spec"),
    pytest.param(1, Call(5, MOCK, (NOTIFIER,)), [NO_SPEC], id="an argument before the position names none"),
    pytest.param(1, Call(5, MOCK, (None, REPO)),
                 [f"tests/{INTEGRATION_TEST}:5: Mock(..., Repo) stands in for Repo, a read port (stand-ins)"],
                 id="a read port at the position is reported as written"),
    pytest.param(1, Call(5, AUTOSPEC, (None, REPO)),
                 [f"tests/{INTEGRATION_TEST}:5: create_autospec(..., Repo) stands in for Repo, a read port (stand-ins)"],
                 id="an autospec takes its spec at the same position"),
])
def test_a_mock_names_its_spec_by_the_argument_at_the_position_the_profile_gives(position, call, expected):
    assert problems([PORTS], [FAKE, in_tests(INTEGRATION_TEST, calls=(call,))], placed(position)) == expected


def specified(*specs: SpecEntry):
    """PROFILE, its specs the entries given, in order."""
    assert PROFILE.stand_ins is not None
    return replace(PROFILE, stand_ins=replace(PROFILE.stand_ins, specs=specs))


@pytest.mark.parametrize("checked, expected", [
    pytest.param(PROFILE, [], id="pytest lists the keywords first: spec= names the fire-only port"),
    pytest.param(specified(SpecEntry(position=0), *KEYWORDS),
                 [f"tests/{INTEGRATION_TEST}:5: Mock(Repo) stands in for Repo, a read port (stand-ins)"],
                 id="a position listed first: the first argument names the read port"),
])
def test_a_call_giving_two_entries_names_its_spec_by_the_first_the_profile_lists(checked, expected):
    call = Call(5, MOCK, (REPO,), keywords=(("spec", NOTIFIER),))
    assert problems([PORTS], [FAKE, in_tests(INTEGRATION_TEST, calls=(call,))], checked) == expected


def test_a_read_port_named_by_a_later_keyword_is_written_with_that_keyword():
    call = Call(5, MOCK, keywords=(("spec_set", REPO),))
    assert problems([PORTS], [FAKE, in_tests(INTEGRATION_TEST, calls=(call,))]) == [
        f"tests/{INTEGRATION_TEST}:5: Mock(spec_set=Repo) stands in for Repo, a read port (stand-ins)"]


def test_an_autospec_reads_the_position_after_the_first_keyword_but_no_later_keyword():
    checked = specified(SpecEntry(keyword="spec"), SpecEntry(keyword="spec_set"), SpecEntry(position=1))
    calls = (Call(5, AUTOSPEC, (None, NOTIFIER)), Call(6, AUTOSPEC, keywords=(("spec_set", NOTIFIER),)))
    assert problems([PORTS], [FAKE, in_tests(INTEGRATION_TEST, calls=calls)], checked) == [
        f"tests/{INTEGRATION_TEST}:6: create_autospec() names nothing it stands in for (stand-ins)"]


def test_a_type_argument_entry_reads_nothing_of_a_call_whose_reader_gives_no_type_arguments():
    checked = specified(SpecEntry(type_argument=0))
    assert problems([PORTS], [FAKE, in_tests(INTEGRATION_TEST, calls=(Call(5, MOCK, (REPO,)),))], checked) == [NO_SPEC]


NO_SPEC_FIXTURE = (f"tests/{INTEGRATION_TEST}:5: mocker.Mock() names nothing it stands in for (stand-ins)")
AUTOSPEC_NO_SPEC_FIXTURE = (f"tests/{INTEGRATION_TEST}:5: mocker.create_autospec() names nothing it stands in for (stand-ins)")


@pytest.mark.parametrize("call, expected", [
    pytest.param(ParameterCall(5, "mocker", "Mock"), [NO_SPEC_FIXTURE], id="a fixture's mock with no spec is reported"),
    pytest.param(ParameterCall(5, "mocker", "MagicMock"), [NO_SPEC_FIXTURE.replace("mocker.Mock()", "mocker.MagicMock()", 1)],
                 id="every mock method the fixture lists is checked"),
    pytest.param(ParameterCall(5, "mocker", "Mock", keywords=(("name", None),)), [NO_SPEC_FIXTURE],
                 id="a keyword that is not a spec names none"),
    pytest.param(ParameterCall(5, "mocker", "Mock", (NOTIFIER,)), [], id="a fire-only port given first is a spec"),
    pytest.param(ParameterCall(5, "mocker", "Mock", keywords=(("spec", NOTIFIER),)), [],
                 id="a fire-only port by spec= is a spec"),
    pytest.param(ParameterCall(5, "mocker", "Mock", keywords=(("spec_set", NOTIFIER),)), [],
                 id="a fire-only port by spec_set= is a spec"),
    pytest.param(ParameterCall(5, "mocker", "create_autospec", (NOTIFIER,)), [],
                 id="the fixture's autospec given its spec first passes"),
    pytest.param(ParameterCall(5, "mocker", "create_autospec", keywords=(("spec_set", NOTIFIER),)),
                 [AUTOSPEC_NO_SPEC_FIXTURE], id="spec_set is not a keyword the fixture's autospec takes its spec by"),
    pytest.param(ParameterCall(5, "mocker", "create_autospec"), [AUTOSPEC_NO_SPEC_FIXTURE],
                 id="the fixture's autospec with no spec is reported"),
    pytest.param(ParameterCall(5, "mocker", "Mock", keywords=(("spec", REPO),)),
                 [f"tests/{INTEGRATION_TEST}:5: mocker.Mock(spec=Repo) stands in for Repo, a read port (stand-ins)"],
                 id="a fixture's mock of a read port by keyword is reported, pointing to its fake"),
    pytest.param(ParameterCall(5, "mocker", "Mock", (REPO,)),
                 [f"tests/{INTEGRATION_TEST}:5: mocker.Mock(Repo) stands in for Repo, a read port (stand-ins)"],
                 id="a fixture's mock of a read port given first is reported as written"),
    pytest.param(ParameterCall(5, "mocker", "create_autospec", (REPO,)),
                 [f"tests/{INTEGRATION_TEST}:5: mocker.create_autospec(Repo) stands in for Repo, a read port (stand-ins)"],
                 id="a fixture's autospec of a read port is reported"),
    pytest.param(ParameterCall(5, "mocker", "Mock", unpacked=True), [], id="a fixture's mock that unpacks is not read"),
    pytest.param(ParameterCall(5, "mocker", "Mock", (None,)), [], id="a spec that is not a name an import binds is not read"),
    pytest.param(ParameterCall(5, "mocker", "create_autospec", (None,)), [],
                 id="an autospec of something that is not a name is not read"),
    pytest.param(ParameterCall(5, "mocker", "create_autospec", unpacked=True), [],
                 id="an autospec that unpacks is not read"),
    pytest.param(ParameterCall(5, "mocker", "patch", ("x",)), [], id="a method the fixture does not list is not a mock"),
    pytest.param(ParameterCall(5, "other", "Mock"), [], id="a parameter the profile does not list is not a fixture"),
    pytest.param(ParameterCall(5, "mocker", "Mock", (NOTIFIER,), unpacked=True), [],
                 id="a spec given first is enough even when the call also unpacks"),
])
def test_mocks_a_fixture_builds_follow_the_rules_of_the_imported_ones(call, expected):
    assert problems([PORTS], [FAKE, in_tests(INTEGRATION_TEST, parameter_calls=(call,))]) == expected


def test_a_fixture_is_no_import_so_a_call_named_like_its_method_is_read_as_a_call_only():
    assert problems([PORTS], [FAKE, in_tests(INTEGRATION_TEST, calls=(Call(5, ("mocker", "Mock")),))]) == []


def test_without_fixtures_in_the_profile_a_parameter_call_is_not_read():
    checked = profile(stand_ins=replace(PROFILE.stand_ins, fixtures=()))
    assert problems([PORTS], [FAKE, in_tests(INTEGRATION_TEST, parameter_calls=(ParameterCall(5, "mocker", "Mock"),))],
                    checked) == []


@pytest.mark.parametrize("path", [
    pytest.param("modules/docs/domain/test_doc.py", id="a unit test"),
    pytest.param("web/test_page.py", id="a rendering test"),
    pytest.param("scripts/test_x.py", id="a test in no tier"),
    pytest.param("fakes/helpers.py", id="a fake"),
])
def test_mocks_in_a_test_barred_from_the_fakes_are_not_checked(path):
    assert problems([PORTS], [FAKE, in_tests(path, calls=(Call(5, MOCK),),
                                             parameter_calls=(ParameterCall(5, "mocker", "Mock"),))]) == []


def fakes(*classes: Class, path: str = "fakes/repo.py"):
    return in_tests(path, classes=classes)


SHORT = f"FakeRepo does not define save, which Repo declares (app/{PORT_FILE})"


@pytest.mark.parametrize("tests, expected", [
    pytest.param([FAKE], [], id="a fake defining every method of its port is not weak"),
    pytest.param([fakes(Class(1, "FakeRepo", (), (Method(2, "get", None),)))],
                 [Weak("stand-ins", "tests/fakes/repo.py", 1, SHORT)], id="a fake missing a method is weak"),
    pytest.param([fakes(Class(1, "FakeRepo", (), (Method(2, "get", None),), ("save",)))], [],
                 id="an attribute of the method's name counts as defined"),
    pytest.param([fakes(Class(1, "FakeRepo", (REPO,)))],
                 [Weak("stand-ins", "tests/fakes/repo.py", 1,
                       f"FakeRepo does not define get, save, which Repo declares (app/{PORT_FILE})")],
                 id="a fake that only subclasses its port is weak, since inherited methods are not followed"),
    pytest.param([fakes(Class(1, "FakeRepo", (), (Method(2, "get", None),)), path="modules/docs/fakes.py")], [],
                 id="a class outside the fakes' folder is not a fake"),
    pytest.param([fakes(Class(1, "FakeOther", ()))], [], id="a fake of no port is not weak"),
    pytest.param([fakes(Class(1, "FakeNotifier", ()))],
                 [Weak("stand-ins", "tests/fakes/repo.py", 1,
                       f"FakeNotifier does not define send, which Notifier declares (app/{PORT_FILE})")],
                 id="a fake of a fire-only port is held to its methods too"),
])
def test_weak(tests, expected):
    assert weak([PORTS], tests, PROFILE) == expected


OTHER_FILE = "modules/other/application/ports/repo.py"
OTHER_REPO = Class(3, "Repo", (PROTOCOL,), (Method(4, "get", "int"), Method(5, "list", "int"),
                                            Method(6, "drop", "None")), interface=True)


@pytest.mark.parametrize("defined, expected", [
    pytest.param(("get", "save"), [], id="a fake meeting one of the ports of its name is not weak"),
    pytest.param(("get",), [Weak("stand-ins", "tests/fakes/repo.py", 1, SHORT)],
                 id="a fake short of every port of its name is shown against the closest"),
])
def test_a_fake_serves_every_port_of_its_name(defined, expected):
    fake = fakes(Class(1, "FakeRepo", (), tuple(Method(2, m, None) for m in defined)))
    assert weak([PORTS, ported(OTHER_REPO, path=OTHER_FILE)], [fake], PROFILE) == expected


def test_one_fake_serves_read_ports_of_the_same_name_in_two_instances():
    assert problems([PORTS, ported(OTHER_REPO, path=OTHER_FILE)]) == []


@pytest.mark.parametrize("app, tests, fix", [
    pytest.param([PORTS], [], "write FakeRepo under tests/fakes/", id="a read port with no fake"),
    pytest.param([ported(Class(3, "Store", (PROTOCOL,), (Method(4, "get", None),), interface=True))], [FAKE],
                 "annotate what Store.get returns", id="a method with no return annotation"),
    pytest.param([PORTS], [FAKE, in_tests(INTEGRATION_TEST, calls=(Call(5, MOCK),))],
                 "give it a spec, such as Mock(spec=<port>)", id="a mock with no spec"),
    pytest.param([PORTS], [FAKE, in_tests(INTEGRATION_TEST, calls=(Call(5, AUTOSPEC),))],
                 "give it a spec, such as Mock(spec=<port>)", id="an autospec with no spec"),
    pytest.param([PORTS], [FAKE, in_tests(INTEGRATION_TEST, parameter_calls=(ParameterCall(5, "mocker", "Mock"),))],
                 "give it a spec, such as mocker.Mock(spec=<port>)", id="a fixture's mock with no spec"),
    pytest.param([PORTS], [FAKE, in_tests(INTEGRATION_TEST, calls=(Call(5, MOCK, (REPO,)),))],
                 "use its fake FakeRepo", id="a mock of a read port"),
    pytest.param([PORTS], [FAKE, in_tests(INTEGRATION_TEST, parameter_calls=(ParameterCall(5, "mocker", "Mock",
                                                                                           (REPO,)),))],
                 "use its fake FakeRepo", id="a fixture's mock of a read port"),
])
def test_a_violation_names_its_rule_and_says_what_to_do(app, tests, fix):
    assert [(v.rule, v.fix) for v in violations(app, tests, PROFILE, "app", "tests")] == [("stand-ins", fix)]


BRACE_PORT = "modules/docs/application/ports/repo.ts"
PERCENT_PORT = "modules/docs/application/ports/Repo.cls"


@pytest.mark.parametrize("methods, expected", [
    pytest.param((Method(4, "send", "Promise<void>"), Method(5, "close", "void")), [],
                 id="every method returns one of the annotations of no value: fire-only"),
    pytest.param((Method(4, "get", "Promise<Order>"), Method(5, "close", "void")),
                 [f"app/{BRACE_PORT}:3: Store is a read port with no fake (stand-ins)"],
                 id="one method returns something else: read, and its fake is missing"),
])
def test_under_a_typescript_like_language_a_port_s_kind_follows_its_annotations_of_no_value(methods, expected):
    store = Class(3, "Store", (), methods, interface=True)
    assert problems([ported(store, path=BRACE_PORT)], checked=profile(language=BRACE)) == expected


@pytest.mark.parametrize("methods, expected", [
    pytest.param((Method(4, "%OnNew", "Order"), Method(5, "Send", None)), [],
                 id="a method with no annotation gives no value, and a special one is left out"),
    pytest.param((Method(4, "Send", None), Method(5, "Get", "Order")),
                 [f"app/{PERCENT_PORT}:3: Store is a read port with no fake (stand-ins)"],
                 id="an annotated method gives a value: read"),
])
def test_under_an_objectscript_like_language_a_method_with_no_annotation_gives_no_value(methods, expected):
    store = Class(3, "Store", (), methods, interface=True)
    assert problems([ported(store, path=PERCENT_PORT)], checked=profile(language=PERCENT)) == expected


def test_a_class_beside_the_code_in_a_folder_named_like_the_fakes_is_no_fake():
    beside = replace(source("fakes/test_repo.py", classes=(Class(1, "FakeRepo", (), (Method(2, "get", None),
                                                                                   Method(3, "save", None))),)),
                     beside=True)
    assert problems([PORTS], [beside]) == [f"app/{PORT_FILE}:3: Repo is a read port with no fake (stand-ins)"]
    assert weak([PORTS], [beside], PROFILE) == []


BRACE_MOCK = ("vitest", "mock")
BRACE_TEST = "modules/docs/application/services/test_publish.ts"
BRACE_PORTS = ported(READ, path=BRACE_PORT)


def braced(*specs: SpecEntry):
    """PROFILE under the TypeScript-like test-only language, its mocks built by vitest#mock and the fixture vi's mock,
    naming their spec by the entries given."""
    return profile(language=BRACE, stand_ins=StandIns((BRACE_MOCK,), (), specs, (Fixture("vi", ("mock",)),)))


def braced_problems(*calls: Call | ParameterCall, specs: tuple[SpecEntry, ...] = (SpecEntry(type_argument=0),)):
    """The violations of the Brace port and its fake, with a test that makes the calls given."""
    made = in_tests(BRACE_TEST, calls=tuple(c for c in calls if isinstance(c, Call)),
                    parameter_calls=tuple(c for c in calls if isinstance(c, ParameterCall)))
    return [(str(v), v.fix) for v in violations([BRACE_PORTS], [FAKE, made], braced(*specs), "app", "tests")]


@pytest.mark.parametrize("calls, specs, expected", [
    pytest.param((Call(5, BRACE_MOCK, types=(REPO,)),), (SpecEntry(type_argument=0),),
                 [(f"tests/{BRACE_TEST}:5: mock<Repo>() stands in for Repo, a read port (stand-ins)", "use its fake FakeRepo")],
                 id="a read port as the first type argument, written by the language's template"),
    pytest.param((Call(5, BRACE_MOCK),), (SpecEntry(type_argument=0),),
                 [(f"tests/{BRACE_TEST}:5: mock() names nothing it stands in for (stand-ins)",
                   "give it a spec, such as mock<<port>>()")],
                 id="no type argument: the fix writes the first entry by the template"),
    pytest.param((Call(5, BRACE_MOCK, types=(REPO,)),), (SpecEntry(type_argument=1),),
                 [(f"tests/{BRACE_TEST}:5: mock() names nothing it stands in for (stand-ins)",
                   "give it a spec, such as mock<..., <port>>()")],
                 id="a type argument before the place names none"),
    pytest.param((Call(5, BRACE_MOCK, types=(None, REPO)),), (SpecEntry(type_argument=1),),
                 [(f"tests/{BRACE_TEST}:5: mock<..., Repo>() stands in for Repo, a read port (stand-ins)",
                   "use its fake FakeRepo")],
                 id="the type argument at the place is the spec, shown at its place"),
    pytest.param((ParameterCall(5, "vi", "mock", types=(REPO,)),), (SpecEntry(type_argument=0),),
                 [(f"tests/{BRACE_TEST}:5: vi.mock<Repo>() stands in for Repo, a read port (stand-ins)",
                   "use its fake FakeRepo")],
                 id="a fixture's mock is read by its type arguments the same"),
    pytest.param((Call(5, BRACE_MOCK, types=(("app", "modules", "docs", "application", "ports", "repo", "Other"),)),),
                 (SpecEntry(type_argument=0),), [], id="a type argument that is no read port passes"),
])
def test_under_a_typescript_like_language_a_mock_names_its_spec_by_a_type_argument(calls, specs, expected):
    assert braced_problems(*calls, specs=specs) == expected


TWO = profile(fakes=replace(PROFILE.fakes, prefix="InMemory", prefixes=("InMemory", "Fake")))
"""PROFILE, its fakes named by either of two prefixes, InMemory first."""


@pytest.mark.parametrize("tests, found", [
    pytest.param([FAKE], [], id="a fake of the second prefix serves the port"),
    pytest.param([in_tests("fakes/repo.py", classes=(Class(1, "InMemoryRepo", (), (Method(2, "get", None),
                                                                                  Method(3, "save", None))),))], [],
                 id="a fake of the first prefix serves the port"),
    pytest.param([], [f"app/{PORT_FILE}:3: Repo is a read port with no fake (stand-ins)"], id="no fake of either"),
])
def test_a_fake_of_any_prefix_serves_a_read_port(tests, found):
    assert problems([PORTS], tests, TWO) == found


def test_the_fix_of_a_read_port_with_no_fake_writes_the_first_prefix():
    assert [v.fix for v in violations([PORTS], [], TWO, "app", "tests")] == ["write InMemoryRepo under tests/fakes/"]


def test_a_fake_of_any_prefix_short_of_its_port_is_weak():
    short = in_tests("fakes/repo.py", classes=(Class(1, "FakeRepo", (), (Method(2, "get", None),)),))
    assert [item.message for item in weak([PORTS], [short], TWO)] == [
        f"FakeRepo does not define save, which Repo declares (app/{PORT_FILE})"]


STORE = Class(3, "Store", (PROTOCOL,), (Method(4, "get", "int"),), interface=True)
CLOCK_FILE = "modules/docs/application/ports/clock.py"
CLOCK = Class(3, "Clock", (PROTOCOL,), (Method(4, "now", "float"),), interface=True)
EDGES = [ported(STORE), ported(CLOCK, path=CLOCK_FILE)]


def only(*entries: str):
    """PROFILE, `fakes.only` naming the entries given."""
    return profile(fakes=replace(PROFILE.fakes, only=entries))


@pytest.mark.parametrize("checked, expected", [
    pytest.param(PROFILE, [f"app/{PORT_FILE}:3: Store is a read port with no fake (stand-ins)",
                           f"app/{CLOCK_FILE}:3: Clock is a read port with no fake (stand-ins)"],
                 id="without fakes.only every read port needs a fake"),
    pytest.param(only(f"{CLOCK_FILE}:Clock"), [f"app/{CLOCK_FILE}:3: Clock is a read port with no fake (stand-ins)"],
                 id="a read port fakes.only names needs a fake, one it does not name needs none"),
    pytest.param(only(f"{CLOCK_FILE}:Clock", f"{PORT_FILE}:Store"),
                 [f"app/{PORT_FILE}:3: Store is a read port with no fake (stand-ins)",
                  f"app/{CLOCK_FILE}:3: Clock is a read port with no fake (stand-ins)"],
                 id="each read port it names needs a fake"),
    pytest.param(only(), [], id="an empty list: no read port needs a fake"),
])
def test_fakes_only_names_the_read_ports_that_alone_need_a_fake(checked, expected):
    assert problems(EDGES, [], checked) == expected


def test_a_read_port_fakes_only_names_is_served_by_its_fake_and_a_fake_of_a_port_it_does_not_name_is_not_refused():
    clock = in_tests("fakes/clock.py", classes=(Class(1, "FakeClock", (), (Method(2, "now", None),)),))
    store = in_tests("fakes/store.py", classes=(Class(1, "FakeStore", (), (Method(2, "get", None),)),))
    assert problems(EDGES, [clock, store], only(f"{CLOCK_FILE}:Clock")) == []


@pytest.mark.parametrize("entry, expected", [
    pytest.param("modules/docs/application/ports/gone.py:Gone",
                 [("app/modules/docs/application/ports/gone.py: fakes.only lists "
                   "modules/docs/application/ports/gone.py:Gone, but modules/docs/application/ports/gone.py is no "
                   "file of the app (stand-ins)",
                   "drop modules/docs/application/ports/gone.py:Gone from fakes.only, or name the file as it is now")],
                 id="an entry whose file is no file of the app"),
    pytest.param(f"app/{CLOCK_FILE}:Clock",
                 [(f"app/app/{CLOCK_FILE}: fakes.only lists app/{CLOCK_FILE}:Clock, but app/{CLOCK_FILE} is no file "
                   "of the app (stand-ins)", f"write the path relative to the app: {CLOCK_FILE}, not app/{CLOCK_FILE}")],
                 id="an entry that writes the app folder's name is told to write its path below the app"),
    pytest.param(f"{CLOCK_FILE}:Timer",
                 [(f"app/{CLOCK_FILE}: fakes.only lists {CLOCK_FILE}:Timer, but {CLOCK_FILE} defines no port Timer "
                   "in a part the fakes stand in for (stand-ins)",
                   f"drop {CLOCK_FILE}:Timer from fakes.only, or name the port as it is now")],
                 id="an entry whose file defines no port of its name"),
    pytest.param(f"{PORT_FILE}:Notifier",
                 [(f"app/{PORT_FILE}:8: fakes.only lists Notifier, fire-only, not a read port (stand-ins)",
                   f"drop {PORT_FILE}:Notifier from fakes.only: only a read port needs a fake")],
                 id="an entry that names a fire-only port"),
    pytest.param(f"{PORT_FILE}:Empty",
                 [(f"app/{PORT_FILE}:11: fakes.only lists Empty, a port with no methods, not a read port (stand-ins)",
                   f"drop {PORT_FILE}:Empty from fakes.only: only a read port needs a fake")],
                 id="an entry that names a port with no methods"),
    pytest.param(f"{PORT_FILE}:Bare",
                 [], id="an entry that names a port of a method with no return annotation, reported already, is not"),
    pytest.param("modules/docs/domain/clock.py:Clock",
                 [("app/modules/docs/domain/clock.py: fakes.only lists modules/docs/domain/clock.py:Clock, but "
                   "modules/docs/domain/clock.py defines no port Clock in a part the fakes stand in for (stand-ins)",
                   "drop modules/docs/domain/clock.py:Clock from fakes.only, or name the port as it is now")],
                 id="an entry whose interface lies outside the parts the fakes stand in for"),
])
def test_an_entry_of_fakes_only_that_names_no_read_port_is_reported(entry, expected):
    empty = Class(11, "Empty", (PROTOCOL,), (), interface=True)
    bare = Class(12, "Bare", (PROTOCOL,), (Method(13, "get", None),), interface=True)
    app = [*EDGES, ported(FIRE, empty, bare), ported(CLOCK, path="modules/docs/domain/clock.py")]
    clock = in_tests("fakes/clock.py", classes=(Class(1, "FakeClock", (), (Method(2, "now", None),)),))
    found = violations(app, [clock], only(f"{CLOCK_FILE}:Clock", entry), "app", "tests")
    assert [(str(v), v.fix) for v in found if "fakes.only" in v.message] == expected


def test_an_entry_of_fakes_only_that_names_no_read_port_is_reported_without_a_tests_root_too():
    assert problems(EDGES, [], only(f"{CLOCK_FILE}:Clock", f"{CLOCK_FILE}:Timer"), has_tests=False) == [
        f"app/{CLOCK_FILE}: fakes.only lists {CLOCK_FILE}:Timer, but {CLOCK_FILE} defines no port Timer in a part the "
        "fakes stand in for (stand-ins)"]


@pytest.mark.parametrize("checked", [
    pytest.param(only(f"{PORT_FILE}:Repo"), id="named by fakes.only"),
    pytest.param(only(), id="not named by fakes.only"),
])
def test_a_mock_of_a_read_port_is_reported_whether_fakes_only_names_it_or_not(checked):
    test = in_tests(INTEGRATION_TEST, calls=(Call(5, MOCK, keywords=(("spec", REPO),)),))
    assert problems([PORTS], [FAKE, test], checked) == [
        f"tests/{INTEGRATION_TEST}:5: Mock(spec=Repo) stands in for Repo, a read port (stand-ins)"]
