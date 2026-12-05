import pytest

from babel.rng import DeterministicRng


def test_splitmix64_v1_golden_vector() -> None:
    rng = DeterministicRng(0)
    assert [rng.next_u64() for _ in range(3)] == [
        16294208416658607535,
        7960286522194355700,
        487617019471545679,
    ]
    assert rng.algorithm == "splitmix64-babel-v1"


def test_randbelow_rejects_invalid_bounds() -> None:
    rng = DeterministicRng(10)
    with pytest.raises(ValueError, match="bound"):
        rng.randbelow(0)
    with pytest.raises(ValueError, match="bound"):
        rng.randbelow(1 << 65)


def test_seed_validation_is_explicit() -> None:
    with pytest.raises(ValueError, match="seed"):
        DeterministicRng(-1)
    with pytest.raises(TypeError, match="integer"):
        DeterministicRng(True)
