# Buff Shop development guidance

- Follow the approved six phases in PLAN.md and keep scope aligned with the CIDM 4360 brief.
- Use Django with SQLite and manage Python dependencies with uv. Build server-rendered pages with Tailwind CSS and DaisyUI, and use HTMX for focused interactions where it improves usability.
- Keep views, forms, and DRF endpoints focused on request handling. Share checkout, inventory, and order transition rules through services.
- Use Django authentication and CSRF protection. Enforce roles, active accounts, and private order ownership server-side wherever they apply.
- Validate stock and quantities, use atomic transactions for order and inventory changes, and preserve historical order items and purchase prices when products change or retire. Handle repeated checkout and cancellation requests safely.
- Keep secrets in environment variables. Commit placeholder configuration in .env.example and keep local demo accounts and credentials documented in README.md.
- Add pytest coverage for the workflows in PLAN.md. Before marking implementation work complete, run `uv run ruff check .`, `uv run pytest`, and `uv run python manage.py check`. Keep setup and demonstration instructions current.
