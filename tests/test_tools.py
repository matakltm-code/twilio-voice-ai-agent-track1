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
    schemas = tools.tool_schemas()
    names = {schema["name"] for schema in schemas}
    assert "check_availability" in names
    for schema in schemas:
        assert schema["description"].strip()
        assert schema["parameters"]["type"] == "object"
        assert "properties" in schema["parameters"]


def fake_schema(name):
    return {
        "name": name,
        "description": "A test tool.",
        "parameters": {"type": "object", "properties": {}},
    }


def tool_names():
    return {schema["name"] for schema in tools.tool_schemas()}


def test_new_business_tool_can_be_added_and_removed():
    tools.register_tool(fake_schema("say_hello"), lambda: "Hello there.")
    try:
        assert "say_hello" in tool_names()
        assert tools.dispatch("say_hello", {}) == "Hello there."
    finally:
        tools.unregister_tool("say_hello")
    assert "say_hello" not in tool_names()


def test_registered_tool_that_raises_gets_a_safe_sentence():
    def boom():
        raise RuntimeError("tool down")

    tools.register_tool(fake_schema("boom_tool"), boom)
    try:
        result = tools.dispatch("boom_tool", {})
    finally:
        tools.unregister_tool("boom_tool")
    assert result.strip()
    assert "traceback" not in result.lower()
    assert "runtimeerror" not in result.lower()
