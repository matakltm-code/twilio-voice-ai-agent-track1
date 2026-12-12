"""Tests for the business tools. Tools must never raise to the caller."""

from src import tools


def test_check_availability_returns_slots():
    result = tools.check_availability("2030-01-15", 2)
    assert isinstance(result, str)
    assert "2030-01-15" in result
    assert "09:00" in result


def test_check_availability_defaults_party_size():
    assert isinstance(tools.check_availability("2030-01-15"), str)


def test_bad_date_returns_a_safe_sentence():
    for bad in ["", "tomorrow", "2030-13-40", "15/01/2030", None]:
        result = tools.check_availability(bad, 2)
        assert isinstance(result, str)
        assert result.strip()
        assert "error" not in result.lower()


def test_past_date_is_refused_politely():
    result = tools.check_availability("2000-01-01", 2)
    assert isinstance(result, str)
    assert "2000-01-01" not in result or "future" in result.lower()


def test_bad_party_size_is_refused_politely():
    for size in [0, -3, 99, "many", None]:
        result = tools.check_availability("2030-01-15", size)
        assert isinstance(result, str)
        assert result.strip()
        assert "error" not in result.lower()


def test_dispatch_runs_a_known_tool():
    result = tools.dispatch("check_availability", {"date": "2030-01-15", "party_size": 2})
    assert "2030-01-15" in result


def test_dispatch_unknown_tool_returns_safe_sentence():
    result = tools.dispatch("delete_everything", {})
    assert isinstance(result, str)
    assert "error" not in result.lower()
    assert result.strip()


def test_dispatch_handles_none_args():
    assert isinstance(tools.dispatch("check_availability", None), str)


def test_tool_schemas_are_valid():
    names = {schema["name"] for schema in tools.TOOL_SCHEMAS}
    assert "check_availability" in names
    for schema in tools.TOOL_SCHEMAS:
        assert schema["description"].strip()
        assert schema["parameters"]["type"] == "object"
        assert "properties" in schema["parameters"]
