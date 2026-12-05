import pytest

from babel import BabelDSLError, parse_dsl, simulate

VALID_SOURCE = """
LANGUAGE Proto-A VERSION 0.1

PHONOLOGY {
  CONSONANTS: p t k f m n s
  VOWELS: a i u
  SYLLABLE: (C)V
}
MORPHOLOGY {
  TYPE: AGGLUTINATIVE
  PLURAL: suffix "na"
}
SYNTAX {
  ORDER: SOV
}
EVOLUTION {
  RULE p-to-f PRIORITY 10 AT 1000 {
    SOUND_CHANGE p -> f / _ i
    PROBABILITY 1/2
  }
}
"""


def test_parse_and_instantiate_dsl_definition() -> None:
    definition = parse_dsl(VALID_SOURCE)
    state = definition.instantiate(seed=42)
    symbols = {phoneme.symbol for phoneme in state.phonemes}

    assert definition.name == "Proto-A"
    assert definition.version == "0.1"
    assert definition.morphology_type == "agglutinative"
    assert definition.plural_suffix == "na"
    assert definition.basic_word_order == "SOV"
    assert state.syllable_shape == "(C)V"
    assert state.morphology_type == "agglutinative"
    assert state.plural_suffix == "na"
    assert state.basic_word_order == "SOV"
    assert set(definition.consonants + definition.vowels) == symbols
    assert definition.rules[0].rule.probability_numerator == 1
    assert definition.rules[0].rule.probability_denominator == 2


def test_dsl_rule_compiles_and_runs_deterministically() -> None:
    definition = parse_dsl(VALID_SOURCE)
    first = simulate(definition.instantiate(seed=24), definition.compile_plan(), 10_000)
    second = simulate(definition.instantiate(seed=24), definition.compile_plan(), 10_000)
    assert first.final_state.state_id == second.final_state.state_id
    assert first.applied_rule_ids == ("p-to-f",)
    assert first.final_state.sim_time == 10_000


def test_unknown_rule_phoneme_fails_static_type_check() -> None:
    bad_source = VALID_SOURCE.replace("p -> f / _ i", "p -> g / _ i")
    with pytest.raises(BabelDSLError, match="E_RULE_TYPE"):
        parse_dsl(bad_source)


def test_invalid_probability_has_source_line_diagnostic() -> None:
    bad_source = VALID_SOURCE.replace("PROBABILITY 1/2", "PROBABILITY 3/2")
    with pytest.raises(BabelDSLError, match=r"line 19: E_PROBABILITY"):
        parse_dsl(bad_source)


def test_unknown_field_and_duplicate_block_fail_closed() -> None:
    with pytest.raises(BabelDSLError, match="E_UNKNOWN_FIELD"):
        parse_dsl(
            VALID_SOURCE.replace("ORDER: SOV", "ORDER: SOV" + chr(10) + "  FREE_TEXT: ignored")
        )
    with pytest.raises(BabelDSLError, match="E_DUPLICATE"):
        parse_dsl(
            VALID_SOURCE.replace("MORPHOLOGY {", "MORPHOLOGY {", 1).replace(
                "SYNTAX {",
                "MORPHOLOGY {"
                + chr(10)
                + "  TYPE: ANALYTIC"
                + chr(10)
                + "}"
                + chr(10)
                + "SYNTAX {",
                1,
            )
        )


def test_unsupported_inventory_and_missing_required_blocks_fail() -> None:
    with pytest.raises(BabelDSLError, match="E_INVENTORY"):
        parse_dsl(VALID_SOURCE.replace("p t k f m n s", "p t k f m n g"))
    with pytest.raises(BabelDSLError, match="missing SYNTAX block"):
        parse_dsl(
            VALID_SOURCE.replace(
                "SYNTAX {" + chr(10) + "  ORDER: SOV" + chr(10) + "}" + chr(10),
                "",
            )
        )


def test_repository_sample_dsl_is_parseable_and_executable() -> None:
    from pathlib import Path

    sample = Path(__file__).parents[1] / "examples" / "proto_a.babel"
    definition = parse_dsl(sample.read_text(encoding="utf-8"))
    result = simulate(definition.instantiate(seed=7), definition.compile_plan(), 5_000)
    assert result.final_state.name == "Proto-A"
    assert result.final_state.sim_time == 5_000
