from dataclasses import replace

import pytest

from babel import PlannedSoundChange, SoundChange, generate_language, simulate
from babel.history import validate_state


def test_event_driven_simulation_reaches_requested_logical_time() -> None:
    state = generate_language(2026)
    symbols = [phoneme.symbol for phoneme in state.phonemes]
    plan = [PlannedSoundChange(1_000, SoundChange("shift-1", symbols[0], symbols[1]))]

    first = simulate(state, plan, until_year=100_000)
    second = simulate(state, plan, until_year=100_000)

    assert first.initial_state_id == state.state_id
    assert first.final_state.sim_time == 100_000
    assert first.applied_rule_ids == ("shift-1",)
    assert first.final_state.state_id == second.final_state.state_id
    assert [event.event_type for event in first.final_state.history] == [
        "sound_change",
        "time_advance",
    ]
    validate_state(first.final_state)


def test_empty_plan_still_records_logical_time_advance() -> None:
    report = simulate(generate_language(8), [], until_year=50_000)
    assert report.final_state.sim_time == 50_000
    assert report.final_state.history[0].event_type == "time_advance"
    assert report.applied_rule_ids == ()


def test_simulation_rejects_ambiguous_or_out_of_range_schedules() -> None:
    state = generate_language(17)
    symbols = [phoneme.symbol for phoneme in state.phonemes]
    one = SoundChange("one", symbols[0], symbols[1])
    two = SoundChange("two", symbols[1], symbols[0])
    with pytest.raises(ValueError, match="one scheduled rule per year"):
        simulate(state, [PlannedSoundChange(10, one), PlannedSoundChange(10, two)], 20)
    with pytest.raises(ValueError, match="after until_year"):
        simulate(state, [PlannedSoundChange(21, one)], 20)


def test_state_validation_rejects_unknown_concept_reference() -> None:
    state = generate_language(21)
    invalid_lexeme = replace(state.lexicon[0], concept_id="concept.unknown")
    invalid_state = replace(state, lexicon=(invalid_lexeme,) + state.lexicon[1:])
    with pytest.raises(ValueError, match="unknown concept"):
        validate_state(invalid_state)
