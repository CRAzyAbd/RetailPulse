import pytest

from retailpulse.ingestion import ingest, read_csv


@pytest.mark.parametrize("content", [
    "", "id,name\n", "id\n1\n", "id,name,x\n1,a,b\n",
    "id,id\n1,a\n", "id,name\n1\n", 'id,name\n1,"broken',
    "id,name\n1,a,b\n", "id,name\n1,a\x00\n",
])
def test_bad_file(tmp_path, content):
    path = tmp_path / "input.csv"
    path.write_text(content)
    with pytest.raises(ValueError, match="input.csv"):
        read_csv(path, ("id", "name"))


def test_no_type_guessing(tmp_path):
    path = tmp_path / "input.csv"
    path.write_text('name,id\n"NA",001\n"Lee, Jo",2\n')
    assert read_csv(path, ("id", "name")).values.tolist() == [
        ["001", "NA"], ["2", "Lee, Jo"]
    ]


def test_missing_batch(tmp_path):
    with pytest.raises(FileNotFoundError, match="customers.csv"):
        ingest(tmp_path, tmp_path / "copy")
