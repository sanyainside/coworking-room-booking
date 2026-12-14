"""Run from the repository root with python3 -m src.api."""
import json
import re
import time
from contextlib import closing
from http import HTTPStatus
from pathlib import Path
from wsgiref.simple_server import make_server

from .bookings import Refusal, book_room, change, get_booking
from .db import connect, initialize

DEFAULT_DB = Path(__file__).resolve().parents[1] / "coworking.db"


def dispatch(db, method, path, data):
    if method == "GET" and path == "/slots":
        slots = db.execute("""
            SELECT s.id, r.name AS room, r.capacity, s.starts_at AS startsAt,
                   s.price_kop AS priceKop
            FROM slots s JOIN rooms r ON r.id=s.room_id
            WHERE s.starts_at > ? AND NOT EXISTS (
                SELECT 1 FROM bookings b WHERE b.slot_id=s.id
                AND b.status IN ('PendingPayment','Confirmed')
            ) ORDER BY s.starts_at, s.id
        """, (int(time.time()),))
        return 200, [dict(row) for row in slots]
    if method == "POST" and path == "/bookings":
        return 201, book_room(db, data.get("memberId"), data.get("slotId"),
                              data.get("attendees"))
    match = re.fullmatch(r"/bookings/([0-9]{1,19})(?:/(pay|cancel|expire|complete))?", path)
    if match:
        booking_id, event = match.groups()
        if method == "GET" and not event:
            return 200, get_booking(db, int(booking_id))
        if method == "POST" and event:
            field = "memberId" if event in ("pay", "cancel") else "spaceManagerId"
            # Simulated provider response. No real payment is made.
            return 200, change(db, int(booking_id), event, data.get(field),
                               data.get("approved", False))
    raise Refusal(404, "Route not found")


def application(db_path):
    def app(environ, start_response):
        try:
            method = environ["REQUEST_METHOD"]
            data = {}
            if method == "POST":
                size = int(environ.get("CONTENT_LENGTH") or 0)
                if not 0 < size <= 16384:
                    raise Refusal(400, "Expected a JSON body of 1 to 16384 bytes")
                data = json.loads(environ["wsgi.input"].read(size))
                if not isinstance(data, dict):
                    raise Refusal(400, "Expected a JSON object")
            with closing(connect(db_path)) as db:
                code, result = dispatch(db, method, environ["PATH_INFO"], data)
        except Refusal as error:
            code, result = error.code, {"error": str(error)}
        except (ValueError, RecursionError):
            code, result = 400, {"error": "Invalid JSON request"}
        body = json.dumps(result).encode()
        start_response(f"{code} {HTTPStatus(code).phrase}", [
            ("Content-Type", "application/json"), ("Content-Length", str(len(body)))])
        return [body]
    return app


if __name__ == "__main__":
    with closing(connect(DEFAULT_DB)) as connection:
        initialize(connection)
    with make_server("127.0.0.1", 8000, application(DEFAULT_DB)) as server:
        print("Coworking API at http://127.0.0.1:8000/slots")
        server.serve_forever()
