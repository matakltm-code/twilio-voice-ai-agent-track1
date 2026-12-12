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


def test_switch_language_changes_the_active_language():
    store = SessionStore()
    session = store.create("CA1")
    assert session.switch_language("am-ET") is True
    assert session.language == "am-ET"
    assert session.history == []


def test_switch_language_accepts_the_current_language():
    session = SessionStore().create("CA1", language="am-ET")
    assert session.switch_language("am-ET") is True
    assert session.language == "am-ET"


def test_detected_language_needs_two_turns_to_win():
    session = SessionStore().create("CA1")
    assert session.note_detected_language("am-ET") is False
    assert session.note_detected_language("am-ET") is True


def test_detected_language_streak_resets_on_a_different_tag():
    session = SessionStore().create("CA1")
    session.note_detected_language("am-ET")
    assert session.note_detected_language("en-US") is False
    assert session.note_detected_language("en-US") is False


def test_switching_resets_the_detected_language_streak():
    session = SessionStore().create("CA1")
    session.note_detected_language("am-ET")
    session.switch_language("am-ET")
    session.switch_language("en-US")
    assert session.note_detected_language("am-ET") is False


def test_sweep_removes_only_stale_sessions():
    store = SessionStore()
    stale = store.create("CA1")
    fresh = store.create("CA2")
    stale.last_active -= 120
    assert store.sweep(60) == 1
    assert store.get("CA1") is None
    assert store.get("CA2") is fresh


def test_sweep_with_a_bad_age_keeps_every_session():
    store = SessionStore()
    store.create("CA1")
    assert store.sweep(0) == 0
    assert store.sweep(-5) == 0
    assert store.active_count() == 1


def test_clear_resets_everything():
    store = SessionStore()
    store.create("CA1")
    store.create("CA2")
    store.clear()
    assert store.active_count() == 0
