"""Small, explicitly specified deterministic PRNG primitives for BABEL.

This is a project-owned SplitMix64 stream. The algorithm and output are stable
for this module version; callers must not use Python's randomized hash() as input.
"""

from __future__ import annotations

_MASK64 = (1 << 64) - 1
_ALGORITHM = "splitmix64-babel-v1"


class DeterministicRng:
    """SplitMix64 generator with unbiased bounded integer sampling."""

    __slots__ = ("_state",)

    def __init__(self, seed: int) -> None:
        if not isinstance(seed, int) or isinstance(seed, bool):
            raise TypeError("seed must be an integer")
        if seed < 0 or seed > _MASK64:
            raise ValueError("seed must be in [0, 2**64 - 1]")
        self._state = seed

    @property
    def algorithm(self) -> str:
        return _ALGORITHM

    @property
    def state(self) -> int:
        """Current internal stream state, useful for explicit checkpoints."""
        return self._state

    def next_u64(self) -> int:
        """Return the next unsigned 64-bit output."""
        self._state = (self._state + 0x9E3779B97F4A7C15) & _MASK64
        z = self._state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & _MASK64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & _MASK64
        return (z ^ (z >> 31)) & _MASK64

    def randbelow(self, bound: int) -> int:
        """Sample uniformly from range(bound) using rejection sampling."""
        if not isinstance(bound, int) or isinstance(bound, bool):
            raise TypeError("bound must be an integer")
        if bound <= 0 or bound > (1 << 64):
            raise ValueError("bound must be in [1, 2**64]")
        limit = (1 << 64) - ((1 << 64) % bound)
        while True:
            value = self.next_u64()
            if value < limit:
                return value % bound

    def chance(self, numerator: int, denominator: int) -> bool:
        """Return a reproducible Bernoulli result without floating-point math."""
        if denominator <= 0 or numerator < 0 or numerator > denominator:
            raise ValueError("require 0 <= numerator <= denominator and denominator > 0")
        return self.randbelow(denominator) < numerator

    def choice(self, values: tuple[str, ...] | list[str]) -> str:
        if not values:
            raise ValueError("cannot choose from an empty sequence")
        return values[self.randbelow(len(values))]

    def shuffle(self, values: list[str]) -> None:
        """In-place Fisher-Yates shuffle; ordering is part of the algorithm."""
        for index in range(len(values) - 1, 0, -1):
            other = self.randbelow(index + 1)
            values[index], values[other] = values[other], values[index]

    def sample(self, values: tuple[str, ...] | list[str], count: int) -> tuple[str, ...]:
        if count < 0 or count > len(values):
            raise ValueError("sample count must be between zero and input length")
        copy = list(values)
        self.shuffle(copy)
        return tuple(copy[:count])
