# 3. Поведінка системи

## UC2 Book Room

```mermaid
sequenceDiagram
    actor M as Member
    participant W as Web App
    participant A as API
    participant D as Database
    M->>W: Book Room for a slot and group size
    W->>A: POST /bookings
    A->>D: Begin write transaction and load Member, Slot and Room
    D-->>A: Member, start, capacity and price
    alt Slot missing, started or group size invalid
        A->>D: Roll back
        D-->>A: Rolled back
        A-->>W: 404, 409 or 422 with reason
        W-->>M: Show reason and allow correction
    else Time and capacity valid
        A->>D: Find active Booking for Slot
        D-->>A: Match or empty result
        alt Active booking exists
            A->>D: Roll back
            D-->>A: Rolled back
            A-->>W: 409 Slot already booked
            W-->>M: Offer another slot
        else Slot available
            A->>D: Insert PendingPayment booking and commit
            D-->>A: Booking id
            A-->>W: 201 Created with status and price
            W-->>M: Show number, status and amount due
        end
    end
```

| [Кроки UC2](../1-requirements/) | Повідомлення |
|---|---|
| 1 | Member передає вибрану годину й кількість людей, Web App надсилає `POST /bookings`. |
| 2–3 | API отримує початок години, ціну та місткість, перевіряє час і кількість людей. |
| 2a, 2b, 3a | Перша гілка повертає відповідно 404, 409 або 422. Після 422 виправлений запит починає нову спробу. |
| 4, 4a | Внутрішня розвилка перевіряє наявність активного запису. Якщо такий є, транзакція завершується відмовою 409. |
| 5–6 | Database зберігає Booking, API повертає 201, а Web App показує номер, стан і ціну. |

## Життєвий цикл Booking

```mermaid
stateDiagram-v2
    [*] --> PendingPayment : book / reserve slot
    PendingPayment --> Confirmed : pay [before start and approved]
    PendingPayment --> Cancelled : cancel [before start] / release slot
    PendingPayment --> Expired : expire [at or after start]
    Confirmed --> Completed : complete [at or after end]
    Cancelled --> [*]
    Expired --> [*]
    Completed --> [*]
```

П’ять станів відповідають [BookingStatus](../2-structure/). Події `pay` і `cancel` ініціює власник, `expire` та `complete` — адміністратор відповідної кімнати. Настання певного часу дозволяє дію адміністратора. Сам годинник стан не змінює.

## Таблиця станів і подій

`t` — момент обробки запиту, `s` — початок години, `e = s + 3600` секунд. Усі умови перевіряються в UTC. Таблиця описує дії уповноваженого актора над наявним Booking, тому подія створення `book` винесена за її межі. **Відмова** залишає запис без змін.

| Стан | pay | cancel | expire | complete |
|---|---|---|---|---|
| PendingPayment | → Confirmed, якщо t < s і провайдер схвалив оплату, інакше відмова | → Cancelled, якщо t < s, інакше відмова | → Expired, якщо t ≥ s, інакше відмова | Відмова |
| Confirmed | Відмова | Відмова | Відмова | → Completed, якщо t ≥ e, інакше відмова |
| Cancelled | Відмова | Відмова | Відмова | Відмова |
| Expired | Відмова | Відмова | Відмова | Відмова |
| Completed | Відмова | Відмова | Відмова | Відмова |

## Що показала перевірка таблиці

| № | Клітинка | Проблема | Рішення |
|---|---|---|---|
| F1 | PendingPayment × pay / expire | Якщо дозволити оплату включно з початком години, одночасно будуть допустимими і оплата, і закриття. | Для оплати встановлено строгу межу t < s, для закриття — t ≥ s. У момент початку допустиме лише закриття. |
| F2 | Confirmed × cancel | Після скасування оплаченої години потрібно визначити, що робити з коштами. | Повернення коштів не передбачене в BR-6. Перехід cancel виходить тільки з PendingPayment. |

## Перевірки за моделлю

| Тест | Послідовність | Очікуваний результат |
|---|---|---|
| TC1 | book → pay до початку → complete після години | Completed |
| TC2 | book → cancel → book того самого Slot | Перший запис Cancelled, другий PendingPayment |
| TC3 | book → pay рівно в момент початку → expire | Відмова в оплаті, потім Expired |
| TC4 | book → pay → cancel | Відмова, стан залишається Confirmed |
| TC5 | book → відмова провайдера → успішна оплата | Повторна спроба підтверджує той самий запис |

[Автоматизовані перевірки](../../tests/test_bookings.py)
