"""What the keys a profile sets need of its language's reader: a key whose check reads a fact the language does not
supply is refused, naming the key, the fact and what to do; one that reads a fact supplied partly loads, and is kept
as approximate with the reader's note. A hand-made language, Toy, grades only some facts."""
from dataclasses import replace

import pytest

from tests.modules.spec.languages import PYTHON
from tests.modules.spec.profiles import PYTEST_TABLE, covered, layered, parsed, part_of, problems
from xarch.modules.spec.application.logic.language_file import PARTIAL
from xarch.modules.spec.application.logic.profile_needs import refused, short
from xarch.modules.spec.domain.key_table import KEYS, SLOTS
from xarch.modules.spec.domain.profile_keys import PROFILE, Key
from xarch.profile_values.capabilities import EXACT, FACTS, Shortfall, Supply

TOY = replace(PYTHON, name="toy", checked=replace(
    PYTHON.checked, title="Toy",
    supplies=(Supply("file", EXACT), Supply("import", EXACT), Supply("import.relative", EXACT),
              Supply("import.standard", EXACT), Supply("class", PARTIAL, "a class defined in a branch is not read"),
              Supply("public", EXACT), Supply("test.function", EXACT))))
LANGUAGES = {"toy": TOY}
FLAT = replace(PYTHON, name="flat", checked=replace(
    PYTHON.checked, title="Flat", package_files=(),
    supplies=tuple(Supply(fact, EXACT) for fact in FACTS if fact != "file.package")))
"""A language whose reader supplies every fact but file.package: it has no package file."""
FLATS = {"flat": FLAT}
FAKES = {"folder": "fakes", "for": ["store"], "prefix": "Fake"}
PARTLY = replace(PYTHON, checked=replace(PYTHON.checked, supplies=tuple(Supply(f, PARTIAL, "partly") for f in FACTS)))
"""Python, its reader supplying every fact only partly: every key the walk finds gives one shortfall per fact."""
OUTER, INNER, ROWS, ITEMS, CELLS = "outer", "outer.inner", "rows[]", "items.<item>", "items.<item>.cells[]"
NESTED = (
    Key(PROFILE, "outer", opens=OUTER), Key(PROFILE, "rows", opens=ROWS), Key(PROFILE, "items", opens=ITEMS),
    Key(PROFILE, "flat", needs=("use",)),
    Key(OUTER, "inner", opens=INNER), Key(OUTER, "own", needs=("call",)),
    Key(INNER, "deep", needs=("call",)),
    Key(ROWS, "form", needs=("call",)),
    Key(ITEMS, "cells", opens=CELLS),
    Key(CELLS, "kind", needs=("use",)),
)
"""A key table of the tests' own, its scopes named by their addresses (none is in SCOPES): a mapping in a mapping, a
list, and a list in each entry of a map of names. Toy supplies neither call nor use."""
RANKED = tuple(replace(key, needs=("use",)) if key.address == "rows" else key for key in NESTED)
"""NESTED, its key rows needing use itself."""


BRANCH = "a class defined in a branch is not read"
CLASSY = {"toy": replace(TOY, checked=replace(TOY.checked, supplies=(
    *TOY.checked.supplies, *(Supply(fact, EXACT) for fact in ("function", "function.top_level", "class.exception",
                                                               "class.record")))))}
"""Toy, its reader also supplying what holds reads but the class, which it supplies partly."""


def services(**keys) -> dict:
    document = layered(language="toy")
    part_of(document, "service").update(keys)
    return document


def tiered(**keys) -> dict:
    """layered() in toy, with one tier, unit, that tests every part, its keys the ones given."""
    document = layered(language="toy", testing={"files": ["test_*.py"], "declared": [{"function": "test_*"}]}, tiers={"unit": keys})
    for name in ("api", "service", "store", "shared"):
        part_of(document, name)["tests"] = "unit"
    return document


def refusal(address: str, fact: str) -> str:
    return (f"layered.yaml: {address}: its check reads {fact} ({FACTS[fact]}), which the language toy does not "
            f"supply: drop {address}, or check the app with a language whose reader supplies {fact}")


def walked(document: dict, keys: tuple[Key, ...] = NESTED) -> list[str]:
    """The address of each shortfall of the document under the table in Toy, in the order found; each is refused (no
    note), as Toy supplies neither call nor use."""
    found = short(document, {}, TOY, keys=keys)
    assert all(item.note is None for item in found)
    return [item.address for item in found]


def everywhere() -> tuple[dict, dict]:
    """A profile setting keys that need facts in every scope, its testing written as the name of a preset, and the
    presets."""
    document = covered(guards={"dead-code": {"untested": True, "tests_only": True, "known": ["shared/wiring.py:build"],
                                             "entry_points": ["shared/hooks.py:stop"]},
                               "no-comments": {}, "no-twins": {"translated": ["api"]}},
                       reserved={"json": "only io"})
    part_of(document, "service")["holds"] = {"classes": {}}
    document["tiers"]["unit"]["imports"] = {"must": ["parts.service"]}
    part_of(document, "service")["uses"] = {"never": "pure"}
    document["tiers"]["unit"]["uses"] = {"apply_never": True}
    return document | {"testing": "pytest"}, {"pytest": document["testing"]}


def test_a_key_whose_check_reads_a_fact_the_language_does_not_supply_is_refused_naming_key_fact_and_what_to_do():
    assert problems(layered(language="toy", guards={"no-callbacks": {"parts": ["service"]}}), languages=LANGUAGES) == [
        "layered.yaml: guards.no-callbacks: its check reads callback (each call of a function's own parameter, "
        "whether it is the receiver and whether it is annotated as a callable), which the language toy does not "
        "supply: drop guards.no-callbacks, or check the app with a language whose reader supplies callback"]


def test_a_profile_without_the_guard_no_callbacks_needs_no_callback():
    assert parsed(layered(language="toy"), languages=LANGUAGES).approximate == ()


def test_callback_is_needed_by_the_guard_no_callbacks_alone():
    assert [key.address for key in KEYS if "callback" in key.needs] == ["guards.no-callbacks"]


def test_a_key_set_to_false_configures_no_check_and_needs_nothing():
    assert parsed(services(holds={"classes": {"immutable": False}}), languages=CLASSY).approximate == (
        Shortfall("parts.service.holds", "class", BRANCH), Shortfall("parts.service.holds.classes", "class", BRANCH))


def test_a_key_whose_check_reads_a_fact_supplied_partly_loads_and_is_kept_as_approximate():
    assert parsed(services(holds={"classes": {"names": "*Service"}}), languages=CLASSY).approximate == (
        Shortfall("parts.service.holds", "class", BRANCH), Shortfall("parts.service.holds.classes", "class", BRANCH),
        Shortfall("parts.service.holds.classes.names", "class", BRANCH))


def test_a_key_whose_facts_are_all_supplied_exactly_is_neither_refused_nor_approximate():
    assert parsed(services(imports={"may": ["module.store", "parts.shared"], "libraries": ["sqlmodel"]}),
                  languages=LANGUAGES).approximate == ()


def test_a_language_whose_data_file_says_nothing_of_its_reader_holds_no_key_to_it():
    silent = replace(TOY, checked=replace(TOY.checked, supplies=None))
    assert parsed(layered(language="toy", guards={"no-callbacks": {"parts": ["service"]}}),
                  languages={"toy": silent}).approximate == ()


def test_python_supplies_every_fact_a_bundled_check_reads_but_the_tables_and_the_tests_of_a_call_and_its_type_arguments():
    assert {supply.fact: supply.grade for supply in PYTHON.checked.supplies} == {
        fact: EXACT for fact in FACTS if fact not in ("function.tables.call", "test.call", "call.type_arguments")}


def test_the_keys_a_profile_sets_are_found_in_every_scope_and_through_a_testing_preset_each_once():
    document, presets = everywhere()
    found = short(document, presets, PARTLY)
    configured = [("testing.declared.0.function", "testing.declared[].function"),
                  ("testing.skips", "testing.skips"), ("testing.tables.0.decorator", "testing.tables[].decorator"),
                  ("testing.tables.0.id.keyword", "testing.tables[].id.keyword"), ("testing.mocks", "testing.mocks"),
                  ("testing.mocks.specs.0.keyword", "testing.mocks.specs[].keyword"),
                  ("testing.mocks.specs.1.keyword", "testing.mocks.specs[].keyword"),
                  ("parts.api.imports.may", "parts.<part>.imports.may"),
                  ("parts.service.imports.may", "parts.<part>.imports.may"), ("parts.service.holds", "parts.<part>.holds"),
                  ("parts.service.holds.classes", "parts.<part>.holds.classes"),
                  ("parts.service.uses.never", "parts.<part>.uses.never"),
                  ("parts.store.imports.may", "parts.<part>.imports.may"),
                  ("parts.store.imports.libraries", "parts.<part>.imports.libraries"), ("reserved", "reserved"), ("tiers", "tiers"),
                  ("tiers.unit.uses.apply_never", "tiers.<tier>.uses.apply_never"),
                  ("tiers.unit.imports.must", "tiers.<tier>.imports.must"),
                  ("guards.no-comments", "guards.no-comments"), ("guards.no-twins", "guards.no-twins"),
                  ("guards.no-twins.translated", "guards.no-twins.translated"), ("guards.dead-code", "guards.dead-code"),
                  ("guards.dead-code.untested", "guards.dead-code.untested"),
                  ("guards.dead-code.tests_only", "guards.dead-code.tests_only"),
                  ("guards.dead-code.known", "guards.dead-code.known"),
                  ("guards.dead-code.entry_points", "guards.dead-code.entry_points")]
    needs = {key.address: key.needs for key in KEYS}
    assert found == [Shortfall(address, fact, "partly") for address, key in configured for fact in needs[key]]


def test_the_table_walked_is_every_key_of_the_format_unless_another_is_given():
    document, presets = everywhere()
    assert short(document, presets, PARTLY) == short(document, presets, PARTLY, keys=(*KEYS, *SLOTS))


@pytest.mark.parametrize("key", [key for key in KEYS if key.needs], ids=lambda key: key.address)
def test_a_key_needs_only_facts_of_the_vocabulary_of_facts(key):
    assert set(key.needs) <= set(FACTS)


def test_a_part_s_never_list_under_uses_needs_the_facts_its_check_reads():
    document = services(uses={"never": "pure"})
    document["never"] = {"pure": ["socket"]}
    assert problems(document, languages=LANGUAGES) == [refusal("parts.service.uses.never", "use"),
                                                       refusal("parts.service.uses.never", "method_call"),
                                                       refusal("parts.service.uses.never", "import.resolved")]


def test_a_tier_that_applies_the_never_lists_needs_the_facts_their_check_reads():
    assert problems(tiered(uses={"apply_never": True}), languages=LANGUAGES) == [
        refusal("tiers.unit.uses.apply_never", "use"), refusal("tiers.unit.uses.apply_never", "method_call"),
        refusal("tiers.unit.uses.apply_never", "import.resolved")]


def test_a_tier_s_imports_need_what_the_old_tier_keys_needed_at_their_new_addresses():
    document = tiered(imports={"must": ["parts.service"], "types_only": ["parts.store"]})
    assert [(item.address, item.fact) for item in short(document, {}, TOY)] == [
        ("tiers.unit.imports.must", "function.statements"),
        *(("tiers.unit.imports.types_only", fact) for fact in ("call", "use", "module_functions", "import.resolved"))]


def test_a_tier_s_imports_that_is_no_map_needs_nothing():
    assert short(tiered(imports=["store"]), {}, TOY) == []


def test_apply_never_false_configures_nothing():
    assert parsed(tiered(uses={"apply_never": False}), languages=LANGUAGES).approximate == ()


@pytest.mark.parametrize("uses", [pytest.param("pure", id="a string"), pytest.param([{"never": "pure"}], id="a list")])
def test_a_uses_that_is_no_mapping_configures_nothing_in_any_language(uses):
    document = services(uses=uses)
    assert short(document, {}, TOY) == []


def test_a_key_three_scopes_down_is_held_to_its_facts_at_its_full_address():
    assert short({"outer": {"inner": {"deep": "x"}}}, {}, TOY, keys=NESTED) == [
        Shortfall("outer.inner.deep", "call", None)]


def test_each_entry_of_a_list_is_held_to_its_facts_addressed_by_its_index_from_0():
    assert walked({"rows": [{"form": "a"}, {"form": "b"}]}) == ["rows.0.form", "rows.1.form"]


def test_the_index_of_a_list_entry_counts_every_entry_not_only_the_mappings():
    assert walked({"rows": ["x", {"form": "a"}]}) == ["rows.1.form"]


def test_a_list_inside_an_entry_of_a_map_of_names_is_addressed_by_the_entry_s_name_and_the_index():
    assert short({"items": {"a": {"cells": [{"kind": "k"}]}}}, {}, TOY, keys=NESTED) == [
        Shortfall("items.a.cells.0.kind", "use", None)]


def test_the_walk_is_depth_first_and_takes_a_scope_s_keys_in_the_order_of_the_table():
    assert walked({"flat": 1, "outer": {"own": 1, "inner": {"deep": 1}}}) == ["outer.inner.deep", "outer.own", "flat"]


@pytest.mark.parametrize("document", [
    pytest.param({"outer": {"inner": {"deep": False}}}, id="a nested key set to false"),
    pytest.param({"outer": {"inner": {"deep": None}}}, id="a nested key set to null"),
    pytest.param({"outer": False}, id="an opening key set to false"),
    pytest.param({"outer": None}, id="an opening key set to null"),
    pytest.param({"rows": ["x"]}, id="a list entry that is no mapping"),
    pytest.param({"rows": [["x", {"form": "a"}]]}, id="a list entry that is a list"),
    pytest.param({"rows": {"form": "a"}}, id="a list scope written as a mapping"),
    pytest.param({"outer": [{"own": 1}]}, id="a mapping scope written as a list"),
    pytest.param({"items": {"a": "x"}}, id="an entry of a map of names that is no mapping"),
    pytest.param({"items": [{"cells": [{"kind": "k"}]}]}, id="a map of names written as a list"),
    pytest.param({"outer": {"stray": 1}}, id="a key the table does not list"),
])
def test_what_configures_nothing_is_held_to_no_fact(document):
    assert walked(document) == []


@pytest.mark.parametrize("value", [pytest.param(0, id="zero"), pytest.param("", id="an empty string"),
                                   pytest.param([], id="an empty list"), pytest.param({}, id="an empty mapping")])
def test_any_value_but_false_and_null_configures_a_key(value):
    assert walked({"outer": {"own": value}}) == ["outer.own"]


def test_a_key_that_needs_facts_is_held_to_them_whatever_the_shape_of_its_value():
    assert walked({"rows": "x"}, RANKED) == ["rows"]
    assert walked({"rows": [{"form": "a"}]}, RANKED) == ["rows", "rows.0.form"]


def test_an_entry_named_by_no_string_is_addressed_by_its_name_as_text():
    assert walked({"items": {7: {"cells": [{"kind": "k"}]}, False: {"cells": [{"kind": "k"}]}}}) == [
        "items.7.cells.0.kind", "items.False.cells.0.kind"]


def test_a_document_nested_deeper_than_the_table_is_walked_no_deeper_than_the_table():
    assert walked({"outer": {"inner": {"deep": {"inner": {"deep": 1}}}}}) == ["outer.inner.deep"]


def test_a_list_entry_s_refusal_reads_as_every_refusal_does():
    assert refused(short({"rows": [{"form": "a"}]}, {}, TOY, keys=NESTED), TOY) == [
        f"rows.0.form: its check reads call ({FACTS['call']}), which the language toy does not supply: drop "
        "rows.0.form, or check the app with a language whose reader supplies call"]


@pytest.mark.parametrize("value", [pytest.param(False, id="false"), pytest.param(None, id="null")])
def test_a_guard_is_configured_by_being_named_whatever_its_value(value):
    assert short(layered(language="toy", guards={"no-callbacks": value}), {}, TOY) == [
        Shortfall("guards.no-callbacks", "callback", None)]


def test_a_key_of_a_part_written_with_no_value_configures_nothing():
    assert short(services(holds=None), {}, TOY) == []


def test_a_key_of_a_guard_written_with_no_value_configures_nothing():
    found = short(layered(language="toy", guards={"no-twins": {"translated": None}}), {}, TOY)
    assert {item.address for item in found} == {"guards.no-twins"}


@pytest.mark.parametrize("testing", [pytest.param("nosuch", id="a name that is no preset"),
                                     pytest.param(3, id="a number"), pytest.param(["pytest"], id="a list"),
                                     pytest.param({"preset": "nosuch"}, id="a map naming no preset"),
                                     pytest.param({"preset": 3}, id="a map whose preset is no name")])
def test_a_testing_that_names_no_preset_and_is_no_mapping_walks_nothing(testing):
    assert short(layered(language="toy", testing=testing), {"pytest": {"skips": ["x"]}}, TOY) == []


def test_a_testing_that_names_a_preset_is_walked_as_the_preset():
    found = short(layered(language="toy", testing="pytest"), {"pytest": {"skips": ["x"]}}, TOY)
    assert [(item.address, item.fact) for item in found] == [("testing.skips", "use"),
                                                             ("testing.skips", "import.resolved")]


def test_a_testing_map_that_names_a_preset_is_walked_as_the_preset():
    found = short(layered(language="toy", testing={"preset": "pytest"}), {"pytest": {"skips": ["x"]}}, TOY)
    assert [(item.address, item.fact) for item in found] == [("testing.skips", "use"),
                                                             ("testing.skips", "import.resolved")]


def test_a_key_written_beside_a_preset_is_not_walked():
    assert short(layered(language="toy", testing={"preset": "pytest", "skips": ["x"]}), {"pytest": {}}, TOY) == []


def test_a_key_whose_check_reads_names_through_imports_needs_them_followed_however_written():
    """Toy is given calls, so the one fact built_by still lacks is that its imports are followed."""
    calling = replace(TOY, checked=replace(TOY.checked, supplies=(*TOY.checked.supplies, Supply("call", EXACT))))
    found = short(services(holds={"classes": {"built_by": ["api"]}}), {}, calling)
    assert [(item.fact, item.note) for item in found if item.address == "parts.service.holds.classes.built_by"] == [
        ("class", "a class defined in a branch is not read"), ("import.resolved", None)]


def test_whether_a_class_is_an_interface_is_a_fact_the_marks_of_the_data_file_say():
    assert FACTS["class.interface"] == "whether a class is an interface, by the marks of the language's data file"


@pytest.mark.parametrize("address", ["guards.stand-ins", "guards.dead-code", "fakes"])
def test_a_key_that_reads_ports_needs_the_reader_to_mark_interfaces(address):
    assert "class.interface" in {key.address: key.needs for key in KEYS}[address]


def test_fakes_are_refused_in_a_language_whose_reader_marks_no_interface():
    document = services()
    document["fakes"] = {"folder": "fakes", "for": ["store"], "prefix": "Fake"}
    assert refusal("fakes", "class.interface") in problems(document, languages=LANGUAGES)


def flat(**keys) -> dict:
    document = layered(language="flat")
    part_of(document, "service").update(keys)
    return document


def unsupplied(address: str) -> str:
    return (f"layered.yaml: {address}: its check reads file.package (a file stands for the folder that holds it), "
            f"which the language flat does not supply: drop {address}, or check the app with a language whose reader "
            "supplies file.package")


@pytest.mark.parametrize("keys, address", [
    pytest.param({"package_only": True}, "parts.service.package_only", id="package_only"),
    pytest.param({"imports": {"may": ["module.store"], "must": ["module.store"]}}, "parts.service.imports.must",
                 id="a part's imports.must"),
])
def test_a_key_that_reads_the_package_file_as_written_is_refused_under_a_language_with_none(keys, address):
    assert problems(flat(**keys), languages=FLATS) == [unsupplied(address)]


def test_dead_code_untested_is_refused_under_a_language_with_no_package_file():
    document = covered(guards={"dead-code": {"untested": True}}, fakes=FAKES, language="flat")
    assert problems(document, languages=FLATS) == [unsupplied("guards.dead-code.untested")]


def test_the_keys_that_read_the_package_file_negated_load_under_a_language_with_none():
    assert parsed(flat(holds={"functions": {}, "records": {"immutable": True}, "exceptions": {}}),
                  languages=FLATS).approximate == ()
    assert parsed(covered(guards={"dead-code": {}}, fakes=FAKES, language="flat"), languages=FLATS).approximate == ()
    assert parsed(flat(), languages=FLATS).approximate == ()


def test_file_package_is_a_fact_after_class_interface_and_only_the_keys_that_read_it_as_written_need_it():
    facts = list(FACTS)
    assert facts[facts.index("class.interface") + 1] == "file.package"
    assert FACTS["file.package"] == "a file stands for the folder that holds it"
    needing = sorted(key.address for key in KEYS if "file.package" in key.needs)
    assert needing == ["guards.dead-code.untested", "parts.<part>.imports.must", "parts.<part>.package_only"]


def test_comment_doc_is_a_fact_after_file_package_and_comment_says_the_marker_it_opens_with():
    facts = list(FACTS)
    assert facts[facts.index("file.package") + 1] == "comment.doc"
    assert FACTS["comment.doc"] == "whether a comment is a doc comment"
    assert FACTS["comment"] == ("each comment, its text, its line and where on it it starts and ends, and the marker it "
                                "opens with, which review cuts before it sends a text")


def test_no_comments_is_refused_under_a_language_that_does_not_say_which_comments_are_doc_comments():
    commenting = replace(TOY, checked=replace(TOY.checked, supplies=(*TOY.checked.supplies, Supply("comment", EXACT))))
    document = layered(language="toy", guards={"no-comments": {}})
    assert problems(document, languages={"toy": commenting}) == [refusal("guards.no-comments", "comment.doc")]
    both = replace(TOY, checked=replace(TOY.checked, supplies=(*commenting.checked.supplies,
                                                                Supply("comment.doc", EXACT))))
    assert parsed(document, languages={"toy": both}).approximate == ()
    assert sorted(key.address for key in KEYS if "comment.doc" in key.needs) == ["guards.no-comments"]


def test_public_is_a_fact_after_comment_doc():
    facts = list(FACTS)
    assert facts[facts.index("comment.doc") + 1] == "public"
    assert FACTS["public"] == ("whether a name a file defines, or takes by an import, is for other files to use, as the "
                               "language decides it")


def test_class_record_is_a_fact_after_public():
    facts = list(FACTS)
    assert facts[facts.index("public") + 1] == "class.record"
    assert FACTS["class.record"] == "whether a class is a record, as the language writes one"


def test_function_top_level_is_a_fact_after_class_record():
    facts = list(FACTS)
    assert facts[facts.index("class.record") + 1] == "function.top_level"
    assert FACTS["function.top_level"] == "whether a function is defined at the top level of its file, in no class"


def test_private_imports_is_refused_under_a_language_whose_reader_does_not_say_which_names_are_public():
    unsaid = replace(TOY, checked=replace(TOY.checked, supplies=tuple(
        supply for supply in TOY.checked.supplies if supply.fact != "public")))
    document = layered(language="toy", guards={"private-imports": {}})
    assert problems(document, languages={"toy": unsaid}) == [refusal("guards.private-imports", "public")]
    assert parsed(document, languages=LANGUAGES).approximate == ()


UNSAID = replace(PYTHON, name="unsaid", checked=replace(
    PYTHON.checked, title="Unsaid", supplies=tuple(Supply(fact, EXACT) for fact in FACTS if fact != "public")))
"""A language whose reader supplies every fact but public: it does not say which names are for other files to use."""


def test_a_shared_part_is_refused_under_a_language_whose_reader_does_not_say_which_names_are_public():
    document = layered(language="unsaid")
    part_of(document, "service").update({"shared": 2})
    assert problems(document, languages={"unsaid": UNSAID}) == [
        "layered.yaml: parts.service.shared: its check reads public (whether a name a file defines, or takes by an "
        "import, is for other files to use, as the language decides it), which the language unsaid does not supply: "
        "drop parts.service.shared, or check the app with a language whose reader supplies public"]
    said = replace(UNSAID, checked=replace(UNSAID.checked, supplies=PYTHON.checked.supplies))
    assert parsed(document, languages={"unsaid": said}).approximate == ()
    assert sorted(key.address for key in KEYS if "public" in key.needs) == [
        "guards.dead-code.entry_points", "guards.dead-code.known", "guards.dead-code.tests_only", "guards.no-twins",
        "guards.no-twins.min_renamed",
        "guards.no-twins.translated", "guards.private-imports", "parts.<part>.holds", "parts.<part>.holds.classes",
        "parts.<part>.holds.classes.names", "parts.<part>.holds.exceptions.names", "parts.<part>.holds.functions",
        "parts.<part>.holds.functions.names", "parts.<part>.holds.records.names", "parts.<part>.shared"]


UNRECORDED = replace(PYTHON, name="unrecorded", checked=replace(
    PYTHON.checked, title="Unrecorded", supplies=tuple(Supply(fact, EXACT) for fact in FACTS if fact != "class.record")))
"""A language whose reader supplies every fact but class.record: it does not say which classes are records."""


def test_a_part_that_holds_is_refused_under_a_language_whose_reader_does_not_say_which_classes_are_records():
    document = layered(language="unrecorded")
    part_of(document, "service").update({"holds": {"functions": {}, "records": {}, "exceptions": {}}})
    assert problems(document, languages={"unrecorded": UNRECORDED}) == [
        not_supplied(address, "class.record", "unrecorded")
        for address in ("parts.service.holds", "parts.service.holds.records")]
    said = replace(UNRECORDED, checked=replace(UNRECORDED.checked, supplies=PYTHON.checked.supplies))
    assert parsed(document, languages={"unrecorded": said}).approximate == ()
    assert sorted(key.address for key in KEYS if "class.record" in key.needs) == [
        "parts.<part>.holds", "parts.<part>.holds.records", "parts.<part>.holds.records.immutable",
        "parts.<part>.holds.records.names"]


UNTOPPED = replace(PYTHON, name="untopped", checked=replace(
    PYTHON.checked, title="Untopped",
    supplies=tuple(Supply(fact, EXACT) for fact in FACTS if fact != "function.top_level")))
"""A language whose reader supplies every fact but function.top_level: it does not say which functions are defined at
the top level of their file."""


def untopped(address: str) -> str:
    return (f"layered.yaml: {address}: its check reads function.top_level (whether a function is defined at the top "
            f"level of its file, in no class), which the language untopped does not supply: drop {address}, or check "
            "the app with a language whose reader supplies function.top_level")


def test_a_part_of_functions_is_refused_under_a_language_whose_reader_does_not_say_which_functions_are_top_level():
    document = layered(language="untopped")
    part_of(document, "service").update({"holds": {"functions": {}, "records": {}, "exceptions": {}}})
    assert problems(document, languages={"untopped": UNTOPPED}) == [
        untopped("parts.service.holds.functions"), untopped("parts.service.holds.records")]
    said = replace(UNTOPPED, checked=replace(UNTOPPED.checked, supplies=PYTHON.checked.supplies))
    assert parsed(document, languages={"untopped": said}).approximate == ()
    assert sorted(key.address for key in KEYS if "function.top_level" in key.needs) == [
        "guards.dead-code.entry_points", "guards.dead-code.tests_only", "parts.<part>.holds", "parts.<part>.holds.functions",
        "parts.<part>.holds.functions.names", "parts.<part>.holds.records"]


def test_dead_code_tests_only_is_refused_under_a_language_whose_reader_does_not_say_which_functions_are_top_level():
    document = covered(guards={"dead-code": {"tests_only": True}}, fakes=FAKES, language="untopped")
    assert problems(document, languages={"untopped": UNTOPPED}) == [untopped("guards.dead-code.tests_only")]
    said = replace(UNTOPPED, checked=replace(UNTOPPED.checked, supplies=PYTHON.checked.supplies))
    assert parsed(document, languages={"untopped": said}).approximate == ()


NO_EXCEPTION = replace(PYTHON, name="noexception", checked=replace(
    PYTHON.checked, title="NoException", supplies=tuple(Supply(fact, EXACT) for fact in FACTS if fact != "class.exception")))
"""A language whose reader supplies every fact but class.exception."""
READS_LESS = "holds reads no top-level functions: the language Untopped does not supply function.top_level"


def held(language: str, holds: dict) -> dict:
    document = layered(language=language)
    part_of(document, "service")["holds"] = holds
    return document


def not_supplied(address: str, fact: str, language: str) -> str:
    return (f"layered.yaml: {address}: its check reads {fact} ({FACTS[fact]}), which the language {language} does not "
            f"supply: drop {address}, or check the app with a language whose reader supplies {fact}")


@pytest.mark.parametrize("holds, address", [
    pytest.param({"functions": {}}, "parts.service.holds.functions", id="functions"),
    pytest.param({"records": {}}, "parts.service.holds.records", id="records"),
])
def test_a_kind_listed_that_the_language_has_no_top_level_function_for_is_refused_at_its_address(holds, address):
    assert problems(held("untopped", holds), languages={"untopped": UNTOPPED}) == [untopped(address)]


def test_a_part_of_classes_loads_in_a_language_with_no_top_level_function_and_says_its_holds_reads_less():
    assert parsed(held("untopped", {"classes": {}}), languages={"untopped": UNTOPPED}).approximate == (
        Shortfall("parts.service.holds", "function.top_level", READS_LESS, True),)


def test_a_part_of_classes_reads_top_level_functions_in_a_language_whose_data_file_says_nothing_of_its_reader():
    silent = replace(UNTOPPED, checked=replace(UNTOPPED.checked, supplies=None))
    assert parsed(held("untopped", {"classes": {}}), languages={"untopped": silent}).approximate == ()


def test_exceptions_listed_in_a_language_that_cannot_tell_an_exception_is_refused():
    found = problems(held("noexception", {"functions": {}, "exceptions": {}}), languages={"noexception": NO_EXCEPTION})
    assert not_supplied("parts.service.holds.exceptions", "class.exception", "noexception") in found


def test_the_needs_refused_are_those_of_the_kinds_and_settings_listed_alone():
    found = short(held("untopped", {"classes": {"names": "*Service", "immutable": False}}), {}, UNTOPPED)
    assert [(item.address, item.fact, item.unread) for item in found] == [
        ("parts.service.holds", "function.top_level", True)]


def test_a_mark_needs_what_types_only_reads_at_its_address():
    document = services(imports={"may": ["module.store", {"parts.shared": "types_only"}]})
    assert [(item.address, item.fact) for item in short(document, {}, TOY)] == [
        ("parts.service.imports.may.types_only", fact) for fact in ("call", "use", "module_functions",
                                                                    "import.resolved")]


@pytest.mark.parametrize("may", [
    pytest.param(["module.store", "parts.shared"], id="no mark"),
    pytest.param("everything", id="everything"),
    pytest.param(["module.store", {"parts.shared": "types"}], id="a mode refused"),
])
def test_a_may_with_no_mark_needs_nothing_of_types_only(may):
    assert short(services(imports={"may": may}), {}, TOY) == []


def test_must_and_libraries_fall_short_at_their_new_addresses():
    no_standard = replace(TOY, checked=replace(TOY.checked, supplies=tuple(
        supply for supply in TOY.checked.supplies if supply.fact != "import.standard")))
    document = layered(language="toy")
    part_of(document, "store")["imports"]["must"] = ["parts.shared"]
    found = {(item.address, item.fact) for item in short(document, {}, no_standard)}
    assert {("parts.store.imports.must", "import.standard"),
            ("parts.store.imports.libraries", "import.standard")} <= found


def test_a_decorator_form_needs_the_tables_of_cases_a_mark_holds_at_its_index_and_testing_tables_needs_none():
    document = layered(language="toy", testing={"files": ["test_*.py"], "declared": [{"function": "test_*"}], "tables": [PYTEST_TABLE]})
    found = problems(document, languages=LANGUAGES)
    assert refusal("testing.tables.0.decorator", "function.tables.decorator") in found
    assert [problem for problem in found if problem.startswith("layered.yaml: testing.tables: its check reads")] == []


def test_each_holder_of_a_table_form_needs_its_own_fact_and_the_keys_that_read_tables_need_no_table_fact():
    needs = {key.address: key.needs for key in KEYS}
    assert {address: needs[address] for address in (
        "testing.tables", "testing.tables[].decorator", "testing.tables[].call", "testing.tables[].loop",
        "testing.tables[].columns_from", "testing.tables[].rows", "testing.tables[].row", "testing.tables[].id")} == {
        "testing.tables": (), "testing.tables[].decorator": ("function.tables.decorator",),
        "testing.tables[].call": ("function.tables.call",), "testing.tables[].loop": ("function.tables.loop",),
        "testing.tables[].columns_from": (), "testing.tables[].rows": (), "testing.tables[].row": (),
        "testing.tables[].id": ()}
    assert needs["tiers.<tier>.plain_tables"] == ("function.blocks", "function.expressions")
    assert needs["guards.scenario-coverage"] == ("union", "function.blocks", "function.expressions", "function.asserts",
                                                 "function.mentions")


FILES = {"files": ["test_*.py"], "declared": [{"function": "test_*"}]}
CALL_FORM = {"call": ["checks.each"], "columns_from": {"position": 0}, "rows": {"position": 1}, "row": "checks.case",
             "id": {"keyword": "id"}}
"""A form whose rows a call that makes the test holds."""
LOOP_FORM = {"loop": True, "columns_from": "bound", "row": "literal", "id": {"position": 0}}
"""A form whose rows a loop of the test's body runs."""
SCENARIO = {"results": "api", "tier": "integration", "suffix": "Result", "columns": ["given", "when", "then"],
            "file": "test_{name:snake}.py"}
UNTABLED = replace(PYTHON, checked=replace(PYTHON.checked, title="Untabled", supplies=tuple(
    Supply(fact, EXACT) for fact in FACTS if not fact.startswith("function.tables."))))
"""Python, its reader supplying every fact but the tables of cases of every form."""
LOOP_MISSED = "a table built in a loop is not read"
LOOSE = replace(PYTHON, checked=replace(PYTHON.checked, supplies=tuple(
    Supply(supply.fact, PARTIAL, LOOP_MISSED) if supply.fact == "function.tables.decorator" else supply
    for supply in PYTHON.checked.supplies)))
"""Python, its reader supplying the tables a mark holds only partly."""


def framed(*tables) -> dict:
    """layered(), its framework writing the forms given."""
    return layered(testing=FILES | {"tables": list(tables)})


def unread(index: int, holder: str) -> str:
    """The refusal of the holder of the entry at the index, under Python, which does not read its form."""
    fact, address = f"function.tables.{holder}", f"testing.tables.{index}.{holder}"
    return (f"layered.yaml: {address}: its check reads {fact} ({FACTS[fact]}), which the language python does not "
            f"supply: drop {address}, or check the app with a language whose reader supplies {fact}")


def test_a_call_form_under_python_is_refused_at_its_index_for_the_tables_of_cases_a_call_holds():
    assert problems(framed(CALL_FORM)) == [
        "layered.yaml: testing.tables.0.call: its check reads function.tables.call (the tables of cases a call that "
        "makes or wraps a test function holds), which the language python does not supply: drop testing.tables.0.call, "
        "or check the app with a language whose reader supplies function.tables.call"]


def test_a_decorator_form_under_python_loads():
    assert parsed(framed(PYTEST_TABLE)).approximate == ()


def test_a_loop_form_under_python_loads():
    assert parsed(framed(LOOP_FORM)).approximate == ()


def test_a_loop_form_written_after_a_call_form_loads_and_the_call_form_is_still_refused_at_its_own_index():
    assert problems(framed(CALL_FORM, LOOP_FORM)) == [unread(0, "call")]


def test_a_call_form_written_after_the_decorator_form_is_refused_at_its_own_index_and_the_decorator_form_is_not():
    found = problems(framed(PYTEST_TABLE, CALL_FORM))
    assert found == [unread(1, "call")]
    assert [problem for problem in found if problem.startswith("layered.yaml: testing.tables.0.")] == []


def test_the_keys_that_read_tables_add_no_table_fact_of_their_own_beside_the_form_that_needs_it():
    document = covered(guards={"scenario-coverage": SCENARIO})
    document["tiers"]["unit"]["plain_tables"] = True
    assert problems(document, languages={"python": UNTABLED}) == [unread(0, "decorator")]


def test_a_form_whose_tables_the_language_supplies_partly_loads_and_is_approximate_at_its_index():
    assert parsed(covered(), languages={"python": LOOSE}).approximate == (
        Shortfall("testing.tables.0.decorator", "function.tables.decorator", LOOP_MISSED),)


def test_an_entry_with_two_holders_is_refused_by_the_form_loader_and_for_the_holder_python_does_not_read():
    assert sorted(problems(framed(PYTEST_TABLE | {"call": ["checks.each"]}))) == sorted([
        unread(0, "call"), "layered.yaml: testing.tables.0: must have exactly one of decorator, call or loop"])


def test_an_entry_that_is_no_mapping_still_counts_so_a_later_call_form_keeps_its_index():
    assert sorted(problems(framed("pytest.mark.parametrize", CALL_FORM))) == sorted([
        unread(1, "call"), "layered.yaml: testing.tables.0: must be a mapping with one of decorator, call or loop"])


def test_a_call_form_written_in_a_testing_preset_is_refused_at_its_index():
    assert problems(layered(testing="each"), presets={"each": FILES | {"tables": [CALL_FORM]}}) == [unread(0, "call")]


@pytest.mark.parametrize("testing", [pytest.param(FILES | {"tables": []}, id="an empty list of forms"),
                                     pytest.param(FILES, id="no tables")])
def test_a_framework_that_writes_no_form_needs_no_table_fact(testing):
    assert parsed(layered(testing=testing)).framework.tables == ()


def test_a_holder_written_as_null_adds_no_table_fact_problem():
    found = problems(framed(PYTEST_TABLE | {"call": None}))
    assert found and [problem for problem in found if "function.tables" in problem] == []


def test_each_form_that_declares_a_test_needs_its_own_fact_and_declared_globals_and_the_slots_need_none():
    needs = {key.address: key.needs for key in KEYS}
    assert {address: needs[address] for address in (
        "testing.declared", "testing.declared[].function", "testing.declared[].call", "testing.declared[].title",
        "testing.declared[].body", "testing.globals")} == {
        "testing.declared": (), "testing.declared[].function": ("test.function",),
        "testing.declared[].call": ("test.call",), "testing.declared[].title": (), "testing.declared[].body": (),
        "testing.globals": ()}


DECLARED_CALL = {"call": ["it"], "title": {"position": 0}, "body": {"position": 1}}
"""A form that declares a test by a call of it, its title and its body the call's first two arguments."""
CALL_REFUSED = ("layered.yaml: testing.declared.0.call: its check reads test.call (the tests a call with a title "
                "declares), which the language python does not supply: drop testing.declared.0.call, or check the app "
                "with a language whose reader supplies test.call")


def test_a_call_form_that_declares_a_test_under_python_is_refused_at_its_index():
    assert problems(layered(testing={"files": ["test_*.py"], "declared": [DECLARED_CALL]})) == [CALL_REFUSED]


def test_a_call_form_in_a_testing_preset_is_refused_at_its_index():
    presets = {"each": {"files": ["test_*.py"], "declared": [DECLARED_CALL]}}
    assert problems(layered(testing="each"), presets=presets) == [CALL_REFUSED]


def test_a_function_form_that_declares_a_test_under_python_loads():
    assert parsed(layered(testing=FILES)).approximate == ()


def test_beside_written_beside_a_preset_needs_nothing_and_the_preset_is_walked():
    found = short(layered(language="toy", testing={"preset": "pytest", "beside": True}), {"pytest": {"skips": ["x"]}},
                  TOY)
    assert [(item.address, item.fact) for item in found] == [("testing.skips", "use"),
                                                             ("testing.skips", "import.resolved")]


CALLS_MISSED = "a table a call held in a name holds is not read"
PARTLY_CALLED = replace(PYTHON, checked=replace(PYTHON.checked, supplies=(
    *PYTHON.checked.supplies, Supply("function.tables.call", PARTIAL, CALLS_MISSED))))
"""Python, its reader supplying the tables a call holds partly, and every other fact as Python's does."""


def test_a_call_form_whose_tables_the_language_supplies_partly_is_still_checked_against_the_declared_calls():
    assert problems(framed(CALL_FORM), languages={"python": PARTLY_CALLED}) == [
        "layered.yaml: testing.tables.0.call: `checks.each` declares no test: list it under a `call` form of "
        "`testing.declared`"]


def test_a_call_form_whose_tables_the_language_supplies_partly_loads_once_its_callee_is_declared():
    declared = [*FILES["declared"], {"call": ["checks.each"], "title": {"position": 0}, "body": {"position": 1}}]
    document = layered(testing=FILES | {"declared": declared, "tables": [CALL_FORM]})
    languages = {"python": replace(PARTLY_CALLED, checked=replace(PARTLY_CALLED.checked, supplies=(
        *PARTLY_CALLED.checked.supplies, Supply("test.call", EXACT))))}
    assert parsed(document, languages=languages).approximate == (
        Shortfall("testing.tables.0.call", "function.tables.call", CALLS_MISSED),)


TYPE_ARGUMENT_REFUSED = (
    "layered.yaml: testing.mocks.specs.{index}.type_argument: its check reads call.type_arguments (the type arguments "
    "a call is given), which the language python does not supply: drop testing.mocks.specs.{index}.type_argument, or "
    "check the app with a language whose reader supplies call.type_arguments")


def test_a_mock_spec_by_a_type_argument_needs_the_type_arguments_of_a_call_and_one_by_a_keyword_the_keywords():
    needs = {key.address: key.needs for key in KEYS}
    assert {address: needs[address] for address in (
        "testing.mocks.specs", "testing.mocks.specs[].keyword", "testing.mocks.specs[].position",
        "testing.mocks.specs[].type_argument")} == {
        "testing.mocks.specs": (), "testing.mocks.specs[].keyword": ("call.keywords",),
        "testing.mocks.specs[].position": (),
        "testing.mocks.specs[].type_argument": ("call.type_arguments",)}
    assert FACTS["call.type_arguments"] == "the type arguments a call is given"


def test_a_type_argument_entry_under_python_gets_the_needs_refusal_alone_at_its_index():
    mocks = {"calls": ["unittest.mock.Mock"], "specs": [{"keyword": "spec"}, {"type_argument": 0}]}
    assert problems(layered(testing=FILES | {"mocks": mocks})) == [TYPE_ARGUMENT_REFUSED.format(index=1)]


def test_a_type_argument_entry_of_a_testing_preset_is_refused_at_the_same_index():
    mocks = {"calls": ["unittest.mock.Mock"], "specs": [{"type_argument": 0}]}
    assert problems(layered(testing="typed"), presets={"typed": FILES | {"mocks": mocks}}) == [
        TYPE_ARGUMENT_REFUSED.format(index=0)]


def test_a_type_argument_entry_under_python_with_a_bad_place_gets_the_needs_refusal_and_the_problem_of_its_place():
    mocks = {"calls": ["unittest.mock.Mock"], "specs": [{"type_argument": -1}]}
    assert problems(layered(testing=FILES | {"mocks": mocks})) == [
        TYPE_ARGUMENT_REFUSED.format(index=0),
        "layered.yaml: testing.mocks.specs.0.type_argument: must be a whole number, at least 0, such as 0"]


def test_a_part_inside_another_is_addressed_by_its_name_and_a_folder_key_is_no_part():
    document = layered(language="toy", parts={"kernel/": {"role": "k", "docs/": "the notes", "logic/": {
        "name": "kernel-logic", "role": "kl", "holds": {"classes": {}}}}})
    found = [item.address for item in short(document, {}, TOY)]
    assert found
    assert all(address.startswith("parts.kernel-logic.") for address in found)
