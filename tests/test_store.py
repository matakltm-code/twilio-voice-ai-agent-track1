"""Tests for the SQLite booking store. One table, no extra package."""

import sqlite3

import pytest

from src.store import BookingStore


def book(store, day="2030-01-15", time="11:00", name="Sara", phone="+251911000111"):
    return store.book(
        day=day, time=time, name=name, party_size=2, phone=phone
    )


def test_a_booking_is_saved_and_read_back(tmp_path):
    store = BookingStore(tmp_path / "bookings.sqlite3")
    row = book(store)
    assert row is not None
    assert row["day"] == "2030-01-15"
    assert row["time"] == "11:00"
    assert row["name"] == "Sara"
    assert row["party_size"] == 2
    assert row["phone"] == "+251911000111"
    assert row["id"] > 0
    assert store.count() == 1


def test_the_same_day_and_time_cannot_be_booked_twice(tmp_path):
    store = BookingStore(tmp_path / "bookings.sqlite3")
    assert book(store) is not None
    assert book(store, name="Dawit") is None
    assert store.count() == 1


def test_taken_times_lists_only_the_requested_day(tmp_path):
    store = BookingStore(tmp_path / "bookings.sqlite3")
    book(store, day="2030-01-15", time="09:00")
    book(store, day="2030-01-15", time="14:00")
    book(store, day="2030-01-16", time="09:00")
    assert store.taken_times("2030-01-15") == {"09:00", "14:00"}
    assert store.taken_times("2030-01-17") == set()


def test_a_booking_survives_a_reopen(tmp_path):
    path = tmp_path / "bookings.sqlite3"
    first = BookingStore(path)
    book(first)
    first.close()

    second = BookingStore(path)
    assert second.count() == 1
    assert second.taken_times("2030-01-15") == {"11:00"}
    second.close()


def test_two_connections_can_share_one_file(tmp_path):
    path = tmp_path / "bookings.sqlite3"
    one = BookingStore(path)
    two = BookingStore(path)
    assert book(one) is not None
    assert two.taken_times("2030-01-15") == {"11:00"}
    one.close()
    two.close()


def test_a_memory_store_starts_empty():
    store = BookingStore(":memory:")
    assert store.count() == 0
    assert store.taken_times("2030-01-15") == set()
    store.close()


def test_close_is_safe_to_call_twice():
    store = BookingStore(":memory:")
    store.close()
    store.close()


def test_a_broken_database_path_raises_at_open_not_at_import():
    with pytest.raises(sqlite3.Error):
        BookingStore("/no/such/folder/bookings.sqlite3")
