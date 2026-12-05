from dataclasses import replace

import pytest

from babel import SoundChange, apply_sound_change, generate_language
from babel.history import event_digest, validate_state


def test_generation_is_reproducible_for_same_seed() -> None:
    first = generate_language(20261205)
    second = generate_language(20261205)
    assert first == second
    assert first.state_id == second.state_id


def test_different_seeds_can_generate_different_states() -> None:
    assert generate_language(11).state_id != generate_language(12).state_id


def test_generated_forms_use_the_inventory_and_template() -> None:
    state = generate_language(7)
    inventory = {phoneme.symbol for phoneme in state.phonemes}
    assert len(state.phonemes) == 8
    assert len(state.lexicon) == len(state.concepts)
    for lexeme in state.lexicon:
        assert set(lexeme.form) <= inventory
        assert any(symbol in "aeiou" for symbol in lexeme.form)
        assert lexeme.morphemes
    validate_state(state)


def test_sound_change_operates_on_segments_and_records_provenance() -> None:
    state = generate_language(4)
    symbols = {phoneme.symbol for phoneme in state.phonemes}
    target = next(iter(sorted(symbols)))
    replacement = next(symbol for symbol in sorted(symbols) if symbol != target)
    result = apply_sound_change(state, SoundChange("test-rule", target, replacement), 100)

    assert result.parent_state_id == state.state_id
    assert result.sim_time == 100
    assert result.history[-1].source_state_id == state.state_id
    for change in result.history[-1].changes:
        assert target in change.before
        assert replacement in change.after
    validate_state(result)


def test_context_sensitive_change_only_matches_adjacent_segment() -> None:
    state = generate_language(99)
    symbols = {phoneme.symbol for phoneme in state.phonemes}
    target = sorted(symbols)[0]
    replacement = sorted(symbols)[1]
    context = sorted(symbols)[2]
    lexicon = tuple(
        replace(lexeme, form=(context, target)) if index == 0 else replace(lexeme, form=(target,))
        for index, lexeme in enumerate(state.lexicon)
    )
    prepared = replace(state, lexicon=lexicon)
    rule = SoundChange("context-rule", target, replacement, left_context=(context,))
    result = apply_sound_change(prepared, rule, 1)

    assert result.lexicon[0].form == (context, replacement)
    assert result.lexicon[1].form == (target,)
    assert len(result.history[-1].changes) == 1


def test_invalid_inventory_reference_is_rejected() -> None:
    state = generate_language(5)
    with pytest.raises(ValueError, match="not in the phoneme inventory"):
        apply_sound_change(state, SoundChange("bad", "missing", "also-missing"), 1)


def test_time_must_advance_and_probability_is_validated() -> None:
    state = generate_language(5)
    symbol = state.phonemes[0].symbol
    with pytest.raises(ValueError, match="later"):
        apply_sound_change(state, SoundChange("bad-time", symbol, symbol), 0)
    with pytest.raises(ValueError, match="probability"):
        SoundChange(
            "bad-probability",
            symbol,
            symbol,
            probability_numerator=2,
            probability_denominator=1,
        )


def test_corrupt_event_digest_is_detected() -> None:
    state = generate_language(3)
    symbol = state.phonemes[0].symbol
    changed = apply_sound_change(state, SoundChange("rule", symbol, symbol), 10)
    corrupt_event = replace(changed.history[-1], rule_id="forged")
    corrupt = replace(changed, history=changed.history[:-1] + (corrupt_event,))
    with pytest.raises(ValueError, match="digest mismatch"):
        validate_state(corrupt)


def test_rehashed_but_forged_history_is_rejected() -> None:
    state = generate_language(123)
    target = next(symbol for lexeme in state.lexicon for symbol in lexeme.form)
    replacement = next(phoneme.symbol for phoneme in state.phonemes if phoneme.symbol != target)
    evolved = apply_sound_change(state, SoundChange("audited-rule", target, replacement), 10)
    event = evolved.history[-1]
    first_change = event.changes[0]
    forged_before = (replacement,) + first_change.before[1:]
    forged_change = replace(first_change, before=forged_before)
    forged_event = replace(event, event_id="", changes=(forged_change,) + event.changes[1:])
    forged_event = replace(forged_event, event_id=event_digest(forged_event))
    forged_state = replace(evolved, history=evolved.history[:-1] + (forged_event,))

    with pytest.raises(ValueError, match="source chain is broken"):
        validate_state(forged_state)
