"""Tests for per-call session state keyed by Call SID."""

import pytest

from src.session import SessionStore


def test_create_and_get_session():
    store = SessionStore()
    session = store.create("CA123")
    assert session.call_sid == "CA123"
    assert store.get("CA123") is session
    assert store.active_count() == 1


def test_create_is_idempotent_and_keeps_history():
    store = SessionStore()
    first = store.create("CA123")
    first.add_turn("user", "hello")
    again = store.create("CA123")
    assert again is first
    assert first.history == [{"role": "user", "text": "hello"}]
    assert store.active_count() == 1


def test_empty_call_sid_is_rejected():
    store = SessionStore()
    with pytest.raises(ValueError):
        store.create("")
    with pytest.raises(ValueError):
        store.create("   ")


def test_remove_cleans_up_and_is_idempotent():
    store = SessionStore()
    store.create("CA123")
    assert store.remove("CA123") is True
    assert store.remove("CA123") is False
    assert store.get("CA123") is None
    assert store.active_count() == 0


def test_get_or_create_returns_existing():
    store = SessionStore()
    session = store.create("CA1")
    assert store.get_or_create("CA1") is session
    assert store.get_or_create("CA2").call_sid == "CA2"


def test_language_must_be_known():
    store = SessionStore()
    with pytest.raises(ValueError):
        store.create("CA1", language="xx-XX")


def test_interrupt_marks_the_session():
    store = SessionStore()
    session = store.create("CA1")
    assert session.interrupted is False
    session.mark_interrupted()
    assert session.interrupted is True
    session.start_turn()
    assert session.interrupted is False


def test_touch_updates_activity_time():
    store = SessionStore()
    session = store.create("CA1")
    before = session.last_active
    session.touch()
    assert session.last_active >= before


def test_clear_resets_everything():
    store = SessionStore()
    store.create("CA1")
    store.create("CA2")
    store.clear()
    assert store.active_count() == 0
