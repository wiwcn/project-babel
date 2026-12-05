"""Strict parser and type checker for the first executable Babel DSL subset."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import NoReturn, cast

from babel.evolution import PlannedSoundChange
from babel.kernel import SUPPORTED_CONSONANTS, SUPPORTED_VOWELS, generate_language
from babel.model import LanguageState, SoundChange


class BabelDSLError(ValueError):
    """A DSL diagnostic with a stable source line and error code."""

    def __init__(self, line: int, code: str, message: str) -> None:
        self.line = line
        self.code = code
        self.message = message
        super().__init__(f"line {line}: {code}: {message}")


@dataclass(frozen=True, slots=True)
class RuleDefinition:
    year: int
    priority: int
    rule: SoundChange


@dataclass(frozen=True, slots=True)
class LanguageDefinition:
    name: str
    version: str
    consonants: tuple[str, ...]
    vowels: tuple[str, ...]
    syllable_shape: str
    morphology_type: str
    plural_suffix: str | None
    basic_word_order: str
    rules: tuple[RuleDefinition, ...]

    def instantiate(self, seed: int) -> LanguageState:
        """Create a starter state from this definition and an explicit seed."""
        return generate_language(
            seed,
            name=self.name,
            consonants=self.consonants,
            vowels=self.vowels,
            syllable_shape=self.syllable_shape,
            morphology_type=self.morphology_type,
            plural_suffix=self.plural_suffix,
            basic_word_order=self.basic_word_order,
        )

    def compile_plan(self) -> tuple[PlannedSoundChange, ...]:
        return tuple(PlannedSoundChange(item.year, item.rule) for item in self.rules)


_LANGUAGE = re.compile(r"^LANGUAGE\s+([A-Za-z][A-Za-z0-9_-]*)\s+VERSION\s+(\d+\.\d+)$", re.I)
_BLOCK = re.compile(r"^(PHONOLOGY|MORPHOLOGY|SYNTAX|EVOLUTION)\s*\{$", re.I)
_RULE = re.compile(
    r"^RULE\s+([A-Za-z][A-Za-z0-9_.-]*)(?:\s+PRIORITY\s+(-?\d+))?\s+AT\s+(\d+)\s*\{$",
    re.I,
)
_ASSIGNMENT = re.compile(r"^([A-Z_]+)\s*:\s*(.*?)\s*$", re.I)
_SOUND_CHANGE = re.compile(r"^SOUND_CHANGE\s+(\S+)\s*->\s*(\S+)\s*/\s*(.*?)\s*$", re.I)


def _fail(line: int, code: str, message: str) -> NoReturn:
    raise BabelDSLError(line, code, message)


def _parse_probability(value: str, line: int) -> tuple[int, int]:
    try:
        if "/" in value:
            numerator_text, denominator_text = value.split("/", maxsplit=1)
            if not numerator_text.isdigit() or not denominator_text.isdigit():
                _fail(line, "E_PROBABILITY", "fraction probability must be N/D")
            fraction = Fraction(int(numerator_text), int(denominator_text))
        else:
            fraction = Fraction(Decimal(value))
    except (InvalidOperation, ValueError, ZeroDivisionError):
        _fail(line, "E_PROBABILITY", f"invalid probability {value!r}")
    if fraction < 0 or fraction > 1 or fraction.denominator > (1 << 64):
        _fail(line, "E_PROBABILITY", "probability must be within [0, 1] and fit the PRNG bound")
    return fraction.numerator, fraction.denominator


def parse_dsl(source: str) -> LanguageDefinition:
    """Parse a deliberately small strict subset of Babel DSL version 0.1.

    Unknown statements and declarations fail closed. Comments begin with '#'.
    Only the explicitly supported inventory, syllable shapes, morphology types,
    word orders, and scheduled sound-change rules are accepted.
    """
    language_name: str | None = None
    version: str | None = None
    current_block: str | None = None
    seen_blocks: set[str] = set()
    values: dict[str, dict[str, object]] = {
        "PHONOLOGY": {},
        "MORPHOLOGY": {},
        "SYNTAX": {},
    }
    rules: list[RuleDefinition] = []
    rule_ids: set[str] = set()
    rule_years: set[int] = set()
    current_rule: dict[str, object] | None = None
    current_rule_line = 0
    meaningful_lines = 0

    for line_number, raw in enumerate(source.splitlines(), start=1):
        line = raw.split("#", maxsplit=1)[0].strip()
        if not line:
            continue
        meaningful_lines += 1

        if current_rule is not None:
            if line == "}":
                rule = current_rule
                if "change" not in rule:
                    _fail(current_rule_line, "E_RULE", "rule requires exactly one SOUND_CHANGE")
                definition = RuleDefinition(
                    year=cast(int, rule["year"]),
                    priority=cast(int, rule["priority"]),
                    rule=SoundChange(
                        rule_id=str(rule["id"]),
                        target=str(rule["target"]),
                        replacement=str(rule["replacement"]),
                        left_context=cast(tuple[str, ...], rule["left_context"]),
                        right_context=cast(tuple[str, ...], rule["right_context"]),
                        probability_numerator=cast(int, rule["probability_numerator"]),
                        probability_denominator=cast(int, rule["probability_denominator"]),
                        priority=cast(int, rule["priority"]),
                    ),
                )
                rules.append(definition)
                current_rule = None
                continue

            sound_match = _SOUND_CHANGE.fullmatch(line)
            if sound_match:
                if "change" in current_rule:
                    _fail(line_number, "E_DUPLICATE", "a rule may contain only one SOUND_CHANGE")
                target, replacement, context = sound_match.groups()
                if context.count("_") != 1:
                    _fail(
                        line_number, "E_CONTEXT", "sound-change context must contain one '_' marker"
                    )
                left_text, right_text = context.split("_", maxsplit=1)
                current_rule.update(
                    {
                        "change": True,
                        "target": target,
                        "replacement": replacement,
                        "left_context": tuple(left_text.split()),
                        "right_context": tuple(right_text.split()),
                    }
                )
                continue

            probability_match = re.fullmatch(r"PROBABILITY\s+(\S+)", line, flags=re.I)
            if probability_match:
                if current_rule.get("probability_declared", False):
                    _fail(line_number, "E_DUPLICATE", "PROBABILITY may be declared only once")
                numerator, denominator = _parse_probability(probability_match.group(1), line_number)
                current_rule["probability_numerator"] = numerator
                current_rule["probability_denominator"] = denominator
                current_rule["probability_declared"] = True
                continue

            _fail(line_number, "E_RULE", f"unrecognized rule statement {line!r}")

        if current_block == "EVOLUTION":
            if line == "}":
                current_block = None
                continue
            rule_match = _RULE.fullmatch(line)
            if rule_match:
                rule_id, priority_text, year_text = rule_match.groups()
                year = int(year_text)
                priority = int(priority_text or 0)
                if rule_id in rule_ids:
                    _fail(line_number, "E_DUPLICATE", f"duplicate rule ID {rule_id!r}")
                if year in rule_years:
                    _fail(
                        line_number, "E_SCHEDULE", "only one rule per year is supported in DSL 0.1"
                    )
                rule_ids.add(rule_id)
                rule_years.add(year)
                current_rule_line = line_number
                current_rule = {
                    "id": rule_id,
                    "year": year,
                    "priority": priority,
                    "probability_numerator": 1,
                    "probability_denominator": 1,
                }
                continue
            _fail(line_number, "E_EVOLUTION", f"expected RULE declaration or '}}', got {line!r}")

        if current_block is not None:
            if line == "}":
                current_block = None
                continue
            assignment = _ASSIGNMENT.fullmatch(line)
            if assignment is None:
                _fail(line_number, "E_DECLARATION", f"expected a field assignment, got {line!r}")
            key, value = assignment.groups()
            key = key.upper()
            if key in values[current_block]:
                _fail(line_number, "E_DUPLICATE", f"duplicate {key} declaration")
            if current_block == "PHONOLOGY" and key in {"CONSONANTS", "VOWELS"}:
                values[current_block][key] = tuple(value.split())
            elif current_block == "PHONOLOGY" and key == "SYLLABLE":
                values[current_block][key] = value
            elif current_block == "MORPHOLOGY" and key == "TYPE":
                values[current_block][key] = value.lower()
            elif current_block == "MORPHOLOGY" and key == "PLURAL":
                plural_match = re.fullmatch(r"suffix\s+(\"(?:[^\"\\]|\\.)*\")", value, flags=re.I)
                if plural_match is None:
                    _fail(line_number, "E_MORPHOLOGY", 'PLURAL must use: suffix "text"')
                try:
                    suffix = json.loads(plural_match.group(1))
                except json.JSONDecodeError as error:
                    _fail(line_number, "E_MORPHOLOGY", f"invalid suffix string: {error.msg}")
                values[current_block][key] = suffix
            elif current_block == "SYNTAX" and key == "ORDER":
                values[current_block][key] = value.upper()
            else:
                _fail(line_number, "E_UNKNOWN_FIELD", f"unknown {current_block} field {key!r}")
            continue

        language_match = _LANGUAGE.fullmatch(line)
        if language_match:
            if language_name is not None or meaningful_lines != 1:
                _fail(
                    line_number,
                    "E_LANGUAGE",
                    "LANGUAGE declaration must appear once at the beginning",
                )
            language_name, version = language_match.groups()
            if version != "0.1":
                _fail(line_number, "E_VERSION", f"unsupported DSL version {version!r}")
            continue

        block_match = _BLOCK.fullmatch(line)
        if block_match:
            if language_name is None:
                _fail(line_number, "E_LANGUAGE", "LANGUAGE declaration must precede all blocks")
            block = block_match.group(1).upper()
            if block in seen_blocks:
                _fail(line_number, "E_DUPLICATE", f"duplicate {block} block")
            seen_blocks.add(block)
            current_block = block
            continue

        _fail(line_number, "E_SYNTAX", f"unexpected top-level statement {line!r}")

    if current_rule is not None:
        _fail(current_rule_line, "E_UNCLOSED", "rule block is not closed")
    if current_block is not None:
        _fail(meaningful_lines or 1, "E_UNCLOSED", f"{current_block} block is not closed")
    if language_name is None or version is None:
        _fail(1, "E_LANGUAGE", "missing LANGUAGE declaration")
    for block in ("PHONOLOGY", "MORPHOLOGY", "SYNTAX"):
        if block not in seen_blocks:
            _fail(1, "E_REQUIRED", f"missing {block} block")

    phonology = values["PHONOLOGY"]
    consonants = phonology.get("CONSONANTS")
    vowels = phonology.get("VOWELS")
    syllable_shape = phonology.get("SYLLABLE")
    if not consonants or not vowels or not syllable_shape:
        _fail(1, "E_REQUIRED", "PHONOLOGY requires CONSONANTS, VOWELS, and SYLLABLE")
    assert isinstance(consonants, tuple) and isinstance(vowels, tuple)
    if len(set(consonants)) != len(consonants) or len(set(vowels)) != len(vowels):
        _fail(1, "E_DUPLICATE", "phoneme inventories cannot contain duplicates")
    if set(consonants) & set(vowels):
        _fail(1, "E_INVENTORY", "a phoneme cannot be both a consonant and a vowel")
    unsupported = (set(consonants) - SUPPORTED_CONSONANTS) | (set(vowels) - SUPPORTED_VOWELS)
    if unsupported:
        _fail(1, "E_INVENTORY", f"phonemes lack v0.1 feature definitions: {sorted(unsupported)}")
    if syllable_shape not in {"(C)V", "CV", "V"}:
        _fail(1, "E_SYLLABLE", f"unsupported v0.1 syllable shape {syllable_shape!r}")

    morphology = values["MORPHOLOGY"]
    morphology_type = morphology.get("TYPE")
    plural_suffix = morphology.get("PLURAL")
    allowed_morphologies = {"agglutinative", "fusional", "analytic", "polysynthetic", "isolating"}
    if morphology_type not in allowed_morphologies:
        _fail(1, "E_MORPHOLOGY", f"TYPE must be one of {sorted(allowed_morphologies)}")
    if plural_suffix is not None:
        if not isinstance(plural_suffix, str) or not plural_suffix:
            _fail(1, "E_MORPHOLOGY", "plural suffix must be a non-empty string")
        if any(char not in set(consonants + vowels) for char in plural_suffix):
            _fail(
                1, "E_MORPHOLOGY", "plural suffix contains a symbol outside the phoneme inventory"
            )

    word_order = values["SYNTAX"].get("ORDER")
    if word_order not in {"SOV", "SVO", "VSO", "VOS", "OVS", "OSV"}:
        _fail(1, "E_SYNTAX", "ORDER must be one of SOV, SVO, VSO, VOS, OVS, OSV")

    inventory = set(consonants + vowels)
    checked_rules: list[RuleDefinition] = []
    for definition in rules:
        sound_change = definition.rule
        used = {sound_change.target, sound_change.replacement}
        used.update(sound_change.left_context)
        used.update(sound_change.right_context)
        if not used <= inventory:
            _fail(1, "E_RULE_TYPE", f"rule {sound_change.rule_id!r} references undeclared phonemes")
        checked_rules.append(definition)

    return LanguageDefinition(
        name=language_name,
        version=version,
        consonants=consonants,
        vowels=vowels,
        syllable_shape=str(syllable_shape),
        morphology_type=str(morphology_type),
        plural_suffix=plural_suffix if isinstance(plural_suffix, str) else None,
        basic_word_order=str(word_order),
        rules=tuple(
            sorted(checked_rules, key=lambda item: (item.year, item.priority, item.rule.rule_id))
        ),
    )
