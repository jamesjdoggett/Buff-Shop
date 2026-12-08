# Buff Shop implementation plan

The project owner approved implementation. Buff Shop is a CIDM 4360 campus bookstore where customers order online and pay in person at pickup.

## 1. Project initialization, architecture, and data — Complete

- Set up Django, SQLite, Django REST Framework (DRF), uv, Ruff, and pytest. Use traditional Django routes and templates with Tailwind CSS, DaisyUI, and HTMX for targeted updates such as cart quantity changes.
- Model User (Django auth), Product, Cart, CartItem, Order, and OrderItem. Validate nonnegative inventory and prices and positive quantities. Preserve historical order lines when products are retired.
- Keep checkout, stock changes, and order transitions in shared services. Use DRF for scoped endpoints such as catalog and customer order reads, with server-side permissions and ownership checks.
- Maintain AGENTS.md and this plan. Add README.md and .env.example with configuration placeholders, and review the existing .gitignore for secrets, .env files, local databases, virtual environments, and generated caches.

## 2. Authentication, catalog, and customer portal — Complete

- Support customer registration, login, and logout with Django authentication, built-in password hashing, and CSRF protection. Registration grants customer access only. Reject disabled accounts and enforce customer and administrator roles on the server.
- Provide product browsing, keyword search, and category filtering. Use a responsive maroon, white, and neutral design with consistent navigation and clear feedback and validation messages.

## 3. Cart, checkout, order tracking, and pickup — Complete

- Require an authenticated customer for cart changes and checkout. Support adding and removing items, changing quantities within stock limits, and showing item prices and cart subtotals.
- At checkout, revalidate availability, deduct inventory with stock-guarded updates, create permanent orders and item records with purchase-time prices, generate a unique pickup passcode, and clear the cart in one atomic transaction. Enforce a unique checkout submission key in the database to prevent duplicate orders on retries or concurrent submissions.
- Show customer-owned confirmations, order history, itemized receipts, and current statuses. Require ownership for private order reads in both pages and APIs.
- Enforce Placed → Preparing → Ready for Pick Up → Picked Up, starting each order at Placed. Require the order's valid passcode to mark pickup complete. Allow cancellation from any pre-pickup status and restore inventory exactly once through an atomic, guarded status transition.

## 4. Admin dashboard, management, and analytics — Complete

- Build a dedicated dashboard with administrator-only routes. Support product creation and editing, price and category changes, inventory updates, and retirement that preserves order history.
- List customer orders with a status filter and use the shared service for status updates, pickup passcode verification, and cancellation. List registered customers and let administrators enable or disable their accounts.
- Show revenue from non-cancelled orders using purchase-time prices, total order count, the five best-selling products by quantity excluding cancelled orders, and alerts for products with fewer than five units. Include reminders for newly placed orders and low inventory.

## 5. Optional AI assistant — Complete

- Add a Buff Shop chatbot that searches the live catalog and retrieves order status by order number only for the authenticated owner. Restrict it to Buff Shop questions and decline unrelated requests.
- Load provider credentials from environment variables. Handle missing credentials and provider errors gracefully, keeping all core workflows usable without an API key.

## 6. Demonstration data, tests, and final verification — Complete

- Add a repeatable Django management command that creates one administrator, two customers, at least six products across Textbooks, Buff Apparel, and Devices, at least two products with fewer than five units, and five historical orders with one in each status.
- Cover authentication, role restrictions, disabled customers, cart quantity validation, successful and insufficient-stock checkout, duplicate submissions, inventory deduction and one-time cancellation restock, historical prices, pickup passcodes, order ownership and unauthorized access, admin stock updates, and analytics in pytest. Exercise the complete customer workflow from browsing through verified pickup and receipt.
- Document setup with uv, migrations, how to run the app and tests, the demo command, and local-only demo credentials in README.md. Verify from a fresh SQLite database with Django checks, Ruff, pytest, and a walkthrough of the customer and administrator pages.

Verification passed with 15 tests, Django system and migration checks, Ruff, two demo seed runs, and HTTP smoke checks for all three demo accounts. The full Windows drive prevented a fresh locked dependency install. Verification used compatible packages already available on the machine. Visual browser and live AI provider checks remain optional manual checks.
