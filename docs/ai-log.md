# AI log

## Lab 1 — 14.12.2026

| | |
| --- | --- |
| **Tool** | ChatGPT (Codex) |
| **What I asked** | I asked Codex to check which topics were available and draft the system description, business rules, use case diagram and UC2 Book Room specification for a coworking space. |
| **What I accepted** | I expanded the business rules and kept booking and payment as separate use cases. I checked that a booking in `PendingPayment` already reserves the slot, as required by BR-3. |
| **What I rejected, and why** | |

## Lab 2 — 14.12.2026

| | |
| --- | --- |
| **Tool** | ChatGPT (Codex) |
| **What I asked** | I asked Codex to create a class diagram, an ERD and a table mapping the classes and relationships to the database schema. |
| **What I accepted** | I checked the multiplicities in both diagrams using a cancellation followed by a new booking. I kept the one-to-many relationship because one `Slot` can have several `Booking` records over time. |
| **What I rejected, and why** | I ruled out `UNIQUE(slot_id)` on the entire bookings table because a cancelled booking would prevent anyone from booking that slot again. |

## Lab 3 — 14.12.2026

| | |
| --- | --- |
| **Tool** | ChatGPT (Codex) |
| **What I asked** | I asked Codex to model UC2 in a sequence diagram and draft the state machine and state-event table for `Booking`. |
| **What I accepted** | I checked the guards for `pay` and `expire`. For a slot starting at 10:00, the member can still pay at 09:59:59. At 10:00, the manager can mark the unpaid booking as `Expired`. |
| **What I rejected, and why** | I ruled out allowing payment at the exact start time because both `pay` and `expire` would then be valid at the same instant. |

## Lab 4 — 14.12.2026

| | |
| --- | --- |
| **Tool** | ChatGPT (Codex) |
| **What I asked** | I asked Codex to generate the C4 context and container views from one Structurizr DSL model and document how to prevent double bookings in ADR-001. |
| **What I accepted** | I chose SQLite for the local demo because it requires no separate database server. I kept `BEGIN IMMEDIATE` and the partial unique index `one_active_booking`, taking into account that SQLite allows only one writer at a time. |
| **What I rejected, and why** | I ruled out checking availability and inserting the booking in separate transactions. Two requests could both see the same slot as available. |

## Lab 5 — Build and check

| **Tool** | **What I asked** | **What I accepted** | **What I rejected, and why** |
| --- | --- | --- | --- |
| ChatGPT (Codex) | I asked Codex to implement UC2 in Python using SQLite and the models from Labs 1–4. | I ran the API locally and used Postman to check a successful booking (`201 Created`) and a second request for the same slot (`409 Conflict`). | I left the web interface out of this demo because I could verify UC2 directly through the API. |
| ChatGPT (Codex) | I asked Codex to write and run automated tests for the booking rules and state transitions. | I kept the tests for all 20 state-event combinations, persistence after reopening the database and two concurrent requests for one slot. | No test suggestions were rejected. |
| ChatGPT (Codex) | I asked Codex to compare the implementation with the models and document the differences. | I kept the comparison table and the extra `GET /bookings/{id}` endpoint, which makes it possible to check a booking after restarting the server. | I left real payments out of the demo. The `approved` flag lets me test both payment outcomes without charging anyone. |
| ChatGPT (Codex) | I asked Codex to prepare the run instructions and publish the project on GitHub. | I used the sample requests in the guide to check the API in Postman. Codex verified that the diagrams displayed on GitHub. | No documentation suggestions were rejected. |

Codex ran the [automated test suite](../tests/test_bookings.py) locally. All 15 tests passed.
