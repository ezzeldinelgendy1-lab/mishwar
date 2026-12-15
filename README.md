# Mishwar

[![Tests](https://github.com/ezzeldinelgendy1-lab/mishwar/actions/workflows/tests.yml/badge.svg)](https://github.com/ezzeldinelgendy1-lab/mishwar/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/Python-3.10+-1C1B18)
![Flask](https://img.shields.io/badge/Flask-3-1C1B18)
![SQL Server](https://img.shields.io/badge/SQL_Server-stored_procedures-C2391F)

**A local delivery marketplace for Cairo's restaurants and pharmacies.** Customers order, partners sell,
riders deliver and admins run the platform, in one web app built on Flask and SQL Server.

![Start page with a transit-style map of the delivery zones](docs/screenshots/start.png)

## What it does

| Customer | Partner | Rider | Admin |
|---|---|---|---|
| Search and browse businesses in the zone | Register a business and follow its approval | Go on and off shift | Approve, suspend and reinstate businesses |
| One cart, several businesses | Manage products, prices and discounts | See the next delivery and its progress | Blacklist customers and lift it again |
| Pay by cash, card or wallet, with vouchers | Sales by product for any period | Mark orders picked up and delivered | Issue vouchers, manage zones and admins |
| Live progress and estimated arrival | Customer feedback overview | Earnings, speed and ratings | Compare zones, revenue, riders and products |

### What will I pay, and why?
The receipt shows each business, its delivery fee and the voucher discount before the customer confirms.

![Cart with an itemised receipt](docs/screenshots/cart.png)

### Where is my order?
Each business in an order travels with its own rider. The arrival time is estimated from the business's usual
delivery time and the zone's real average ride, and the page says how it was worked out.

![Order tracking with an estimated arrival](docs/screenshots/orders.png)

### Which zone needs help?
Admins compare zones by businesses, orders, commission and delivery speed.

![Zone comparison](docs/screenshots/zones.png)

<details>
<summary><b>More screens</b></summary>

| Customer home | Rider dispatch |
|---|---|
| ![Customer home](docs/screenshots/customer-home.png) | ![Rider dispatch](docs/screenshots/rider.png) |
| **Partner products** | **Admin home** |
| ![Partner products](docs/screenshots/partner.png) | ![Admin home](docs/screenshots/admin-home.png) |

**On a small screen**

<img src="docs/screenshots/mobile.png" width="320" alt="Customer home on a small screen">

</details>

## How it is built

```mermaid
flowchart LR
    B[Browser] -->|form + CSRF token| R[Flask routes<br>one module per role]
    R --> V[Validation]
    R --> D[db.py<br>parameterised calls]
    D -->|EXEC procedure| S[(SQL Server<br>procedures, functions, views)]
    S -->|return code 0 to -9| D
    D --> M[messages.py<br>what happened + how to fix it]
    M --> B
```

- **Business rules stay in the database.** Pages call stored procedures, functions and views. Python checks input,
  handles access and presents the results.
- **Errors people can act on.** Every return code becomes a message with the reason and the next step. Raw SQL errors
  are never shown.
- **People only reach their own records.** Each role has its own pages, and ownership is checked where a procedure
  does not check it.
- **Security basics.** Parameterised queries, CSRF tokens on every form, a Content Security Policy, same-site cookies
  and redirects that stay on this site.

More detail and the data model are in [docs/architecture.md](docs/architecture.md).

```
mishwar/
  routes/         auth, admin, partner, rider, customer
  db.py           calls procedures, reads views and functions
  messages.py     return code -> message
  validation.py   form checks
  logic.py        arrival estimate, zone ranking
  templates/      Jinja pages        static/   CSS and JavaScript
database/
  accounts_and_governance.sql   registration, login, approvals, vouchers, blacklisting
  website_helpers.sql           read-only views and functions for the pages
tests/
```

## Run it

> **Note:** the full database script and its sample data are course material, so they are not included here.
> Without them you can read the code and run the unit tests, but not open the site.

You need Python 3.10+, SQL Server and the Microsoft ODBC Driver 17 or 18. With the course database in place, run
`database/website_helpers.sql` in it, then:

```powershell
pip install -r requirements.txt
python run.py
```

Open http://127.0.0.1:5000.

| Environment variable | Default | Meaning |
|---|---|---|
| `DB_SERVER` | `.\SQLEXPRESS` | SQL Server instance |
| `DB_NAME` | `LocalDeliveryMarketplace_Team_00` | Database name |
| `DB_USER`, `DB_PASSWORD` | empty | Empty uses Windows authentication |
| `SECRET_KEY` | random at each start | Signs the session cookie |
| `HTTPS_ONLY` | `0` | Set to `1` when served over HTTPS |
| `PORT` | `5000` | Port for `run.py` |

## Tests

```powershell
pip install -r requirements-dev.txt
pytest
```

The unit tests need no database and run on every push. The database tests open the main pages for every role and
follow an order from cart to cancellation. They add records, so point them at a throwaway copy:

```powershell
$env:MISHWAR_TEST_DB = "MyTestDatabase"; pytest
```

## My part

This was a team project for the Databases I course at the German University in Cairo (Winter 2026).

**Ezzeldin Ibrahim** ([@ezzeldinelgendy1-lab](https://github.com/ezzeldinelgendy1-lab))
- **Database, accounts and admin governance:** 18 procedures, functions and views for registration, login, admin
  management, business approval, vouchers, and blacklisting with refunds. See
  [`accounts_and_governance.sql`](database/accounts_and_governance.sql).
- **The Mishwar interface:** the web app's design and pages.

My teammates built the other parts of our team's database; their work is not included here. The site runs on the
reference database supplied by the course, which has the same procedure names as ours.

The web app was built with AI assistance (Claude Code).

## Known limits

- The course schema stores passwords as plain text. A real service must store salted hashes.
- Card payments are simulated. Never enter a real card number.
- It was made to run locally, so there is no rate limiting or production server setup.
