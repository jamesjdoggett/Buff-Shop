# Buff Shop

Buff Shop is a campus bookstore for CIDM 4360. Customers order online and pay in person at pickup. Staff manage inventory, prepare orders, and verify pickup passcodes in a dedicated dashboard.

## Local setup

Install Python 3.12 or later and [uv](https://docs.astral.sh/uv/). From the repository root, install the locked Python dependencies and copy the example environment file.

```powershell
uv sync --locked
Copy-Item .env.example .env
uv run python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Set `DJANGO_SECRET_KEY` in `.env` to the generated value. The example enables Django debug mode for the local development server. On macOS or Linux, use `cp .env.example .env`.

```console
uv run python manage.py migrate
uv run python manage.py seed_demo
uv run python manage.py runserver
```

Open [the catalog](http://127.0.0.1:8000/) or [the staff dashboard](http://127.0.0.1:8000/dashboard/). The development server uses SQLite and renders traditional Django pages. Tailwind CSS, DaisyUI, and HTMX load from jsDelivr. The local stylesheet and normal form submissions provide a fallback when the CDN is unavailable.

## Environment variables

| Variable | Purpose |
| --- | --- |
| `DJANGO_SECRET_KEY` | Required. Generate a unique secret for your environment. |
| `DJANGO_DEBUG` | Set to `1` for local development. Defaults to `0`. |
| `DJANGO_ALLOWED_HOSTS` | Optional comma-separated hosts. Defaults to `localhost,127.0.0.1,[::1]`. |
| `OPENAI_API_KEY` | Optional API credential for the assistant's suggested catalog match. |
| `OPENAI_MODEL` | Optional Chat Completions model available to your API account. Set with the API key to enable suggestions. |

The shop and the assistant's catalog and order lookups work without AI credentials. When suggestions are enabled, the assistant sends the catalog search phrase and matching public product IDs and names to OpenAI. Order status and ownership checks happen locally. [OpenAI Chat Completions API](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create)

## Demonstration accounts

These credentials are for local demonstration only. The seed command creates the records once and preserves existing order statuses and stock on repeat runs.

| Role | Username | Password |
| --- | --- | --- |
| Administrator | `demo_admin` | `BuffDemo-Admin4360!` |
| Customer | `demo_alex` | `BuffDemo-Alex4360!` |
| Customer | `demo_jordan` | `BuffDemo-Jordan4360!` |

1. Sign in as a customer. Search the catalog, add an item, adjust the quantity, and place an order. Copy the pickup passcode from the confirmation.
2. Sign in as the administrator in a separate browser session. Open the dashboard and filter orders by **Placed**. Start preparing the order, mark it ready, and verify the passcode to mark it picked up.
3. Return to the customer session and open the receipt from **Orders**. To demonstrate inventory restoration, cancel a separate order before pickup and check the affected product's stock.
4. Try `Find Buff Apparel` or `Order #1 status` in the Shop assistant. Order lookups require the owning customer session.

## Tests and checks

Keep `DJANGO_SECRET_KEY` configured as in local setup.

```console
uv run pytest
uv run python manage.py check
uv run python manage.py makemigrations --check --dry-run
uv run ruff check .
```

Pytest uses its own database. The suite covers authentication and roles, CSRF, stock validation, checkout rollback and retries, order privacy, status transitions, staff management, analytics, the assistant, and the complete pickup workflow.

