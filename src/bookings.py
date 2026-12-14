"""Booking rules. Time is in UTC seconds, prices in kopiykas."""
import time


class Refusal(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


TRANSITIONS = {
    (None, "book"): "PendingPayment",
    ("PendingPayment", "pay"): "Confirmed",
    ("PendingPayment", "cancel"): "Cancelled",
    ("PendingPayment", "expire"): "Expired",
    ("Confirmed", "complete"): "Completed",
}


def transition(status, event, now, start, approved=False):
    target = TRANSITIONS.get((status, event))
    if not target:
        raise Refusal(409, "Event not allowed in this state")
    if event in ("book", "pay", "cancel") and now >= start:
        raise Refusal(409, "Slot already started")
    if event == "expire" and now < start:
        raise Refusal(409, "Slot has not started")
    if event == "complete" and now < start + 3600:
        raise Refusal(409, "Slot has not ended")
    if event == "pay" and approved is not True:
        raise Refusal(409, "Payment declined")
    return target


def require_id(value):
    if type(value) is not int or not 0 < value < 2**63:
        raise Refusal(400, "Expected a positive integer id")
    return value


def get_booking(db, booking_id):
    row = db.execute("""
        SELECT b.id, b.member_id AS memberId, b.slot_id AS slotId,
               b.attendees, b.status, s.price_kop AS priceKop
        FROM bookings b JOIN slots s ON s.id = b.slot_id WHERE b.id = ?
    """, (require_id(booking_id),)).fetchone()
    if not row:
        raise Refusal(404, "Booking not found")
    return dict(row)


def book_room(db, member_id, slot_id, attendees, now=None):
    require_id(member_id)
    require_id(slot_id)
    with db:
        db.execute("BEGIN IMMEDIATE")  # ADR-001
        now = int(time.time()) if now is None else now
        if not db.execute("SELECT 1 FROM members WHERE id=?", (member_id,)).fetchone():
            raise Refusal(404, "Member not found")
        slot = db.execute("""
            SELECT s.starts_at, r.capacity FROM slots s
            JOIN rooms r ON r.id=s.room_id WHERE s.id=?
        """, (slot_id,)).fetchone()
        if not slot:
            raise Refusal(404, "Slot not found")  # 2a
        status = transition(None, "book", now, slot["starts_at"])  # 2b
        capacity = slot["capacity"]
        if type(attendees) is not int or not 1 <= attendees <= capacity:
            raise Refusal(422, f"Attendees must be an integer from 1 to {capacity}")  # 3a
        active = db.execute("""
            SELECT 1 FROM bookings WHERE slot_id=?
            AND status IN ('PendingPayment', 'Confirmed')
        """, (slot_id,)).fetchone()
        if active:
            raise Refusal(409, "Slot already booked")  # 4a
        result = db.execute("""
            INSERT INTO bookings(member_id,slot_id,attendees,created_at,status)
            VALUES (?,?,?,?,?)
        """, (member_id, slot_id, attendees, now, status))
        return get_booking(db, result.lastrowid)


def change(db, booking_id, event, actor_id, approved=False, now=None):
    require_id(actor_id)
    with db:
        db.execute("BEGIN IMMEDIATE")
        now = int(time.time()) if now is None else now
        booking = db.execute("""
            SELECT b.status, b.member_id, s.starts_at, r.space_manager_id
            FROM bookings b JOIN slots s ON s.id=b.slot_id
            JOIN rooms r ON r.id=s.room_id WHERE b.id=?
        """, (require_id(booking_id),)).fetchone()
        if not booking:
            raise Refusal(404, "Booking not found")
        owner = "member_id" if event in ("pay", "cancel") else "space_manager_id"
        if actor_id != booking[owner]:
            raise Refusal(403, "Actor does not own this booking or manage this room")
        status = transition(booking["status"], event, now, booking["starts_at"], approved)
        db.execute("UPDATE bookings SET status=? WHERE id=?", (status, booking_id))
        return get_booking(db, booking_id)
