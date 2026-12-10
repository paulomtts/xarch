"""Which shapes the surface of a file reaches, on hand-made surfaces: a shape is surfaced when a public declaration
that is no shape reaches it, or a public shape it does not reach back, and reached from the public declarations that
are used; each worked out once over the file, each declaration's references read once."""
import pytest

from xarch.modules.rules.application.logic.surfaces import reached, surfaced
from xarch.modules.rules.domain.parsed import Surface


def shape(name: str, *refers: str, public: bool = True) -> Surface:
    return Surface(name, public, True, frozenset(refers))


def plain(name: str, *refers: str, public: bool = True) -> Surface:
    return Surface(name, public, False, frozenset(refers))


@pytest.mark.parametrize("surface, expected", [
    pytest.param((shape("P"),), set(), id="nothing refers to it"),
    pytest.param((shape("P"), plain("f", "P")), {"P"}, id="a public declaration that is no shape"),
    pytest.param((shape("P"), plain("f", "P", public=False)), set(), id="one that is not public"),
    pytest.param((shape("P"), plain("T", "P", public=False), plain("f", "T")), {"P"},
                 id="through a declaration that is not public"),
    pytest.param((shape("P"), shape("Q", "P")), {"P"}, id="a public shape it does not reach back"),
    pytest.param((shape("N", "N"),), set(), id="a reference from itself does not count"),
    pytest.param((shape("A", "B"), shape("B", "A")), set(), id="two that refer only to each other do not count"),
    pytest.param((shape("A", "B"), shape("B", "A"), plain("f", "A")), {"A", "B"},
                 id="two that refer to each other, reached from outside their ring"),
    pytest.param((shape("A", "B"), shape("B", "A"), shape("O", "A")), {"A", "B"},
                 id="a ring reached from a public shape outside it"),
    pytest.param((plain("T", "K"), shape("K", "T")), {"K"}, id="a declaration that is no shape in a ring counts"),
    pytest.param((shape("A", "B", public=False), shape("B", "A", public=False), shape("C", "A"), shape("D", "C")),
                 {"A", "B", "C"}, id="a chain of shapes, each reached from the one before it"),
    pytest.param((plain("f", "P", "Q"),), set(), id="a name no declaration of the file binds is none"),
    pytest.param((shape("P"), plain("P", public=False), plain("f", "P")), {"P"},
                 id="a name two declarations bind reaches both"),
])
def test_a_shape_is_surfaced_by_a_public_declaration_outside_its_ring(surface, expected):
    assert surfaced(surface) == expected


class _Counted:
    """A declaration of a surface that counts how often its references are read."""

    def __init__(self, name: str, refers: frozenset[str], public: bool, reads: list[int]):
        self.name, self.public, self.shape, self._refers, self._reads = name, public, True, refers, reads

    @property
    def refers(self) -> frozenset[str]:
        self._reads[0] += 1
        return self._refers


def test_the_references_of_each_declaration_are_read_once_however_the_shapes_refer_to_each_other():
    size, reads = 3000, [0]
    surface = [_Counted(f"T{i}", frozenset({f"T{(i + 1) % size}", f"T{(i * 7 + 3) % size}"}), i == 0, reads)
               for i in range(size)]
    assert surfaced(surface) == set()
    assert reads[0] == size


@pytest.mark.parametrize("surface, used, expected", [
    pytest.param((shape("P"), plain("f", "P")), {"f"}, {"P"}, id="what a used declaration refers to"),
    pytest.param((shape("P"), plain("f", "P")), set(), set(), id="nothing, when none is used"),
    pytest.param((shape("P"), plain("f", "P", public=False)), {"f"}, set(), id="a declaration not public is no root"),
    pytest.param((shape("P", "Q"), shape("Q"), plain("T", "P", public=False), plain("f", "T")), {"f"}, {"P", "Q"},
                 id="through any declaration of the file, however far"),
    pytest.param((shape("A", "B"), shape("B", "A")), {"A"}, {"A", "B"}, id="a ring, from a shape of it that is used"),
    pytest.param((shape("P"), shape("Q"), plain("f", "P")), {"f", "g"}, {"P"}, id="only what is reached"),
])
def test_the_shapes_reached_from_the_public_declarations_that_are_used(surface, used, expected):
    assert reached(surface, used) == expected


def test_the_references_of_each_declaration_are_read_once_from_the_declarations_used():
    size, reads = 3000, [0]
    surface = [_Counted(f"T{i}", frozenset({f"T{(i + 1) % size}", f"T{(i * 7 + 3) % size}"}), True, reads)
               for i in range(size)]
    assert len(reached(surface, {f"T{i}" for i in range(size)})) == size
    assert reads[0] <= size


@pytest.mark.parametrize("surface, used, starts, expected", [
    pytest.param((shape("Opts"),), set(), {"Opts"}, set(), id="a start is not reached by being one"),
    pytest.param((shape("Opts", "P"), shape("P")), set(), {"Opts"}, {"P"}, id="what a start refers to is"),
    pytest.param((shape("Opts"), plain("f", "Opts")), {"f"}, {"Opts"}, {"Opts"},
                 id="a start that a used declaration reaches is"),
    pytest.param((shape("A", "B"), shape("B", "A")), set(), {"A"}, {"A", "B"}, id="a start in a ring reaches itself"),
])
def test_a_start_leads_on_without_being_reached_itself(surface, used, starts, expected):
    assert reached(surface, used, starts) == expected
