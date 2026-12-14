import json
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from io import BytesIO
from pathlib import Path
from threading import Barrier
from wsgiref.util import setup_testing_defaults

from src.api import application
from src.bookings import Refusal, book_room, change, get_booking, transition
from src.db import connect, initialize


class BookingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "test.db"
        self.db = connect(self.path)
        self.addCleanup(self.db.close)
        initialize(self.db)
        self.start = self.db.execute("SELECT starts_at FROM slots WHERE id=1").fetchone()[0]

    def count(self):
        return self.db.execute("SELECT COUNT(*) FROM bookings").fetchone()[0]

    def request(self, method, path, data=None):
        body = data if isinstance(data, bytes) else json.dumps(data).encode()
        env = {}
        setup_testing_defaults(env)
        env.update(REQUEST_METHOD=method, PATH_INFO=path, CONTENT_LENGTH=str(len(body)))
        env["wsgi.input"] = BytesIO(body)
        codes = []
        result = application(self.path)(env, lambda status, headers: codes.append(status))
        return int(codes[0].split()[0]), json.loads(b"".join(result))

    def test_book_and_reopen_database(self):
        code, row = self.request("POST", "/bookings", {"memberId": 1, "slotId": 1, "attendees": 4})
        self.assertEqual(code, 201)
        self.assertEqual(row, {"id": 1, "memberId": 1, "slotId": 1, "attendees": 4,
                               "status": "PendingPayment", "priceKop": 25000})
        with closing(connect(self.path)) as fresh:
            initialize(fresh)
            self.assertEqual(get_booking(fresh, 1), row)
        self.assertEqual(self.request("GET", "/bookings/1"), (200, row))

    def test_duplicate_returns_conflict_without_new_row(self):
        book_room(self.db, 1, 1, 4)
        result = self.request("POST", "/bookings", {"memberId": 2, "slotId": 1, "attendees": 2})
        self.assertEqual(result, (409, {"error": "Slot already booked"}))
        self.assertEqual(self.count(), 1)

    def test_capacity(self):
        for bad in (0, -1, 7, 1.5, "3", True, None):
            with self.subTest(value=bad):
                with self.assertRaises(Refusal) as error:
                    book_room(self.db, 1, 1, bad)
                self.assertEqual(error.exception.code, 422)
        self.assertEqual(self.count(), 0)
        self.assertEqual(book_room(self.db, 1, 1, 6)["attendees"], 6)

    def test_missing_slot_or_member(self):
        for member, slot in [(1, 99), (99, 1)]:
            with self.assertRaises(Refusal) as error:
                book_room(self.db, member, slot, 2)
            self.assertEqual(error.exception.code, 404)
        self.assertEqual(self.count(), 0)

    def test_cannot_book_after_start(self):
        with self.assertRaisesRegex(Refusal, "already started"):
            book_room(self.db, 1, 1, 2, now=self.start)
        self.assertEqual(self.count(), 0)

    def test_tc1_completed_only_at_end(self):
        book_room(self.db, 1, 1, 4)
        change(self.db, 1, "pay", 1, approved=True)
        with self.assertRaises(Refusal):
            change(self.db, 1, "complete", 1, now=self.start + 3599)
        result = change(self.db, 1, "complete", 1, now=self.start + 3600)
        self.assertEqual(result["status"], "Completed")

    def test_tc2_cancel_and_rebook(self):
        book_room(self.db, 1, 1, 1)
        self.assertNotIn(1, [s["id"] for s in self.request("GET", "/slots")[1]])
        self.assertEqual(self.request("POST", "/bookings/1/cancel", {"memberId": 1})[0], 200)
        self.assertIn(1, [s["id"] for s in self.request("GET", "/slots")[1]])
        self.assertEqual(book_room(self.db, 2, 1, 2)["status"], "PendingPayment")
        self.assertEqual(get_booking(self.db, 1)["status"], "Cancelled")
        self.assertEqual(self.count(), 2)

    def test_tc3_start_boundary(self):
        book_room(self.db, 1, 1, 2)
        with self.assertRaises(Refusal):
            change(self.db, 1, "expire", 1, now=self.start - 1)
        for event in ("pay", "cancel"):
            with self.assertRaises(Refusal):
                change(self.db, 1, event, 1, approved=True, now=self.start)
        self.assertEqual(change(self.db, 1, "expire", 1, now=self.start)["status"], "Expired")

    def test_tc4_confirmed_cannot_be_cancelled_or_rebooked(self):
        book_room(self.db, 1, 1, 2)
        change(self.db, 1, "pay", 1, approved=True)
        with self.assertRaises(Refusal):
            change(self.db, 1, "cancel", 1)
        with self.assertRaises(Refusal):
            book_room(self.db, 2, 1, 1)
        self.assertEqual(get_booking(self.db, 1)["status"], "Confirmed")

    def test_tc5_decline_and_retry(self):
        book_room(self.db, 1, 1, 3)
        pay = "/bookings/1/pay"
        self.assertEqual(self.request("POST", pay, {"memberId": 1, "approved": False})[0], 409)
        self.assertEqual(get_booking(self.db, 1)["status"], "PendingPayment")
        result = self.request("POST", pay, {"memberId": 1, "approved": True})
        self.assertEqual(result[1]["status"], "Confirmed")
        self.assertEqual(self.count(), 1)

    def test_all_twenty_state_event_cells(self):
        allowed = {("PendingPayment", "pay"): "Confirmed",
                   ("PendingPayment", "cancel"): "Cancelled",
                   ("PendingPayment", "expire"): "Expired",
                   ("Confirmed", "complete"): "Completed"}
        for state in ("PendingPayment", "Confirmed", "Cancelled", "Expired", "Completed"):
            for event, moment in (("pay", 0), ("cancel", 0), ("expire", 100), ("complete", 3700)):
                with self.subTest(state=state, event=event):
                    if (state, event) in allowed:
                        self.assertEqual(transition(state, event, moment, 100, True),
                                         allowed[state, event])
                    else:
                        with self.assertRaises(Refusal):
                            transition(state, event, moment, 100, True)

    def test_wrong_member_or_manager(self):
        book_room(self.db, 1, 1, 2)
        for event in ("pay", "cancel", "expire", "complete"):
            with self.assertRaises(Refusal) as error:
                change(self.db, 1, event, 2, approved=True)
            self.assertEqual(error.exception.code, 403)

    def test_invalid_request(self):
        for bad in (b"{", [], {}, {"memberId": True, "slotId": 1, "attendees": 1}):
            self.assertEqual(self.request("POST", "/bookings", bad)[0], 400)
        self.assertEqual(self.count(), 0)

    def test_index_also_blocks_direct_insert(self):
        book_room(self.db, 1, 1, 3)
        with self.assertRaises(sqlite3.IntegrityError), self.db:
            self.db.execute("INSERT INTO bookings VALUES (2,1,2,3,0,'Confirmed')")
        self.assertEqual(self.count(), 1)

    def test_concurrent_booking(self):
        barrier = Barrier(2)

        def attempt(member):
            with closing(connect(self.path)) as db:
                barrier.wait(timeout=5)
                try:
                    book_room(db, member, 1, 2)
                    return 201
                except Refusal as error:
                    return error.code

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(attempt, [1, 2])), [201, 409])
        self.assertEqual(self.count(), 1)
