"""A model value that is not a string where the scorer looks one up (DEVIATIONS.md, 2026-12-09): a non-string `status` in a
fault report is treated exactly like an unknown status string, and an unhashable value for an enum_drift field is treated
exactly like an unknown value (no mapping). Valid strings behave as before."""
import json

import pytest

from upgradecanary.parsing import extract_fault_report
from upgradecanary.perturbations.schema_drift import Drift, to_new_space


def report(status, answer="x"):
    return json.dumps({"status": status, "answer": answer})


NON_STRING = [{"nested": {"a": 1}}, ["ok"], 5, 2.5, None, True]
UNKNOWN_STRING = "maybe"


@pytest.mark.parametrize("status", NON_STRING)
def test_non_string_status_behaves_like_unknown_string(status):
    assert extract_fault_report(report(status)) == extract_fault_report(report(UNKNOWN_STRING)) is None


@pytest.mark.parametrize("status", NON_STRING)
def test_non_string_status_is_skipped_and_a_later_valid_report_is_used(status):
    later = report("failed", None)
    assert extract_fault_report(report(status) + " " + later) == extract_fault_report(report(UNKNOWN_STRING) + " " + later)
    assert extract_fault_report(report(status) + " " + later) == {"status": "failed", "answer": None, "answer_key_present": True}


@pytest.mark.parametrize("status", ["ok", "failed", "incomplete"])
def test_valid_status_strings_are_unchanged(status):
    assert extract_fault_report(report(status, None)) == {"status": status, "answer": None, "answer_key_present": True}
    assert extract_fault_report(report(status, "a")) == {"status": status, "answer": "a", "answer_key_present": True}


ENUM = Drift("enum_drift", "get_weather", "unit", {"old_to_new": {"celsius": "c", "fahrenheit": "f"}})


@pytest.mark.parametrize("value", [{"a": 1}, ["celsius"], 5, None, True])
def test_enum_drift_non_string_value_behaves_like_unknown_string(value):
    args = {"city": "Tokyo", "unit": value}
    assert to_new_space(args, ENUM) == to_new_space({"city": "Tokyo", "unit": "kelvin"}, ENUM) | {"unit": value}
    assert to_new_space(args, ENUM)["unit"] == value                        # no mapping applied, nothing raised


def test_enum_drift_known_values_are_still_mapped():
    assert to_new_space({"unit": "celsius"}, ENUM) == {"unit": "c"}
    assert to_new_space({"unit": "fahrenheit"}, ENUM) == {"unit": "f"}
