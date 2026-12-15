# Architecture

## What happens at checkout

```mermaid
sequenceDiagram
    actor C as Customer
    participant F as customer.checkout
    participant DB as SQL Server
    C->>F: payment method, voucher, CSRF token
    F->>F: signed in as a customer? valid method?
    F->>DB: EXEC Checkout_Cart
    DB->>DB: check cart, zone, voucher, payment and riders
    alt return code 0
        F-->>C: "Order placed" and the orders page
    else -7, -8, -9 ...
        F-->>C: the reason and how to fix it, back at the cart
    end
```

The route does not decide whether an order is allowed. `Checkout_Cart` does, and returns one code.

| Code | Meaning | Code | Meaning |
|---|---|---|---|
| 0 | Success | -5 | Zone mismatch |
| -1 | Invalid input | -6 | Limit exceeded |
| -2 | Duplicate | -7 | Payment cannot be made |
| -3 | Not allowed | -8 | No available rider |
| -4 | Wrong status | -9 | Nothing to process |

`messages.py` maps each procedure and code to a message. The same code can need different words: -7 means a low
balance for Wallet, but an expired or missing card for Card.

## Data model

The main tables, without their columns:

```mermaid
erDiagram
    Users ||--o| Customer : is
    Users ||--o| Partner : is
    Users ||--o| Rider : is
    Users ||--o| Admin : is
    Zone ||--o{ Address : contains
    Zone ||--o{ Business : contains
    Zone ||--o{ Rider : covers
    Customer ||--o{ Address : has
    Customer ||--o{ Voucher : receives
    Customer ||--o{ Cart : fills
    Address ||--o{ Cart : "delivers to"
    Partner ||--o| Business : owns
    Business ||--o{ Product : sells
    Cart ||--o{ CartItem : holds
    Product ||--o{ CartItem : "added as"
    Cart ||--o| Orders : becomes
    Orders ||--|{ SubOrder : "split by business"
    Orders ||--o| Payment : "paid by"
    SubOrder ||--o| Delivery : "carried in"
    Rider ||--o{ Delivery : makes
    SubOrder ||--o| Feedback : gets
```

One order can hold products from several businesses. Each business becomes a `SubOrder` with its own delivery fee and
rider, so one part can arrive while another is still being prepared.

## Estimated arrival

In `logic.estimate_arrival`:

- **Picked up:** pick-up time + the zone's real average ride.
- **Not picked up yet:** assignment time + the business's usual delivery time, but never sooner than one average ride
  from now.

The customer sees the estimate together with the reason for it.

## Access

1. `need(role)` opens a page only for a signed-in user of that type.
2. `need_super` limits some admin pages to Super Admins. The procedures check this again.
3. Products, orders and deliveries are looked up through the signed-in user's own records first, so changing an ID in
   the address bar does not reach someone else's data.
