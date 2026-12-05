"""Deterministic bootstrap for a small, typed proto-language state."""

from __future__ import annotations

from babel.history import validate_state
from babel.model import Concept, LanguageState, Lexeme, Phoneme
from babel.rng import DeterministicRng

KERNEL_VERSION = "babel-kernel-0.1.0"

_CONSONANT_FEATURES = {
    "p": (("manner", "stop"), ("place", "bilabial"), ("voice", "voiceless")),
    "t": (("manner", "stop"), ("place", "alveolar"), ("voice", "voiceless")),
    "k": (("manner", "stop"), ("place", "velar"), ("voice", "voiceless")),
    "m": (("manner", "nasal"), ("place", "bilabial"), ("voice", "voiced")),
    "n": (("manner", "nasal"), ("place", "alveolar"), ("voice", "voiced")),
    "s": (("manner", "fricative"), ("place", "alveolar"), ("voice", "voiceless")),
    "l": (("manner", "approximant"), ("place", "alveolar"), ("voice", "voiced")),
    "w": (("manner", "approximant"), ("place", "labial"), ("voice", "voiced")),
}
_VOWEL_FEATURES = {
    "a": (("height", "open"), ("backness", "central"), ("rounding", "unrounded")),
    "e": (("height", "mid"), ("backness", "front"), ("rounding", "unrounded")),
    "i": (("height", "close"), ("backness", "front"), ("rounding", "unrounded")),
    "o": (("height", "mid"), ("backness", "back"), ("rounding", "rounded")),
    "u": (("height", "close"), ("backness", "back"), ("rounding", "rounded")),
}
_DEFAULT_CONCEPTS = (
    ("water", "noun"),
    ("fire", "noun"),
    ("stone", "noun"),
    ("sun", "noun"),
    ("moon", "noun"),
    ("person", "noun"),
    ("child", "noun"),
    ("eat", "verb"),
    ("drink", "verb"),
    ("see", "verb"),
    ("go", "verb"),
    ("large", "adjective"),
    ("small", "adjective"),
)


def generate_language(seed: int, name: str | None = None) -> LanguageState:
    """Build a reproducible starter language from one unsigned 64-bit seed.

    This is a bootstrap fixture, not a claim that the complete language is
    typologically realistic. Its inventory and templates are intentionally small.
    """
    rng = DeterministicRng(seed)
    consonant_symbols = rng.sample(tuple(_CONSONANT_FEATURES), 5)
    vowel_symbols = rng.sample(tuple(_VOWEL_FEATURES), 3)
    phonemes = tuple(
        sorted(
            [
                Phoneme(symbol, tuple(sorted(_CONSONANT_FEATURES[symbol])))
                for symbol in consonant_symbols
            ]
            + [Phoneme(symbol, tuple(sorted(_VOWEL_FEATURES[symbol]))) for symbol in vowel_symbols],
            key=lambda item: item.symbol,
        )
    )
    consonants = tuple(symbol for symbol in consonant_symbols)
    vowels = tuple(symbol for symbol in vowel_symbols)

    concepts = tuple(Concept(f"concept.{concept}", pos) for concept, pos in _DEFAULT_CONCEPTS)
    lexicon: list[Lexeme] = []
    for index, concept in enumerate(concepts):
        syllable_count = 1 + rng.randbelow(2)
        form: list[str] = []
        for _ in range(syllable_count):
            if rng.chance(3, 4):
                form.append(rng.choice(consonants))
            form.append(rng.choice(vowels))
        lexeme_id = f"lexeme.{concept.concept_id.removeprefix('concept.')}"
        lexicon.append(
            Lexeme(
                lexeme_id=lexeme_id,
                form=tuple(form),
                concept_id=concept.concept_id,
                part_of_speech=concept.part_of_speech,
                morphemes=(f"morpheme.root.{index:04d}",),
            )
        )

    state = LanguageState(
        language_id=f"language.{seed:016x}",
        name=name or f"Proto-Babel-{seed:016x}",
        seed=seed,
        kernel_version=KERNEL_VERSION,
        rng_algorithm=rng.algorithm,
        sim_time=0,
        parent_state_id=None,
        phonemes=phonemes,
        syllable_shape="(C)V",
        concepts=concepts,
        lexicon=tuple(lexicon),
    )
    validate_state(state)
    return state
