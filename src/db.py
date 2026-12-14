"""SQLite schema and demonstration data."""
import sqlite3
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS space_managers (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS rooms (
    id INTEGER PRIMARY KEY,
    space_manager_id INTEGER NOT NULL REFERENCES space_managers(id),
    name TEXT NOT NULL UNIQUE,
    capacity INTEGER NOT NULL CHECK (capacity > 0)
);
CREATE TABLE IF NOT EXISTS slots (
    id INTEGER PRIMARY KEY,
    room_id INTEGER NOT NULL REFERENCES rooms(id),
    starts_at INTEGER NOT NULL CHECK (starts_at % 3600 = 0),
    price_kop INTEGER NOT NULL CHECK (price_kop > 0),
    UNIQUE (room_id, starts_at)
);
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY,
    slot_id INTEGER NOT NULL REFERENCES slots(id),
    member_id INTEGER NOT NULL REFERENCES members(id),
    attendees INTEGER NOT NULL CHECK (attendees > 0),
    created_at INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('PendingPayment','Confirmed','Cancelled','Expired','Completed')
    )
);
CREATE UNIQUE INDEX IF NOT EXISTS one_active_booking
ON bookings(slot_id)
WHERE status IN ('PendingPayment', 'Confirmed');
"""


def connect(path):
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def initialize(db, now=None):
    db.executescript(SCHEMA)
    now = int(time.time()) if now is None else now
    start = (now // 3600 + 25) * 3600
    with db:
        db.execute("INSERT OR IGNORE INTO members VALUES (1,'Alex','a@example.org')")
        db.execute("INSERT OR IGNORE INTO members VALUES (2,'Sam','s@example.org')")
        db.execute("INSERT OR IGNORE INTO space_managers VALUES (1,'Kim','k@example.org')")
        db.execute("INSERT OR IGNORE INTO rooms VALUES (1,1,'Maple',6)")
        db.execute("INSERT OR IGNORE INTO rooms VALUES (2,1,'Oak',10)")
        db.executemany("INSERT OR IGNORE INTO slots VALUES (?,?,?,?)", [
            (1, 1, start, 25000), (2, 1, start + 3600, 25000),
            (3, 2, start, 40000)
        ])
