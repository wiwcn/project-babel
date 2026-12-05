"""Small event-driven plan runner; it schedules declared events, not yearly ticks."""

from __future__ import annotations

from dataclasses import dataclass, replace

from babel.history import append_event, event_digest, validate_state
from babel.model import HistoryEvent, LanguageState, SoundChange
from babel.phonology import apply_sound_change


@dataclass(frozen=True, slots=True)
class PlannedSoundChange:
    year: int
    rule: SoundChange

    def __post_init__(self) -> None:
        if not isinstance(self.year, int) or isinstance(self.year, bool) or self.year < 0:
            raise ValueError("scheduled year must be a non-negative integer")


@dataclass(frozen=True, slots=True)
class SimulationReport:
    initial_state_id: str
    final_state: LanguageState
    requested_until_year: int
    applied_rule_ids: tuple[str, ...]


def simulate(
    state: LanguageState,
    plan: tuple[PlannedSoundChange, ...] | list[PlannedSoundChange],
    until_year: int,
) -> SimulationReport:
    """Execute explicit sound-change events in a stable total order.

    Each scheduled rule currently occupies a distinct year. This restriction
    avoids underspecified same-time interactions; callers can encode an ordered
    chain at adjacent logical years until phase-level scheduling is implemented.
    """
    validate_state(state)
    if not isinstance(until_year, int) or isinstance(until_year, bool):
        raise TypeError("until_year must be an integer")
    if until_year < state.sim_time:
        raise ValueError("until_year cannot precede the current state time")

    ordered = sorted(plan, key=lambda item: (item.year, item.rule.priority, item.rule.rule_id))
    years = [item.year for item in ordered]
    if len(years) != len(set(years)):
        raise ValueError("only one scheduled rule per year is supported in this version")
    for item in ordered:
        if item.year <= state.sim_time:
            raise ValueError("scheduled rules must occur after the current simulation time")
        if item.year > until_year:
            raise ValueError(f"rule {item.rule.rule_id} is scheduled after until_year")

    initial_state_id = state.state_id
    current = state
    applied: list[str] = []
    for item in ordered:
        current = apply_sound_change(current, item.rule, item.year)
        applied.append(item.rule.rule_id)

    if current.sim_time < until_year:
        event = HistoryEvent(
            event_id="",
            event_type="time_advance",
            logical_time=until_year,
            rule_id="system.time-advance.v1",
            source_state_id=current.state_id,
            changes=(),
            parameters=(("from_year", str(current.sim_time)), ("to_year", str(until_year))),
        )
        event = replace(event, event_id=event_digest(event))
        current = append_event(current, event)

    validate_state(current)
    return SimulationReport(initial_state_id, current, until_year, tuple(applied))
