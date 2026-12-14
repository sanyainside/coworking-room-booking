# 2. Структура і дані

## Предметна модель

```mermaid
classDiagram
    direction TB
    class Member {
        name
        email
    }
    class SpaceManager {
        name
        email
    }
    class Room {
        name
        capacity
    }
    class Slot {
        startsAt
        priceKop
    }
    class Booking {
        attendees
        createdAt
        status : BookingStatus
    }
    class BookingStatus {
        <<enumeration>>
        PendingPayment
        Confirmed
        Cancelled
        Expired
        Completed
    }
    SpaceManager "1" -- "0..*" Room : manages
    Room "1" -- "0..*" Slot : offers
    Slot "1" -- "0..*" Booking : receives
    Member "1" -- "0..*" Booking : makes
    Booking ..> BookingStatus
```

- **SpaceManager — Room.** Адміністратор може керувати кількома кімнатами або ще не мати жодної. За кожну кімнату відповідає один адміністратор.
- **Room — Slot.** Кімната може мати довільну кількість опублікованих годин. Кожна година належить одній кімнаті.
- **Slot — Booking.** За час існування однієї години може з’явитися кілька бронювань, зокрема скасованих. Кожне бронювання стосується однієї години.
- **Member — Booking.** Учасник може ще не мати бронювань або мати кілька. Кожне бронювання має одного власника.

SpaceManager — ім’я класу для ролі Space Manager. BookingStatus задає допустимі значення атрибута status. Доступність години визначається за часом і станами бронювань, тому окремого поля доступності немає.

## ERD

```mermaid
erDiagram
    space_managers ||--o{ rooms : manages
    rooms ||--o{ slots : offers
    slots ||--o{ bookings : receives
    members ||--o{ bookings : makes
    space_managers {
        integer id PK
        text name
        text email UK
    }
    members {
        integer id PK
        text name
        text email UK
    }
    rooms {
        integer id PK
        integer space_manager_id FK
        text name UK
        integer capacity
    }
    slots {
        integer id PK
        integer room_id FK
        integer starts_at
        integer price_kop
    }
    bookings {
        integer id PK
        integer slot_id FK
        integer member_id FK
        integer attendees
        integer created_at
        text status
    }
```

Час зберігається як кількість секунд від початку епохи Unix у UTC. Ціна задана цілим числом копійок. Для пари `(room_id, starts_at)` діє спільне обмеження `UNIQUE`. Окремо жоден із цих стовпців не є унікальним.

## Відповідність класів і таблиць

| Елемент моделі | Реалізація | Застосоване правило |
|---|---|---|
| Member, SpaceManager, Room, Slot, Booking | members, space_managers, rooms, slots, bookings | Кожен предметний клас має таблицю з первинним ключем id. |
| SpaceManager → Room | rooms.space_manager_id | Обов’язковий зовнішній ключ розташований на стороні «багато». |
| Room → Slot | slots.room_id | Година посилається на кімнату, яка її пропонує. |
| Member → Booking | bookings.member_id | Запис зберігає посилання на єдиного власника. |
| Slot → Booking | bookings.slot_id | Історія повторних бронювань потребує зв’язку один-до-багатьох. |
| Slot.startsAt, Slot.priceKop | slots.starts_at, slots.price_kop | Слова в іменах стовпців розділяються підкресленням. |
| Booking.status | bookings.status | Перелік BookingStatus реалізовано як TEXT з перевіркою CHECK. |

**Чому недостатньо зовнішніх ключів?** У кімнати на шість місць і бронювання на вісім людей можуть бути цілком коректні ключі. Для BR-2 функція `book_room` порівнює `attendees` із `rooms.capacity`. Для BR-3 частковий унікальний індекс обмежує лише активні записи. Звичайний `UNIQUE(slot_id)` завадив би новому бронюванню після скасування.

[Вимоги UC2](../1-requirements/) · [Стани й переходи](../3-behavior/) · [Схема SQLite](../../src/db.py)
