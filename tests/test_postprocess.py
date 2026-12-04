import os

from backend.postprocess import extract_information, extract_information1
from backend.utils import create_dirs, file_exists, read_yaml


def test_extract_pan_information():
    text = "NAME : Raj Kumar | FATHER'S NAME : Mohan Kumar | DOB : 10/05/1994 | ABCDE1234F"

    result = extract_information(text)

    assert result["ID"] == "ABCDE1234F"
    assert result["Name"] == "Raj Kumar"
    assert result["Father's Name"] == "Mohan Kumar"
    assert result["DOB"].strftime("%d/%m/%Y") == "10/05/1994"
    assert result["ID Type"] == "PAN"


def test_extract_aadhaar_information():
    text = "Raj Kumar | Male | DOB : 10/05/1994 | 1234 5678 9012"

    result = extract_information1(text)

    assert result["ID"] == "123456789012"
    assert result["Name"] == "Raj Kumar"
    assert result["Gender"] == "Male"
    assert result["DOB"].strftime("%d/%m/%Y") == "10/05/1994"
    assert result["ID Type"] == "AADHAAR"


def test_file_exists(tmp_path):
    file_path = tmp_path / "sample.txt"
    file_path.write_text("test", encoding="utf-8")

    assert file_exists(str(file_path)) is True
    assert file_exists(str(tmp_path / "missing.txt")) is False


def test_read_yaml(tmp_path):
    yaml_path = tmp_path / "config.yaml"
    yaml_path.write_text("name: identity-verification\nport: 8000\n", encoding="utf-8")

    assert read_yaml(str(yaml_path)) == {
        "name": "identity-verification",
        "port": 8000,
    }


def test_create_dirs(tmp_path):
    target = tmp_path / "nested" / "directory"

    create_dirs([str(target)])

    assert os.path.isdir(target)


def test_extract_pan_returns_empty_values_for_unknown_text():
    result = extract_information("unrecognized document text")

    assert result == {
        "ID": "",
        "Name": "",
        "Father's Name": "",
        "DOB": None,
        "ID Type": "PAN",
    }


def test_extract_aadhaar_returns_empty_values_for_unknown_text():
    result = extract_information1("unrecognized document text")

    assert result == {
        "ID": "",
        "Name": "",
        "Gender": "",
        "DOB": None,
        "ID Type": "AADHAAR",
    }
