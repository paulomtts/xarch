"""The facts of a run, read once from hand-made parsed files: each file placed once, and what it says by kind, with
the facts derived over the whole app (a construction of a class of the app, a reference to a function of the app);
and, for the rules given, only the kinds they read."""
from dataclasses import replace

import pytest

from tests.modules.rules.builders import BRACE, PERCENT, PROFILE, imp, in_tests, profile, source
from xarch.kernel.placement import Place
from xarch.kernel.source import Import, Unparsable
from xarch.modules.rules.application.logic import facts
from xarch.modules.rules.application.logic.facts import KINDS, facts_of
from xarch.modules.rules.domain.parsed import (
    Call,
    Callback,
    Class,
    Comment,
    Function,
    Method,
    MethodCall,
    SoleCall,
    SourceFile,
    Surface,
    Use,
)
from xarch.modules.rules.domain.rule import EXISTING, MAY_NOT, MUST_BE_REACHED, MUST_REACH, Fact, Match, Rule
from xarch.modules.rules.domain.vocabulary import KINDS as VOCABULARY
from xarch.profile_values.checks import APP, TESTS, Condition, Saying, Scope

DOC = ("app", "modules", "docs", "domain", "doc", "Doc")
MAKE = ("app", "modules", "docs", "domain", "doc", "make")
APP_FILES = [
    source("modules/docs/domain/doc.py", classes=(Class(1, "Doc", named=frozenset({"Repo"})),
                                                  Class(9, "Shown", methods=(Method(10, "__repr__", "str"),))),
           module_functions=("make",), comments=(Comment(3, "# a note"),),
           functions=(Function(4, "make", returns_named=frozenset({"Shown"})),
                      Function(6, "get", owner="Doc", forwards="self.repo.get", sole_call=SoleCall(
                          ("self", "repo", "get"), then=("name",)))),
           callbacks=(Callback(7, "make", "check", annotated=True),), named=frozenset({"Doc", "make"})),
    source("modules/docs/application/services/publish.py", imp(1, "app.modules.docs.domain", "doc"),
           imp(2, "yaml", "load"), imp(3, "", "values", up=0),
           calls=(Call(5, DOC), Call(6, ("yaml", "load")), Call(7, MAKE)),
           uses=(Use(7, MAKE, 2), Use(8, (*MAKE, "cache"), 2)),
           method_calls=(MethodCall(8, "resolve", held=True),)),
    source("scripts/seed.py"),
    SourceFile("app/kernel/broken.py", ("kernel", "broken.py"), (), error=Unparsable(2, "invalid syntax"))]
TEST_FILES = [in_tests("modules/docs/domain/test_doc.py", imp(1, "app.modules.docs.domain", "doc"),
                       imp(2, "", "builders", up=0), imp(3, "tests.fakes", "repo")),
              in_tests("fakes/repo.py")]
FACTS = facts_of(APP_FILES, TEST_FILES, PROFILE, "app", "tests")
DOMAIN, SERVICE, BROKEN, TEST = FACTS.files[0], FACTS.files[1], FACTS.files[3], FACTS.files[4]


def test_each_file_is_placed_once_the_apps_by_its_part_and_the_tier_that_tests_it_and_a_test_by_its_tier():
    assert [(r.file.name, r.place, r.tier, r.mirrors) for r in FACTS.files] == [
        ("app/modules/docs/domain/doc.py", Place("domain", "docs", ("doc",)), "unit", ()),
        ("app/modules/docs/application/services/publish.py", Place("services", "docs", ("publish",)),
         "integration", ()),
        ("app/scripts/seed.py", None, "", ()),
        ("app/kernel/broken.py", Place("kernel", None, ("broken",)), "unit", ()),
        ("tests/modules/docs/domain/test_doc.py", None, "unit", ("domain",)),
        ("tests/fakes/repo.py", None, "", ())]
    assert (TEST.is_test, FACTS.files[5].is_fake, FACTS.test_files) == (
        True, True, frozenset({("modules", "docs", "domain", "test_doc")}))


def test_the_kinds_are_those_of_the_vocabulary_in_its_order():
    assert KINDS == tuple(kind.name for kind in VOCABULARY)


def test_an_import_is_a_fact_as_written_and_one_per_name_it_takes():
    assert [(f.path, f.traits, f.text) for f in SERVICE.facts["import"]] == [
        (("app", "modules", "docs", "domain"), frozenset(), "app.modules.docs.domain"),
        (("yaml",), frozenset(), "yaml"), ((), frozenset({"relative"}), ".")]
    assert [(f.path, f.name) for f in SERVICE.facts["imported-name"]] == [
        (("app", "modules", "docs", "domain", "doc"), "doc"), (("yaml", "load"), "load"), (("values",), "values")]


def test_an_import_into_the_app_leads_to_the_file_it_reaches_and_where_that_sits_or_to_a_package_and_a_name():
    assert [(f.target, f.name, f.at) for f in SERVICE.facts["import-into-app"]] == [
        (("modules", "docs", "domain", "doc"), None, Place("domain", "docs", ("doc",))),
        (("modules", "docs", "application", "services"), "values", Place("services", "docs"))]
    assert [f.target for f in TEST.facts["import-into-app"]] == [("modules", "docs", "domain", "doc")]
    assert [f.target for f in TEST.facts["import-into-tests"]] == [("modules", "docs", "domain"), ("fakes", "repo")]
    assert SERVICE.facts["import-into-tests"] == ()


def test_a_call_of_a_class_of_the_app_is_a_construction_and_a_use_of_one_of_its_functions_a_reference():
    assert SERVICE.facts["construction"] == (Fact("construction", 5, DOC, "Doc", at=Place("domain", "docs", ("doc",))),)
    assert [f.at for f in SERVICE.facts["call"]] == [Place("domain", "docs", ("doc", "Doc")), None,
                                                    Place("domain", "docs", ("doc", "make"))]


ERRORS = ("app", "modules", "docs", "domain", "errors")


def test_a_construction_says_whether_the_class_it_builds_is_an_exception_or_a_record():
    defining = source("modules/docs/domain/errors.py", classes=(Class(1, "Refused", exception=True),
                                                                Class(3, "Found", record=True), Class(5, "Plain")))
    building = source("bootstrap/wiring.py", imp(1, "app.modules.docs.domain", "errors"),
                      calls=tuple(Call(line, (*ERRORS, name)) for line, name in ((2, "Refused"), (3, "Found"),
                                                                                  (4, "Plain"))))
    built = facts_of([defining, building], [], PROFILE, "app").files[1].facts["construction"]
    assert [(fact.name, fact.traits) for fact in built] == [
        ("Refused", frozenset({"exception"})), ("Found", frozenset({"record"})), ("Plain", frozenset())]


def test_a_construction_of_a_class_deriving_from_an_exception_of_another_file_says_it_is_an_exception():
    base = source("kernel/errors.py", classes=(Class(1, "DomainError", exception=True),))
    defining = source("modules/docs/domain/errors.py", imp(1, "app.kernel.errors", "DomainError"),
                      classes=(Class(3, "Refused", (("app", "kernel", "errors", "DomainError"),)),))
    building = source("bootstrap/wiring.py", imp(1, "app.modules.docs.domain", "errors"),
                      calls=(Call(2, (*ERRORS, "Refused")),))
    built = facts_of([base, defining, building], [], PROFILE, "app").files[2].facts["construction"]
    assert [(fact.name, fact.traits) for fact in built] == [("Refused", frozenset({"exception"}))]


REACTIVE = ("ui", "Reactive")


def test_a_class_carries_its_bases_however_far_through_the_classes_the_project_defines():
    """A base is followed through the import that binds it, or to a class of the class's own file, and then through
    that class's bases when the project defines it, in the app or in the tests; a base the reader could not follow is
    its name alone, and one that is no name is none; a class never derives from itself."""
    base = source("kernel/screens.py", imp(1, "ui", "Reactive"),
                  classes=(Class(2, "Screen", (REACTIVE,), base_names=("Reactive",)),
                           Class(3, "Panel", (None,), base_names=("Screen",)),
                           Class(4, "Odd", (None, None), base_names=("Unbound", ""))))
    page = source("modules/docs/domain/page.py", imp(1, "app.kernel.screens", "Panel"),
                  classes=(Class(2, "HomePage", (("app", "kernel", "screens", "Panel"),), base_names=("Panel",)),
                           Class(3, "Loop", (None,), base_names=("Loop",))))
    fake = in_tests("fakes/page.py", imp(1, "app.modules.docs.domain.page", "HomePage"),
                    classes=(Class(2, "FakePage", (("app", "modules", "docs", "domain", "page", "HomePage"),),
                                   base_names=("HomePage",)),
                             Class(3, "FakerPage", (None,), base_names=("FakePage",))))
    files = facts_of([base, page], [fake], PROFILE, "app", "tests").files
    screens, homes, fakes = (read.facts["class"] for read in files)
    panel = ("app", "kernel", "screens", "Panel")
    screen = ("app", "kernel", "screens", "Screen")
    home = ("app", "modules", "docs", "domain", "page", "HomePage")
    assert [(f.name, f.bases) for f in screens] == [("Screen", (REACTIVE,)), ("Panel", (screen, REACTIVE)),
                                                    ("Odd", (("Unbound",),))]
    assert [(f.name, f.bases) for f in homes] == [("HomePage", (panel, screen, REACTIVE)),
                                                  ("Loop", ())]
    assert [(f.name, f.bases) for f in fakes] == [("FakePage", (home, panel, screen, REACTIVE)),
                                                  ("FakerPage", (("tests", "fakes", "page", "FakePage"), home, panel,
                                                                 screen, REACTIVE))]


def test_a_reference_is_a_use_of_a_function_of_the_app_but_the_callee_of_a_call_on_its_line():
    assert SERVICE.facts["function-reference"] == (
        Fact("function-reference", 8, (*MAKE, "cache"), target=("modules", "docs", "domain", "doc", "make"),
             at=Place("domain", "docs", ("doc",))),)


def test_a_use_reads_its_path_and_how_far_its_import_bound_it():
    assert SERVICE.facts["use"] == (Fact("use", 7, MAKE, bound=2), Fact("use", 8, (*MAKE, "cache"), bound=2))


def test_a_method_call_on_what_the_object_holds_says_so():
    assert SERVICE.facts["method-call"] == (Fact("method-call", 8, name="resolve", traits=frozenset({"on-own-object"})),)


def test_a_class_carries_its_name_the_names_it_mentions_and_what_it_is():
    assert DOMAIN.facts["class"] == (
        Fact("class", 1, ("Doc",), "Doc", frozenset({"public"}), names=frozenset({"Repo"})),
        Fact("class", 9, ("Shown",), "Shown", frozenset({"record", "public"})))


def test_a_class_the_reader_says_is_an_immutable_record_carries_it():
    classes = (Class(1, "Frozen", immutable=True), Class(2, "Loose"))
    read = facts_of([source("modules/docs/domain/a.py", classes=classes)], [], PROFILE, "app").files[0]
    assert [fact.traits for fact in read.facts["class"]] == [frozenset({"immutable", "public"}), frozenset({"public"})]


def test_the_trait_record_follows_what_the_reader_says_alone():
    classes = (Class(1, "Said", methods=(Method(2, "size", None),), record=True),
               Class(4, "Unsaid", methods=(Method(5, "__repr__", "str"),)))
    file = SourceFile("app/modules/docs/domain/a.py", ("modules", "docs", "domain", "a.py"), (), classes=classes,
                      functions=(Function(8, "make", returns_named=frozenset({"Unsaid"})),))
    read = facts_of([file], [], PROFILE, "app").files[0]
    assert [fact.traits for fact in read.facts["class"]] == [frozenset({"record", "public"}), frozenset({"public"})]


def test_under_brace_a_class_the_reader_says_is_a_record_is_one_with_no_method_list_and_no_function_naming_it():
    file = source("modules/docs/domain/point.ts", classes=(Class(1, "Point", record=True), Class(2, "Shape")),
                  language=BRACE)
    read = facts_of([file], [], profile(language=BRACE), "app").files[0]
    assert [fact.traits for fact in read.facts["class"]] == [frozenset({"record", "public"}), frozenset({"public"})]


def test_under_percent_a_class_of_special_methods_a_top_level_function_returns_is_no_record_unless_the_reader_says():
    file = source("modules/docs/domain/point.cls", classes=(Class(1, "Point", methods=(Method(2, "%OnNew", None),)),),
                  functions=(Function(4, "Make", returns_named=frozenset({"Point"})),), language=PERCENT)
    read = facts_of([file], [], profile(language=PERCENT), "app").files[0]
    assert [fact.traits for fact in read.facts["class"]] == [frozenset({"public"})]


def test_a_file_built_under_python_has_its_records_read_as_python_s_reader_would_and_one_given_stays_one():
    file = source("modules/docs/domain/a.py", classes=(Class(1, "Shown", methods=(Method(2, "__repr__", "str"),)),
                                                       Class(4, "Loose"),
                                                       Class(5, "Given", methods=(Method(6, "size", None),), record=True)),
                  functions=(Function(8, "make", returns_named=frozenset({"Shown"})),
                             Function(9, "build", owner="Given", returns_named=frozenset({"Loose"}))))
    assert [c.record for c in file.classes] == [True, False, True]


def test_a_file_built_under_another_language_keeps_its_records_as_given():
    file = source("modules/docs/domain/a.ts", classes=(Class(1, "Shown"), Class(2, "Given", record=True)),
                  functions=(Function(8, "make", returns_named=frozenset({"Shown"})),), language=BRACE)
    assert [c.record for c in file.classes] == [False, True]


def test_a_function_says_whether_it_is_at_the_top_level_or_a_method_that_forwards():
    assert DOMAIN.facts["function"] == (
        Fact("function", 4, ("make",), "make", frozenset({"top-level", "public"})),
        Fact("function", 6, ("Doc", "get"), "get", frozenset({"forwards", "public"}), target=("name",),
             text="self.repo.get"))


def test_a_callback_a_comment_the_names_of_a_file_and_the_file_as_a_whole_are_facts():
    assert DOMAIN.facts["callback"] == (Fact("callback", 7, ("make",), "check", frozenset({"annotated-callable"}),
                                             function="make"),)
    assert DOMAIN.facts["comment"] == (Fact("comment", 3, text="# a note"),)
    assert DOMAIN.facts["names-mentioned"] == (Fact("names-mentioned", 0, names=frozenset({"Doc", "make"})),)
    assert DOMAIN.facts["file"] == (Fact("file", 0, traits=frozenset({"no-statements"})),)


def test_a_comment_carries_the_marker_it_opens_with_as_its_name():
    read = facts_of([source("modules/docs/domain/a.py", comments=(Comment(2, "// a note", marker="//"),))], [],
                    PROFILE, "app").files[0]
    assert read.facts["comment"] == (Fact("comment", 2, name="//", text="// a note"),)


def test_a_doc_comment_carries_the_doc_trait():
    read = facts_of([source("modules/docs/domain/a.py", comments=(Comment(2, "/** a doc */", marker="/**", doc=True),))],
                    [], PROFILE, "app").files[0]
    assert read.facts["comment"] == (Fact("comment", 2, name="/**", traits=frozenset({"doc"}), text="/** a doc */"),)


def test_a_file_that_does_not_parse_says_only_its_error():
    assert BROKEN.facts["syntax-error"] == (Fact("syntax-error", 2, text="invalid syntax"),)
    assert {kind for kind, found in BROKEN.facts.items() if found} == {"syntax-error"}


def _rule(**changes) -> Rule:
    fields = {"id": "names", "scope": Scope(APP, "services"), "facts": ("import",), "quantifier": MAY_NOT,
              "targets": EXISTING, "sayings": (Saying("{line}", "x"),)} | changes
    return Rule(**fields)


@pytest.mark.parametrize("rule, kinds", [
    pytest.param(_rule(), {"modules/docs/application/services/publish.py": {"import"}},
                 id="a rule reads its kinds in the files of its scope alone"),
    pytest.param(_rule(scope=Scope(APP, "services"), facts=("import",), quantifier=MUST_REACH,
                       targets=(Match("outside"),), links=("import-into-app",)),
                 {"modules/docs/domain/doc.py": {"import", "import-into-app"}, "scripts/seed.py": {"import", "import-into-app"},
                  "kernel/broken.py": {"import", "import-into-app"},
                  "modules/docs/application/services/publish.py": {"import", "import-into-app", "file"}},
                 id="a rule a file must reach reads its kinds and links on its side, and the file of its scope"),
    pytest.param(_rule(scope=Scope(APP, "domain"), facts=("class",), quantifier=MUST_BE_REACHED, links=("names-mentioned",),
                       roots=Scope(TESTS, where=(Condition("test"),)), spread=("class",),
                       sayings=(Saying("{name}", "x"),)),
                 {"modules/docs/domain/doc.py": {"class", "names-mentioned"}, "modules/docs/domain/test_doc.py": {"names-mentioned"}},
                 id="a rule a fact must be reached by reads its kinds, its links and spread, and the links of its roots"),
])
def test_for_the_rules_given_a_file_holds_only_the_kinds_they_read(rule, kinds):
    facts = facts_of(APP_FILES, TEST_FILES, PROFILE, "app", "tests", (rule,))
    assert {"/".join(r.file.path): set(r.facts) for r in facts.files if r.facts} == kinds


def test_a_class_a_function_and_a_name_an_import_takes_carry_public_exactly_when_the_reader_says_so():
    file = source("modules/docs/domain/a.ts", imp(1, "app.kernel.ids", "shown", "hidden", withheld=("hidden",),
                                                  language=BRACE), imp(2, "app.kernel.ids", language=BRACE),
                  classes=(Class(3, "Kept", public=False), Class(4, "_Shown")),
                  functions=(Function(5, "kept", public=False), Function(6, "_shown"),
                             Function(7, "m", owner="Kept", public=False)), language=BRACE)
    read = facts_of([file], [], replace(PROFILE, language=BRACE), "app").files[0]
    assert [(f.name, "public" in f.traits) for f in read.facts["class"]] == [("Kept", False), ("_Shown", True)]
    assert [(f.name, "public" in f.traits) for f in read.facts["function"]] == [
        ("kept", False), ("_shown", True), ("m", False)]
    assert [(f.name, "public" in f.traits) for f in read.facts["imported-name"]] == [
        ("shown", True), ("hidden", False), (None, False)]


def test_a_file_names_a_declaration_it_imports_by_the_name_its_own_file_exports_it_under():
    ids = source("kernel/ids.ts", functions=(Function(1, "make"),), exported=(("default", "make"),), language=BRACE)
    user = source("modules/docs/domain/a.ts", imp(1, "app.kernel.ids", "default", language=BRACE),
                  named=frozenset({"one"}), language=BRACE)
    other = source("modules/docs/domain/b.ts", imp(1, "app.kernel.other", "default", language=BRACE), language=BRACE)
    files = facts_of([ids, user, other], [], replace(PROFILE, language=BRACE), "app").files
    assert [f.facts["names-mentioned"][0].names for f in files] == [frozenset(), frozenset({"one", "make"}), frozenset()]


def star(line: int, module: str, withheld: frozenset[str] = frozenset()) -> Import:
    """`export * from "./<module>"`, as a reader of a language that writes one hands it over, withholding the names
    given."""
    return Import(line, (module,), ("*",), True, 0, written=f"./{module}", every=True, withheld=withheld)


def relaying(path: str, *imports: Import) -> SourceFile:
    """A file of the app at path that passes on what its imports take."""
    return source(path, *imports, language=BRACE)


@pytest.mark.parametrize("barrel, imported, mentioned", [
    pytest.param(relaying("kernel/all.ts", star(1, "a")), "all.b", {"one", "make"},
                 id="a file that is no package file passing every name on"),
    pytest.param(relaying("kernel/all.ts", Import(1, ("a",), ("b",), True, 0, written="./a")), "all.b", {"one", "make"},
                 id="a file that is no package file passing the name on by name"),
    pytest.param(relaying("kernel/all.ts", Import(1, ("a",), ("b",), True, 0, written="./a", aliases=(("b", "c"),))),
                 "all.c", {"one", "make"}, id="a file that is no package file passing the name on under another"),
    pytest.param(relaying("kernel/index.ts", star(1, "a", frozenset({"b"}))), "b", {"one"},
                 id="a name an import of every name withholds is not passed on"),
    pytest.param(relaying("kernel/all.ts", star(1, "a", frozenset({"b"}))), "all.b", {"one"},
                 id="nor by a file that is no package file"),
    pytest.param(replace(relaying("kernel/all.ts", star(1, "a")), surface=(Surface("b", True, False),)), "all.b",
                 {"one", "b"}, id="a declaration of the file that passes every name on shadows the name it declares"),
    pytest.param(replace(relaying("kernel/all.ts", star(1, "a")), surface=(Surface("b", False, False),)), "all.b",
                 {"one", "make"}, id="one it does not export does not"),
    pytest.param(replace(relaying("kernel/all.ts", star(1, "a")), surface=(Surface("b", True, False),),
                         exported=(("c", "b"),)), "all.b", {"one", "make"},
                 id="nor one it exports only under another name"),
])
def test_a_file_names_a_declaration_it_imports_by_its_exported_name_through_any_file_that_passes_it_on(
        barrel, imported, mentioned):
    ids = source("kernel/a.ts", functions=(Function(1, "make"),), exported=(("b", "make"),), language=BRACE)
    module, _, name = f"app.kernel.{imported}".rpartition(".")
    user = source("modules/docs/domain/u.ts", imp(1, module, name, language=BRACE), named=frozenset({"one"}),
                  language=BRACE)
    files = facts_of([ids, barrel, user], [], replace(PROFILE, language=BRACE), "app").files
    assert files[-1].facts["names-mentioned"][0].names == frozenset(mentioned)


def test_an_import_to_definition_stops_at_a_file_that_is_no_package_file_as_it_did():
    ids = source("kernel/a.ts", functions=(Function(1, "make"),), exported=(("b", "make"),), language=BRACE)
    barrel = relaying("kernel/all.ts", Import(1, ("a",), ("b",), True, 0, written="./a"))
    user = source("modules/docs/domain/u.ts", imp(1, "app.kernel.all", "b", language=BRACE), language=BRACE)
    files = facts_of([ids, barrel, user], [], replace(PROFILE, language=BRACE), "app").files
    assert [(f.target, f.name) for f in files[-1].facts["import-to-definition"]] == [(("kernel", "all"), "b")]


@pytest.mark.parametrize("defining, barrels", [
    pytest.param("kernel/a.ts", {"kernel/index.ts": ("a",)}, id="a barrel"),
    pytest.param("kernel/sub/a.ts", {"kernel/index.ts": ("sub",), "kernel/sub/index.ts": ("a",)},
                 id="a barrel of a barrel"),
])
def test_a_file_names_a_declaration_it_imports_by_its_exported_name_through_a_barrel_that_passes_on_every_name(
        defining, barrels):
    ids = source(defining, functions=(Function(1, "make"),), exported=(("b", "make"),), language=BRACE)
    passing = [source(path, *(star(n, module) for n, module in enumerate(modules, 1)), language=BRACE)
               for path, modules in barrels.items()]
    user = source("modules/docs/domain/u.ts", imp(1, "app.kernel", "b", language=BRACE), named=frozenset({"one"}),
                  language=BRACE)
    files = facts_of([ids, *passing, user], [], replace(PROFILE, language=BRACE), "app").files
    assert files[-1].facts["names-mentioned"][0].names == frozenset({"one", "make"})


def test_with_no_file_exporting_a_declaration_under_another_name_no_import_is_followed_for_the_names_mentioned(
        monkeypatch):
    def unread(*_):
        raise AssertionError("an import was followed")

    monkeypatch.setattr(facts, "_exported", unread)
    user = source("modules/docs/domain/a.py", imp(1, "app.kernel.ids", "make"), named=frozenset({"make"}))
    files = facts_of([source("kernel/ids.py", functions=(Function(1, "make"),)), user], [], PROFILE, "app").files
    assert [f.facts["names-mentioned"][0].names for f in files] == [frozenset(), frozenset({"make"})]


def near(path: str, *imports, **fields):
    """A test beside the code, at path below the app root, shown as app/<path>."""
    return replace(source(path, *imports, **fields), beside=True)


DOC_FILE = source("modules/docs/domain/doc.py")


def test_a_test_beside_the_code_is_a_placed_test_and_no_file_of_the_app():
    beside = near("modules/docs/domain/test_doc.py", imp(1, "app.modules.docs.domain", "doc"),
                  functions=(Function(3, "test_doc"),))
    built = facts_of([DOC_FILE], [beside], PROFILE, "app", "tests")
    read = next(r for r in built.files if r.file is beside)
    assert (read.in_tests, read.is_test, read.is_fake, read.tier, read.mirrors, read.place, read.instance, read.own) == (
        True, True, False, "unit", ("domain",), None, "docs", ("modules", "docs"))
    steps = ("modules", "docs", "domain", "test_doc")
    assert steps not in built.known and steps in built.known_tests and steps in built.beside
    assert steps in built.test_files and steps not in built.tested_by
    assert [f.target for f in read.facts["import-into-app"]] == [("modules", "docs", "domain", "doc")]
    assert [r.file for r in built.files if not r.in_tests] == [DOC_FILE]


def test_a_test_beside_the_code_importing_another_reads_it_as_test_code():
    other = near("modules/docs/domain/test_other.py", functions=(Function(1, "test_other"),))
    first = near("modules/docs/domain/test_doc.py", imp(1, "app.modules.docs.domain.test_other", "test_other"),
                 imp(2, "app.modules.docs.domain", "doc"))
    built = facts_of([DOC_FILE], [first, other], PROFILE, "app", "tests")
    read = next(r for r in built.files if r.file is first)
    assert [f.target for f in read.facts["import-into-tests"]] == [("modules", "docs", "domain", "test_other")]
    assert [f.target for f in read.facts["import-into-app"]] == [("modules", "docs", "domain", "doc")]


def test_a_test_below_the_tests_root_importing_a_test_beside_the_code_reads_it_as_test_code():
    other = near("modules/docs/domain/test_other.py", functions=(Function(1, "test_other"),))
    mirrored = source("architecture/test_rules.py", imp(1, "app.modules.docs.domain", "test_other"), root="tests")
    built = facts_of([DOC_FILE], [mirrored, other], PROFILE, "app", "tests")
    read = next(r for r in built.files if r.file is mirrored)
    assert [f.target for f in read.facts["import-into-tests"]] == [("modules", "docs", "domain", "test_other")]
    assert read.facts["import-into-app"] == ()


def test_a_test_beside_the_code_importing_the_fakes_below_the_tests_root_reads_them_as_test_code():
    beside = near("modules/docs/domain/test_doc.py", imp(1, "tests.fakes.repo", "FakeRepo"),
                  imp(2, "app.modules.docs.domain", "doc"))
    built = facts_of([DOC_FILE], [beside], PROFILE, "app", "tests")
    read = next(r for r in built.files if r.file is beside)
    assert [f.target for f in read.facts["import-into-tests"]] == [("fakes", "repo")]
    assert [f.target for f in read.facts["import-into-app"]] == [("modules", "docs", "domain", "doc")]


def test_a_test_beside_the_code_reaches_the_app_by_a_relative_import_read_from_its_own_package():
    beside = near("modules/docs/domain/test_doc.py", imp(1, "", "doc", up=0), imp(2, "", "test_other", up=0))
    other = near("modules/docs/domain/test_other.py", functions=(Function(1, "test_other"),))
    built = facts_of([DOC_FILE], [beside, other], PROFILE, "app", "tests")
    read = next(r for r in built.files if r.file is beside)
    assert [f.target for f in read.facts["import-into-app"]] == [("modules", "docs", "domain", "doc")]
    assert [f.target for f in read.facts["import-into-tests"]] == [("modules", "docs", "domain", "test_other")]


def test_a_declaration_with_no_name_of_its_own_is_named_only_by_an_import_that_resolves_to_it():
    anon = source("kernel/anon.ts", exported=(("default", "default"),), language=BRACE)
    other = source("kernel/h.ts", exported=(("default", "default"),), language=BRACE)
    user = source("modules/docs/domain/u.ts", imp(1, "app.kernel.anon", "default", language=BRACE),
                  named=frozenset({"one", "default"}), language=BRACE)
    files = facts_of([anon, other, user], [], replace(PROFILE, language=BRACE), "app").files
    assert files[-1].facts["names-mentioned"][0].names == frozenset({"one", "default", "kernel/anon:default"})


@pytest.mark.parametrize("barrel, imported, mentioned", [
    pytest.param(relaying("kernel/index.ts", Import(1, ("p5",), ("S5",), True, 0, written="./p5",
                                                   aliases=(("S5", "DEFAULT5"),))),
                 "DEFAULT5", {"one", "S5"}, id="a name passed on under another reaches the declaration of its file"),
    pytest.param(replace(relaying("kernel/index.ts", Import(1, ("p5",), ("S5",), True, 0, written="./p5",
                                                           aliases=(("S5", "m5"),))), exported=(("build5", "m5"),)),
                 "build5", {"one", "S5"}, id="an imported name exported under another"),
])
def test_a_name_passed_on_under_another_is_followed_to_the_declaration_it_names(barrel, imported, mentioned):
    p5 = source("kernel/p5.ts", exported=(("other", "x"),), surface=(Surface("S5", True, False),), language=BRACE)
    user = source("modules/docs/domain/u.ts", imp(1, "app.kernel", imported, language=BRACE), named=frozenset({"one"}),
                  language=BRACE)
    files = facts_of([p5, barrel, user], [], replace(PROFILE, language=BRACE), "app").files
    assert files[-1].facts["names-mentioned"][0].names == frozenset(mentioned)


def test_a_declaration_its_file_exports_only_under_another_name_is_reached_by_that_name_through_a_barrel():
    ids = source("kernel/a.ts", exported=(("b", "a"),), surface=(Surface("a", True, False),), language=BRACE)
    barrel = relaying("kernel/index.ts", Import(1, ("a",), ("b",), True, 0, written="./a", aliases=(("b", "c"),)))
    user = source("modules/docs/domain/u.ts", imp(1, "app.kernel", "c", language=BRACE), language=BRACE)
    files = facts_of([ids, barrel, user], [], replace(PROFILE, language=BRACE), "app").files
    assert files[-1].facts["names-mentioned"][0].names == frozenset({"a"})


PAGE = source("kernel/page.ts", exported=(("default", "default"),), language=BRACE)
"""A file whose default export has no name of its own."""


@pytest.mark.parametrize("files, imported, mentioned", [
    pytest.param([PAGE], imp(1, "app.kernel.page", language=BRACE), {"kernel/page:default"},
                 id="a file taken whole uses its default with no name of its own"),
    pytest.param([source("kernel/plain.ts", exported=(("b", "a"),), language=BRACE)],
                 imp(1, "app.kernel.plain", language=BRACE), set(), id="a file with no such default gives nothing"),
    pytest.param([PAGE, source("kernel/index.ts", imp(1, "app.kernel.page", language=BRACE), language=BRACE)],
                 imp(1, "app.kernel", "ns", language=BRACE), {"kernel/page:default"},
                 id="through a file that takes it whole, by any import of that file"),
    pytest.param([PAGE, source("kernel/index.ts", imp(1, "app.kernel.mid", language=BRACE), language=BRACE),
                  source("kernel/mid.ts", imp(1, "app.kernel.page", language=BRACE), language=BRACE)],
                 imp(1, "app.kernel", language=BRACE), {"kernel/page:default"}, id="however far"),
])
def test_a_file_taken_whole_uses_its_default_with_no_name_of_its_own(files, imported, mentioned):
    user = source("modules/docs/domain/u.ts", imported, language=BRACE)
    found = facts_of([*files, user], [], replace(PROFILE, language=BRACE), "app").files
    assert found[-1].facts["names-mentioned"][0].names == frozenset(mentioned)
