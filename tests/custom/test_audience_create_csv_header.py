"""Audience.create must name the phone column in the CSV header after phone_number_column_name.

The form field ``phoneNumberColumnName`` tells the API which CSV column holds the phone
number, so the uploaded header has to contain that exact column. No network: ``requests.post``
is patched.
"""

import csv
import io
from unittest.mock import MagicMock, patch

from smallestai.atoms.helpers import Audience


def _create(**kwargs):
    with patch("smallestai.atoms.helpers.audience.requests.post") as post:
        post.return_value = MagicMock(json=MagicMock(return_value={"status": True}))
        Audience(base_url="https://api.example/atoms/v1", api_key="sk_test").create(name="A", **kwargs)
    _, call = post.call_args
    _, content, _ = call["files"]["file"]
    rows = list(csv.reader(io.StringIO(content.decode("utf-8"))))
    return rows, call["data"]


def test_default_column_name_keeps_header_and_form_field():
    rows, data = _create(phone_numbers=["+1555"])
    assert rows == [["firstName", "lastName", "phoneNumber"], ["User", "1", "+1555"]]
    assert data["phoneNumberColumnName"] == "phoneNumber"


def test_custom_column_name_is_used_in_csv_header_and_form_field():
    rows, data = _create(phone_numbers=["+1555"], phone_number_column_name="mobile")
    assert rows[0] == ["firstName", "lastName", "mobile"]
    assert rows[1] == ["User", "1", "+1555"]
    assert data["phoneNumberColumnName"] == "mobile"


def test_names_and_column_name_with_commas_are_quoted():
    rows, _ = _create(
        phone_numbers=["+1555"],
        names=[("Doe, Jr.", 'O"Neil')],
        phone_number_column_name="phone, mobile",
    )
    assert rows == [["firstName", "lastName", "phone, mobile"], ["Doe, Jr.", 'O"Neil', "+1555"]]
