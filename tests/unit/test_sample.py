import pytest

from retailpulse.contract import COLUMNS
from retailpulse.sample import generate


def test_repeatable_sample(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    generate(a)
    generate(b)
    for table in COLUMNS:
        name = f"{table}.csv"
        assert (a / name).read_bytes() == (b / name).read_bytes()
    with pytest.raises(FileExistsError):
        generate(a)
