"""Canonical IDs, provenance event helpers, and first-pass state validation."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from typing import Any

from babel.model import HistoryEvent, LanguageState, Lexeme


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def state_payload(state: LanguageState) -> dict[str, Any]:
    return {
        "language_id": state.language_id,
        "name": state.name,
        "seed": state.seed,
        "kernel_version": state.kernel_version,
        "rng_algorithm": state.rng_algorithm,
        "sim_time": state.sim_time,
        "parent_state_id": state.parent_state_id,
        "phonemes": [asdict(item) for item in state.phonemes],
        "syllable_shape": state.syllable_shape,
        "morphology_type": state.morphology_type,
        "plural_suffix": state.plural_suffix,
        "basic_word_order": state.basic_word_order,
        "concepts": [asdict(item) for item in state.concepts],
        "lexicon": [asdict(item) for item in state.lexicon],
        "history_event_ids": [item.event_id for item in state.history],
    }


def state_digest(state: LanguageState) -> str:
    data = canonical_json(state_payload(state)).encode("utf-8")
    return "sha256:" + hashlib.sha256(data).hexdigest()


def event_digest(event: HistoryEvent) -> str:
    payload = asdict(event)
    payload.pop("event_id", None)
    data = canonical_json(payload).encode("utf-8")
    return "sha256:" + hashlib.sha256(data).hexdigest()


def validate_state(state: LanguageState) -> None:
    """Raise ValueError with a concrete diagnostic on an invalid state."""
    if state.seed < 0 or state.seed >= (1 << 64):
        raise ValueError("seed must be an unsigned 64-bit integer")
    if state.sim_time < 0:
        raise ValueError("simulation time cannot be negative")
    if not state.language_id or not state.name:
        raise ValueError("language ID and name must be non-empty")
    if state.syllable_shape not in {"(C)V", "CV", "V"}:
        raise ValueError(f"unsupported syllable shape {state.syllable_shape!r}")
    if state.morphology_type not in {
        "agglutinative",
        "fusional",
        "analytic",
        "polysynthetic",
        "isolating",
    }:
        raise ValueError(f"unsupported morphology type {state.morphology_type!r}")
    if state.basic_word_order not in {"SOV", "SVO", "VSO", "VOS", "OVS", "OSV"}:
        raise ValueError(f"unsupported basic word order {state.basic_word_order!r}")
    if state.plural_suffix is not None and not state.plural_suffix:
        raise ValueError("plural suffix cannot be empty")

    phoneme_symbols = [phoneme.symbol for phoneme in state.phonemes]
    if len(phoneme_symbols) != len(set(phoneme_symbols)):
        raise ValueError("phoneme inventory contains duplicate symbols")
    inventory = set(phoneme_symbols)

    concept_ids = [concept.concept_id for concept in state.concepts]
    if len(concept_ids) != len(set(concept_ids)):
        raise ValueError("concept IDs must be unique")
    concepts = {concept.concept_id: concept for concept in state.concepts}

    lexeme_ids = [lexeme.lexeme_id for lexeme in state.lexicon]
    if len(lexeme_ids) != len(set(lexeme_ids)):
        raise ValueError("lexeme IDs must be unique")
    for lexeme in state.lexicon:
        if lexeme.concept_id not in concepts:
            raise ValueError(
                f"lexeme {lexeme.lexeme_id} refers to unknown concept {lexeme.concept_id}"
            )
        if lexeme.part_of_speech != concepts[lexeme.concept_id].part_of_speech:
            raise ValueError(f"lexeme {lexeme.lexeme_id} has a part-of-speech mismatch")
        unknown = set(lexeme.form) - inventory
        if unknown:
            raise ValueError(f"lexeme {lexeme.lexeme_id} uses unknown phonemes: {sorted(unknown)}")

    last_time = -1
    event_ids: set[str] = set()
    for event in state.history:
        if event.logical_time < last_time:
            raise ValueError("history events must be ordered by non-decreasing logical time")
        if event.logical_time > state.sim_time:
            raise ValueError(f"event {event.event_id} occurs after current simulation time")
        if event.event_id in event_ids:
            raise ValueError(f"duplicate history event ID {event.event_id}")
        event_ids.add(event.event_id)
        if event.event_id != event_digest(event):
            raise ValueError(f"history event digest mismatch: {event.event_id}")
        last_time = event.logical_time

    verify_history_chain(state)


def verify_history_chain(state: LanguageState) -> None:
    """Reverse and replay supported events to verify the complete lineage."""
    if not state.history:
        if state.parent_state_id is not None:
            raise ValueError("a state without history cannot declare a parent state")
        return

    forms = {lexeme.lexeme_id: lexeme.form for lexeme in state.lexicon}
    for event in reversed(state.history):
        if event.event_type == "sound_change":
            seen: set[str] = set()
            for change in event.changes:
                if change.lexeme_id in seen:
                    raise ValueError(f"event {event.event_id} changes a lexeme more than once")
                seen.add(change.lexeme_id)
                if change.lexeme_id not in forms:
                    raise ValueError(
                        f"event {event.event_id} refers to unknown lexeme {change.lexeme_id}"
                    )
                if forms[change.lexeme_id] != change.after:
                    raise ValueError(
                        f"event {event.event_id} after-form does not match the descendant state"
                    )
                forms[change.lexeme_id] = change.before
        elif event.event_type == "time_advance":
            if event.changes:
                raise ValueError("time-advance events cannot modify language features")
        else:
            raise ValueError(f"unsupported history event type {event.event_type!r}")

    initial_lexicon = tuple(
        Lexeme(
            lexeme_id=lexeme.lexeme_id,
            form=forms[lexeme.lexeme_id],
            concept_id=lexeme.concept_id,
            part_of_speech=lexeme.part_of_speech,
            morphemes=lexeme.morphemes,
        )
        for lexeme in state.lexicon
    )
    current = LanguageState(
        language_id=state.language_id,
        name=state.name,
        seed=state.seed,
        kernel_version=state.kernel_version,
        rng_algorithm=state.rng_algorithm,
        sim_time=0,
        parent_state_id=None,
        phonemes=state.phonemes,
        syllable_shape=state.syllable_shape,
        concepts=state.concepts,
        lexicon=initial_lexicon,
        morphology_type=state.morphology_type,
        plural_suffix=state.plural_suffix,
        basic_word_order=state.basic_word_order,
    )

    for event in state.history:
        if event.logical_time <= current.sim_time:
            raise ValueError("history event times must strictly advance in this kernel version")
        if event.source_state_id != current.state_id:
            raise ValueError(f"history source chain is broken at event {event.event_id}")
        if event.event_type == "sound_change":
            current_forms = {lexeme.lexeme_id: lexeme.form for lexeme in current.lexicon}
            for change in event.changes:
                if current_forms.get(change.lexeme_id) != change.before:
                    raise ValueError(
                        f"event {event.event_id} before-form does not match its source state"
                    )
                current_forms[change.lexeme_id] = change.after
            next_lexicon = tuple(
                Lexeme(
                    lexeme_id=lexeme.lexeme_id,
                    form=current_forms[lexeme.lexeme_id],
                    concept_id=lexeme.concept_id,
                    part_of_speech=lexeme.part_of_speech,
                    morphemes=lexeme.morphemes,
                )
                for lexeme in current.lexicon
            )
        else:
            next_lexicon = current.lexicon
        current = LanguageState(
            language_id=current.language_id,
            name=current.name,
            seed=current.seed,
            kernel_version=current.kernel_version,
            rng_algorithm=current.rng_algorithm,
            sim_time=event.logical_time,
            parent_state_id=current.state_id,
            phonemes=current.phonemes,
            syllable_shape=current.syllable_shape,
            concepts=current.concepts,
            lexicon=next_lexicon,
            morphology_type=current.morphology_type,
            plural_suffix=current.plural_suffix,
            basic_word_order=current.basic_word_order,
            history=current.history + (event,),
        )

    if current.state_id != state.state_id:
        raise ValueError("replayed history does not reproduce the current language state")


def append_event(
    state: LanguageState,
    event: HistoryEvent,
    lexicon: tuple[Lexeme, ...] | None = None,
) -> LanguageState:
    if event.source_state_id != state.state_id:
        raise ValueError("event source does not match the input language state")
    if event.event_id != event_digest(event):
        raise ValueError("event ID is not the digest of its canonical payload")
    updated = LanguageState(
        language_id=state.language_id,
        name=state.name,
        seed=state.seed,
        kernel_version=state.kernel_version,
        rng_algorithm=state.rng_algorithm,
        sim_time=event.logical_time,
        parent_state_id=state.state_id,
        phonemes=state.phonemes,
        syllable_shape=state.syllable_shape,
        concepts=state.concepts,
        lexicon=state.lexicon if lexicon is None else lexicon,
        morphology_type=state.morphology_type,
        plural_suffix=state.plural_suffix,
        basic_word_order=state.basic_word_order,
        history=state.history + (event,),
    )
    validate_state(updated)
    return updated
