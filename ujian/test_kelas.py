"""Reading the class of a family from the node's list of intents."""
import pytest

from ukur import kelas


def row(family, tested_as="judgment", serves=True):
    return {"intent_id": f"{family}_X", "adapter_registration": {"register_on": family, "tested_as": tested_as, "serves_intent": serves}}


def test_the_class_comes_from_the_intents_the_adapter_serves():
    assert kelas.classes([row("A"), row("A"), row("A", "hybrid", serves=False), row("Z", "hybrid"), {"intent_id": "B"}], {"A"}) == {"A": "judgment"}


@pytest.mark.parametrize("rows", [[], [row("A"), row("A", "hybrid")]])
def test_a_missing_or_double_class_is_an_error(rows):
    with pytest.raises(ValueError, match="A"):
        kelas.classes(rows, {"A"})
