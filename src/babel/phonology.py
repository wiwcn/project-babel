"""Phonological operations over segment sequences, never opaque spellings."""

from __future__ import annotations

from dataclasses import replace

from babel.history import append_event, event_digest, validate_state
from babel.model import HistoryEvent, LanguageState, LexemeChange, SoundChange
from babel.rng import DeterministicRng


def apply_sound_change(
    state: LanguageState,
    rule: SoundChange,
    logical_time: int,
) -> LanguageState:
    """Apply a context-sensitive segment rule and record every affected form.

    Context tuples are given in surface left-to-right order. An empty tuple
    means no constraint on that side. The replacement must already be in the
    inventory; inventory innovation is a separate future event type.
    """
    validate_state(state)
    if logical_time <= state.sim_time:
        raise ValueError("logical_time must be later than the current state time")
    inventory = {phoneme.symbol for phoneme in state.phonemes}
    if rule.target not in inventory:
        raise ValueError(f"sound change target {rule.target!r} is not in the phoneme inventory")
    if rule.replacement not in inventory:
        raise ValueError(
            f"sound change replacement {rule.replacement!r} is not in the phoneme inventory"
        )
    unknown_context = (set(rule.left_context) | set(rule.right_context)) - inventory
    if unknown_context:
        raise ValueError(f"sound change context uses unknown phonemes: {sorted(unknown_context)}")

    rng = DeterministicRng(state.seed ^ int(state.state_id.split(":")[1][:16], 16))
    changes: list[LexemeChange] = []
    updated_lexicon = []
    for lexeme in state.lexicon:
        before = lexeme.form
        after: list[str] = []
        changed = False
        for index, segment in enumerate(before):
            matches = segment == rule.target
            if matches and rule.left_context:
                start = index - len(rule.left_context)
                matches = start >= 0 and before[start:index] == rule.left_context
            if matches and rule.right_context:
                end = index + 1 + len(rule.right_context)
                matches = end <= len(before) and before[index + 1 : end] == rule.right_context
            if matches and rng.chance(rule.probability_numerator, rule.probability_denominator):
                after.append(rule.replacement)
                changed = True
            else:
                after.append(segment)
        new_form = tuple(after)
        if changed:
            updated_lexicon.append(replace(lexeme, form=new_form))
            changes.append(LexemeChange(lexeme.lexeme_id, before, new_form))
        else:
            updated_lexicon.append(lexeme)

    event = HistoryEvent(
        event_id="",
        event_type="sound_change",
        logical_time=logical_time,
        rule_id=rule.rule_id,
        source_state_id=state.state_id,
        changes=tuple(changes),
        parameters=(
            ("left_context", " ".join(rule.left_context)),
            ("probability", f"{rule.probability_numerator}/{rule.probability_denominator}"),
            ("replacement", rule.replacement),
            ("right_context", " ".join(rule.right_context)),
            ("target", rule.target),
        ),
    )
    event = replace(event, event_id=event_digest(event))
    return append_event(state, event, lexicon=tuple(updated_lexicon))
