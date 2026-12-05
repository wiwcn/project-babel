"""Typed immutable domain objects for the first BABEL kernel slice."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TypeAlias

Feature: TypeAlias = tuple[str, str]


@dataclass(frozen=True, slots=True, order=True)
class Phoneme:
    symbol: str
    features: tuple[Feature, ...]

    def __post_init__(self) -> None:
        if not self.symbol or any(char.isspace() for char in self.symbol):
            raise ValueError("phoneme symbol must be non-empty and contain no whitespace")
        if tuple(sorted(self.features)) != self.features:
            raise ValueError("phoneme features must be sorted by feature name and value")
        if len({name for name, _ in self.features}) != len(self.features):
            raise ValueError("phoneme feature names must be unique")


@dataclass(frozen=True, slots=True)
class Concept:
    concept_id: str
    part_of_speech: str

    def __post_init__(self) -> None:
        if not self.concept_id.startswith("concept."):
            raise ValueError("concept IDs must use the 'concept.' namespace")
        if not self.part_of_speech:
            raise ValueError("part_of_speech cannot be empty")


@dataclass(frozen=True, slots=True)
class Lexeme:
    lexeme_id: str
    form: tuple[str, ...]
    concept_id: str
    part_of_speech: str
    morphemes: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.lexeme_id or not self.form:
            raise ValueError("lexeme ID and phonological form must be non-empty")
        if not self.morphemes:
            raise ValueError("a lexeme must identify at least one morpheme")


@dataclass(frozen=True, slots=True)
class LexemeChange:
    lexeme_id: str
    before: tuple[str, ...]
    after: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class HistoryEvent:
    event_id: str
    event_type: str
    logical_time: int
    rule_id: str
    source_state_id: str
    changes: tuple[LexemeChange, ...]
    parameters: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, slots=True)
class LanguageState:
    language_id: str
    name: str
    seed: int
    kernel_version: str
    rng_algorithm: str
    sim_time: int
    parent_state_id: str | None
    phonemes: tuple[Phoneme, ...]
    syllable_shape: str
    concepts: tuple[Concept, ...]
    lexicon: tuple[Lexeme, ...]
    morphology_type: str = "agglutinative"
    plural_suffix: str | None = None
    basic_word_order: str = "SOV"
    history: tuple[HistoryEvent, ...] = ()

    @property
    def state_id(self) -> str:
        """Content-derived state ID; implementation lives in history.py."""
        from babel.history import state_digest

        return state_digest(self)


@dataclass(frozen=True, slots=True)
class SoundChange:
    rule_id: str
    target: str
    replacement: str
    left_context: tuple[str, ...] = ()
    right_context: tuple[str, ...] = ()
    probability_numerator: int = 1
    probability_denominator: int = 1
    priority: int = 0

    def __post_init__(self) -> None:
        if not self.rule_id:
            raise ValueError("rule_id cannot be empty")
        if not self.target or not self.replacement:
            raise ValueError("sound change target and replacement cannot be empty")
        if self.probability_denominator <= 0:
            raise ValueError("probability denominator must be positive")
        if not 0 <= self.probability_numerator <= self.probability_denominator:
            raise ValueError("probability must satisfy 0 <= numerator <= denominator")
