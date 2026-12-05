# AUTOFRAG
## Production-Ready Direct-to-Consumer Fragrance E-Commerce Platform

![Python](https://img.shields.io/badge/Python-3.11+-blue)
![Flask](https://img.shields.io/badge/Flask-Backend-black)
![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL-336791)
![Supabase](https://img.shields.io/badge/Backend-Supabase-3ECF8E)
![Razorpay](https://img.shields.io/badge/Payments-Razorpay-2B84EA)
![Status](https://img.shields.io/badge/Status-Production%20Preparation-orange)

**AUTOFRAG is an India-focused, premium Direct-to-Consumer (D2C) fragrance e-commerce platform designed to deliver a sophisticated perfume-shopping experience, secure checkout, reliable order management, and scalable commerce infrastructure.**

Built using Python, Flask, PostgreSQL, Supabase, Vanilla JavaScript, and Razorpay, AUTOFRAG combines an editorial luxury storefront with production-oriented backend architecture.

The platform is designed around a guest-first shopping experience: customers can discover fragrances, save favourites, add products to their shopping bag, complete purchases, and track orders without creating an account.

---

# Table of Contents

1. Project Overview
2. Product Vision
3. Key Features
4. Technology Stack
5. System Architecture
6. Project Structure
7. Getting Started
8. Environment Configuration
9. Database Architecture
10. Application Modules
11. API Documentation
12. Authentication and Authorization
13. Security Architecture
14. Payment Integration
15. E-Commerce Business Logic
16. Frontend Architecture
17. SEO and Performance
18. Testing and Quality Assurance
19. Production Deployment
20. CI/CD and Release Management
21. Monitoring and Observability
22. Backup and Disaster Recovery
23. Privacy and Legal Compliance
24. Production Readiness Checklist
25. Troubleshooting
26. Development Guidelines
27. Future Roadmap
28. Documentation
29. License

---

# 1. Project Overview

AUTOFRAG is a full-stack fragrance commerce application built to support a modern online perfume business.

Unlike generic e-commerce templates, AUTOFRAG is designed specifically for fragrance discovery and purchasing.

The platform combines:

- Premium editorial storefront.
- Database-driven product catalogue.
- Fragrance discovery and recommendation.
- Multiple product variants and bottle sizes.
- Guest shopping cart.
- Wishlist functionality.
- Secure checkout.
- Razorpay payment integration.
- Order management and tracking.
- Inventory management.
- Coupon and discount management.
- Customer reviews.
- Administrative dashboard.
- Content management.
- SEO-friendly product pages.

### Project objectives

- Deliver an elegant and premium shopping experience.
- Minimize customer friction during checkout.
- Maintain accurate inventory and pricing.
- Protect customer and administrative information.
- Support reliable payment processing.
- Provide operational visibility to administrators.
- Build a maintainable and extensible commerce architecture.

### Current project status

The core application architecture, storefront, guest checkout, administrative features, database migrations (`001`–`011`), and security controls have been implemented, audited, and verified against both the automated suite (`37` passing `pytest` tests + `8/8` JS syntax checks) and live desktop/mobile browser testing.

Production launch remains conditional on external requirements documented in `PRODUCTION_READINESS_CHECKLIST.md` (live Razorpay merchant keys/webhook setup, real SKU photography, Grievance Officer entity updates, and Redis-backed rate limiting for multi-worker Gunicorn).

---

# 2. Product Vision

AUTOFRAG aims to become a premium online destination for discovering and purchasing fragrances.

The platform focuses on three primary experiences.

### Discovery

Help customers discover fragrances through:

- Fragrance families.
- Olfactory notes.
- Fragrance finder quiz.
- Product recommendations.
- Discovery sample collections.
- Editorial fragrance stories.

### Purchasing

Provide a simple and reliable purchasing journey:

- Browse products.
- Select bottle sizes.
- Check availability.
- Add products to the shopping bag.
- Apply coupons.
- Calculate delivery availability.
- Complete checkout.
- Pay using supported payment methods.

### Customer Experience

Build trust through:

- Transparent fragrance descriptions.
- Clear product information.
- Verified customer reviews.
- Order tracking.
- Customer support.
- Privacy disclosures.
- Clear shipping and return policies.

---

# 3. Key Features

## 3.1 Customer Storefront

The homepage includes:

- Announcement bar.
- Responsive navigation.
- Campaign hero section.
- Brand introduction.
- Best sellers.
- New arrivals.
- Fragrance families.
- Fragrance notes explorer.
- Olfactory experience.
- Perfume of the month.
- Discovery sets.
- Customer reviews.
- Brand story.
- Newsletter subscription.
- Footer navigation.

## 3.2 Product Catalogue

Database-driven catalogue with:

- Product categories.
- Collections.
- Gender classification.
- Fragrance families.
- Olfactory notes.
- Bottle sizes.
- Price filtering.
- Availability filtering.
- Search.
- Sorting.
- Pagination.

Supported sorting options:

- Featured.
- Price: Low to High.
- Price: High to Low.
- Newest.
- Popularity.
- Rating.

## 3.3 Product Details

Each product supports:

- Product image gallery.
- Image zoom.
- Bottle-size selection.
- Dynamic variant pricing.
- Compare-at pricing.
- Stock availability.
- Quantity selection.
- Add to Bag.
- Buy Now.
- Wishlist.
- Delivery PIN code checker.
- Fragrance description.
- Top, Heart and Base notes.
- Longevity and projection information.
- Ingredients and safety information.
- Customer reviews.
- Related products.
- Recently viewed products.

## 3.4 Fragrance Finder

The fragrance finder helps customers discover products through an interactive questionnaire.

Inputs include:

- Preferred fragrance family.
- Fragrance intensity.
- Occasion.
- Budget.
- Favourite notes.

The recommendation engine uses transparent attribute-based scoring to rank matching products.

Implementation:

`app/services/quiz_service.py`

## 3.5 Shopping Cart and Wishlist

### Shopping Cart

- Guest shopping support.
- Database-backed cart.
- Signed cart session cookie.
- Quantity updates.
- Product removal.
- Coupon application.
- Server-side price calculation.

### Wishlist

- Login-free wishlist.
- Browser localStorage persistence.
- Live wishlist count.
- Wishlist drawer.
- Add to Bag.
- Remove from Wishlist.

## 3.6 Checkout and Order Management

Checkout supports:

- Customer name.
- Email address.
- Indian mobile number.
- Delivery address.
- PIN code.
- Coupon validation.
- GST calculation.
- Shipping calculation.
- COD eligibility.
- Online payment.

Order management includes:

- Atomic order creation.
- Inventory validation.
- Order confirmation.
- Signed confirmation access.
- Shipment status.
- Order tracking.
- Cancellation and stock restoration.

## 3.7 Admin Dashboard

Access:

`/admin/login`

Administrative modules:

| Module | Functionality |
|---|---|
| Overview | Revenue, orders and business metrics |
| Products | Product creation and editing |
| Inventory | Stock management |
| Variants | Bottle sizes and pricing |
| Product Images | Upload and gallery management |
| Orders | Order processing and tracking |
| Coupons | Discount management |
| Reviews | Customer review moderation |
| Customers | Customer information and purchase history |
| CMS | Homepage and content management |
| Settings | Commerce, tax and shipping configuration |
| Customer Messages | Support and grievance management |
| Audit Logs | Administrative activity records |

Administrative access uses standalone `.env` credentials and signed Flask sessions.

---

# 4. Technology Stack

| Layer | Technology |
|---|---|
| Programming Language | Python |
| Backend Framework | Flask |
| Frontend | HTML5, CSS3, Vanilla JavaScript |
| Templates | Jinja2 |
| Database | PostgreSQL |
| Database Platform | Supabase |
| Object Storage | Supabase Storage |
| Payments | Razorpay |
| Application Server | Gunicorn |
| Testing | unittest / pytest |
| Version Control | Git |
| Deployment | Production-compatible WSGI hosting |

### Architectural restrictions

The project intentionally avoids:

- React.
- Next.js.
- Vue.
- Angular.
- Node.js backend.
- Firebase.

The application uses server-rendered Jinja templates and modular Vanilla JavaScript.

All sensitive business operations must remain server-side.

---

# 5. System Architecture

AUTOFRAG follows a modular Flask application architecture.

### High-level architecture

```text
                 CUSTOMER
                    |
                    v
              HTTPS / CDN
                    |
                    v
             GUNICORN SERVER
                    |
                    v
              FLASK APP
                    |
        +-----------+-----------+
        |           |           |
        v           v           v
      STORE      SERVICES     ADMIN
     BLUEPRINTS   LAYER      BLUEPRINTS
        |           |           |
        +-----------+-----------+
                    |
                    v
             SUPABASE CLIENT
                    |
             +------+------+
             |             |
             v             v
        PostgreSQL     Storage
             |
             v
       Transactional RPCs

             RAZORPAY
                 |
                 v
          Payment Webhooks
                 |
                 v
         Flask Verification
```

### Architectural principles

1. Separation of concerns.
2. Modular application structure.
3. Centralized configuration.
4. Server-side business validation.
5. Database-backed persistence.
6. Transactional inventory operations.
7. Secure session management.
8. Explicit authorization.
9. Testable service-layer logic.
10. Maintainable deployment configuration.

### Application factory

The Flask application is initialized through:

`app:create_app()`

Configuration environments:

- Development.
- Testing.
- Production.

Production configuration validation is implemented through `ProductionConfig.validate()`.

---

# 6. Project Structure

```text
autofrag/
│
├── app/
│   ├── __init__.py
│   ├── config.py
│   ├── extensions.py
│   │
│   ├── blueprints/
│   │   ├── store/
│   │   ├── products/
│   │   ├── cart/
│   │   ├── checkout/
│   │   ├── payments/
│   │   ├── coupons/
│   │   ├── reviews/
│   │   ├── content/
│   │   └── admin/
│   │
│   ├── middleware/
│   │   └── auth.py
│   │
│   ├── services/
│   │   ├── catalog_service.py
│   │   ├── cart_service.py
│   │   ├── pricing_service.py
│   │   ├── order_payment_service.py
│   │   ├── quiz_service.py
│   │   └── content_service.py
│   │
│   ├── validators/
│   │   └── schemas.py
│   │
│   ├── utils/
│   │   ├── cache.py
│   │   ├── rate_limit.py
│   │   ├── responses.py
│   │   └── logging_config.py
│   │
│   ├── templates/
│   │
│   └── static/
│       ├── css/
│       ├── js/
│       └── images/
│
├── migrations/
│   ├── 001_*.sql
│   ├── 002_*.sql
│   ├── ...
│   ├── 009_*.sql
│   └── README.md
│
├── scripts/
│   ├── migrate.py
│   ├── seed_dev.py
│   └── create_admin.py
│
├── tests/
│   ├── fake_supabase.py
│   └── ...
│
├── .env.example
├── .gitignore
├── requirements.txt
├── Procfile
├── run.py
│
├── LAUNCH_AND_DEPLOYMENT.md
├── UI.MD
├── DESIGN_AUDIT.md
├── FINAL_REDESIGN_REPORT.md
├── FINAL_QA_REPORT.md
└── README.md
```

---

# 7. Getting Started

## 7.1 Prerequisites

Install the following:

- Python 3.11 or compatible project-supported version.
- pip.
- Git.
- Supabase project.
- PostgreSQL database access for migrations.
- Razorpay account for payment integration.
- Node.js only if needed for the JavaScript syntax-check command.

## 7.2 Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/autofrag.git

cd autofrag
```

Replace the repository URL with the actual project URL.

## 7.3 Create a virtual environment

macOS / Linux:

```bash
python3 -m venv .venv

source .venv/bin/activate
```

Windows:

```powershell
python -m venv .venv

.venv\Scripts\activate
```

## 7.4 Install dependencies

```bash
python -m pip install --upgrade pip

pip install -r requirements.txt
```

## 7.5 Configure environment variables

```bash
cp .env.example .env
```

On Windows, copy `.env.example` to `.env` manually.

Configure all required environment variables before running the application.

## 7.6 Apply database migrations

Check migration status:

```bash
python3 scripts/migrate.py --status
```

Apply migrations:

```bash
python3 scripts/migrate.py
```

## 7.7 Seed demonstration data

```bash
python3 scripts/seed_dev.py
```

This command populates demonstration records.

**Never execute development seed scripts against production without reviewing their behavior and confirming that production data cannot be overwritten or contaminated.**

## 7.8 Run the application

```bash
python3 run.py
```

Default local address:

```text
http://127.0.0.1:5051
```

Administrative login:

```text
http://127.0.0.1:5051/admin/login
```

---

# 8. Environment Configuration

AUTOFRAG uses environment variables for application configuration and sensitive credentials.

The authoritative environment variable template is `.env.example`.

### Important configuration categories

| Category | Configuration |
|---|---|
| Application | Environment and application settings |
| Security | Flask secret and session settings |
| Database | Database connection |
| Supabase | URL and API credentials |
| Authentication | Admin login credentials |
| Payments | Razorpay credentials |
| Deployment | Public application URL and allowed origins |
| Commerce | Shipping, tax and business rules |

### Supabase configuration

Required configuration documented by the project:

```env
SUPABASE_URL=
SUPABASE_PUBLISHABLE_KEY=
SUPABASE_ANON_KEY=
SUPABASE_SECRET_KEY=
SUPABASE_SERVICE_ROLE_KEY=
SUPABASE_JWKS_URL=
DATABASE_URL=
```

Use the appropriate supported key variant for your installed Supabase integration. Do not populate both aliases unnecessarily.

### Admin configuration

```env
ADMIN_LOGIN_EMAIL=
ADMIN_LOGIN_PASSWORD=
```

Use a unique, strong password.

### Razorpay configuration

```env
RAZORPAY_KEY_ID=
RAZORPAY_KEY_SECRET=
RAZORPAY_WEBHOOK_SECRET=
```

Only use live credentials after merchant approval and successful end-to-end payment testing.

### Important security rules

- Never commit `.env`.
- Never expose secret keys in JavaScript.
- Never expose service-role credentials in templates.
- Never place Razorpay secret keys in frontend code.
- Never print passwords or tokens in application logs.
- Use separate credentials for development, testing and production.
- Rotate credentials immediately if exposed.

---

# 9. Database Architecture

AUTOFRAG uses Supabase PostgreSQL.

The existing database architecture contains 29 tables across nine ordered migrations.

### Database domains

**Identity and Audit**

- profiles
- addresses
- admin_roles
- audit_logs

**Catalogue and Inventory**

- categories
- collections
- products
- product_variants
- product_images
- fragrance_notes
- product_notes
- inventory
- inventory_movements

**Shopping**

- carts
- cart_items
- wishlists
- wishlist_items

**Orders and Payments**

- orders
- order_items
- payments
- payment_events
- shipment_events
- coupons
- coupon_redemptions

**Customer Engagement and CMS**

- reviews
- newsletter_subscribers
- contact_messages
- site_settings
- homepage_banners

### Migration management

Migration files are located in:

```text
migrations/
```

Migration runner:

```bash
python3 scripts/migrate.py
```

Check status:

```bash
python3 scripts/migrate.py --status
```

### Database production requirements

Before production deployment:

- Apply all migrations in a staging environment.
- Verify migration ordering.
- Validate database constraints.
- Verify foreign-key relationships.
- Confirm RLS policies.
- Verify PostgREST permissions.
- Review transactional RPC functions.
- Test inventory concurrency.
- Test order cancellation and stock restoration.
- Confirm backup and recovery procedures.

Never manually modify the production schema without a reviewed migration.

### Row Level Security

RLS is enabled across the documented database tables.

Production verification must establish that:

- Public users can access only intended public data.
- Customers cannot read another customer's private information.
- Guest cart access is restricted to its owner.
- Administrative operations require appropriate authorization.
- Storage uploads follow the intended access policies.
- Sensitive database operations cannot be bypassed through exposed API permissions.

---

# 10. Application Modules

### Storefront

Responsible for:

- Homepage.
- Brand pages.
- Navigation.
- Editorial content.
- Static and policy pages.

### Products

Responsible for:

- Product listing.
- Product details.
- Product variants.
- Filtering.
- Sorting.
- Product search.
- Product recommendations.

### Cart

Responsible for:

- Guest cart sessions.
- Cart persistence.
- Quantity updates.
- Cart validation.

### Checkout

Responsible for:

- Customer details.
- Delivery address.
- Order creation.
- Server-side pricing.
- Inventory validation.

### Payments

Responsible for:

- Razorpay order initialization.
- Payment verification.
- Webhook processing.
- Payment reconciliation.

### Coupons

Responsible for:

- Coupon validation.
- Redemption limits.
- Discount calculation.
- Expiration.
- Customer eligibility.

### Reviews

Responsible for:

- Customer reviews.
- Review retrieval.
- Review moderation.

### Content

Responsible for:

- Contact messages.
- Newsletter.
- FAQs.
- Policies.
- CMS content.

### Admin

Responsible for:

- Product administration.
- Inventory.
- Orders.
- Customers.
- Coupons.
- Reviews.
- CMS.
- Business settings.
- Audit records.

---

# 11. API Documentation

All application APIs use the `/api/v1/` namespace.

### Catalogue and discovery

| Method | Endpoint |
|---|---|
| GET | `/api/v1/products` |
| GET | `/api/v1/products/facets` |
| GET | `/api/v1/products/<slug>` |
| GET | `/api/v1/pincodes/<pincode>/check` |
| POST | `/api/v1/fragrance-finder/recommend` |

### Reviews

| Method | Endpoint |
|---|---|
| GET | `/api/v1/products/<id>/reviews` |

### Cart and coupons

| Method | Endpoint |
|---|---|
| GET | `/api/v1/cart` |
| POST | `/api/v1/cart/items` |
| PATCH | `/api/v1/cart/items/<variant_id>` |
| DELETE | `/api/v1/cart/items/<variant_id>` |
| POST | `/api/v1/cart/coupon` |
| POST | `/api/v1/coupons/validate` |

### Checkout and payments

| Method | Endpoint |
|---|---|
| POST | `/api/v1/checkout/orders` |
| POST | `/api/v1/payments/razorpay/verify` |
| POST | `/api/v1/payments/razorpay/webhook` |

### Content

| Method | Endpoint |
|---|---|
| POST | `/api/v1/newsletter/subscribe` |
| POST | `/api/v1/contact` |
| GET | `/health` |
| GET | `/health/ready` |

### Admin APIs

Administrative APIs cover:

- Authentication (`POST /admin/login`, `POST /admin/logout` with CSRF, `POST /api/v1/admin/login`).
- Dashboard overview.
- Products & product variants.
- Inventory & stock adjustments.
- Product notes & product images.
- Orders (with optional `limit`/`offset` pagination) & status updates.
- Customers (`GET /api/v1/admin/customers`).
- Audit logs (`GET /api/v1/admin/audit-logs`).
- Coupons, reviews, settings, homepage banners, and customer messages.

All administrative write operations must enforce authorization and CSRF protection.

---

# 12. Authentication and Authorization

AUTOFRAG follows a guest-first customer experience.

Customer registration is not required for shopping.

### Customer access

Customers can:

- Browse the catalogue.
- Use the fragrance finder.
- Maintain a local wishlist.
- Use a signed guest cart.
- Checkout without creating an account.
- Track orders using order number and checkout contact information.

### Administrator access

Administrative access uses:

- Environment-based credentials.
- Flask signed sessions.
- HTTP-only session cookies.
- Admin authorization decorators.
- CSRF protection.
- Audit logging.

### Production authentication requirements

Before launch, verify:

- Strong administrator password.
- Secure session cookie configuration.
- HTTPS-only cookies.
- Appropriate session expiration.
- Session invalidation on logout.
- Protection against session fixation.
- Login rate limiting.
- Secure password rotation.
- Authorization on every sensitive admin endpoint.

Do not assume that hiding administrative links in the frontend provides security.

Authorization must be enforced on the backend.

---

# 13. Security Architecture

Security is a fundamental requirement for AUTOFRAG because the application processes customer details, addresses, orders and payments.

### Existing security mechanisms

| Mechanism | Purpose |
|---|---|
| CSRF protection | Protect state-changing requests |
| RLS | Restrict database access |
| Signed cookies | Protect guest cart sessions |
| HTTP-only cookies | Reduce JavaScript cookie access |
| Server-side pricing | Prevent price manipulation |
| HMAC verification | Verify payment signatures |
| Rate limiting | Reduce automated abuse |
| HTML escaping | Reduce DOM XSS exposure |
| Security headers | Harden browser responses |
| Audit logging | Record sensitive administrative actions |
| Upload validation | Restrict uploaded file types |

### Additional production security requirements

The following require independent implementation review and verification.

**Transport Security**

- HTTPS everywhere.
- Secure cookie configuration.
- HSTS after HTTPS deployment is verified.
- Correct reverse-proxy configuration.

**Application Security**

- Validate all incoming input.
- Use parameterized database operations.
- Enforce authorization at every protected endpoint.
- Restrict file upload types and sizes.
- Prevent unrestricted file access.
- Protect against open redirects.
- Prevent sensitive information from appearing in error messages.

**Infrastructure Security**

- Keep production secrets outside source control.
- Restrict database network access where supported.
- Use least-privilege credentials.
- Restrict administrator access.
- Monitor unusual traffic.
- Keep dependencies updated.

**Dependency Security**

Regularly inspect dependencies:

```bash
pip list --outdated
```

Use a dependency vulnerability scanner such as:

```bash
pip-audit
```

Review findings before upgrading production dependencies.

### Security incident response

If a security incident occurs:

1. Identify the affected service.
2. Restrict access if necessary.
3. Revoke exposed credentials.
4. Preserve relevant logs.
5. Investigate the incident.
6. Restore secure operation.
7. Assess customer-data exposure.
8. Follow applicable notification obligations.

---

# 14. Payment Integration

AUTOFRAG uses Razorpay for online payments.

### Payment architecture

1. Customer submits checkout.
2. Flask validates the cart.
3. Backend recalculates prices.
4. Backend validates inventory.
5. Server creates the Razorpay order.
6. Customer completes payment.
7. Backend verifies payment signature.
8. Webhook events are authenticated.
9. Payment and order status are reconciled.

### Security requirements

- Razorpay secret credentials remain server-side.
- Payment signatures must be verified.
- Webhook signatures must be verified.
- Webhook processing must be idempotent.
- Payment amounts must be checked against server-side order records.
- Duplicate events must not create duplicate order actions.
- Failed payments must be handled safely.

### Payment testing checklist

- Successful payment.
- Failed payment.
- Cancelled payment.
- Invalid signature.
- Invalid webhook signature.
- Duplicate webhook.
- Delayed webhook.
- Payment amount mismatch.
- Network interruption.
- Customer refresh during payment.
- Order reconciliation after payment.

### Important production requirement

Razorpay integration being implemented in code does not mean live payments are activated.

Before launch:

- Complete Razorpay merchant KYC.
- Obtain production merchant approval.
- Configure live credentials.
- Configure the production webhook URL.
- Verify live-mode payment behavior.
- Verify payment reconciliation.
- Confirm refund handling.
- Reconcile payment records with orders.

---

# 15. E-Commerce Business Logic

### Server-side pricing

All financial calculations must happen on the backend.

The pricing service handles:

- Product subtotal.
- Coupon discounts.
- Minimum purchase requirements.
- Maximum discount caps.
- Redemption limits.
- GST calculations.
- Shipping fees.
- Complimentary shipping thresholds.
- COD eligibility.

Frontend prices must never be trusted as authoritative.

### Inventory management

AUTOFRAG uses transactional inventory operations.

The documented `create_order_atomic` RPC uses database row locking to protect inventory during order creation.

Production testing must verify:

- Concurrent purchases.
- Stock exhaustion.
- Duplicate order submissions.
- Cancellation.
- Stock restoration.
- Inventory movement records.
- Payment failures and stock reservation behavior.

### Order tracking

Customers can access:

`/track-order`

Tracking requires the order number and checkout email or phone number.

Production verification must confirm that the endpoint does not reveal orders through guessable identifiers or insufficient customer verification.

---

# 16. Frontend Architecture

AUTOFRAG uses server-rendered Jinja templates with modular JavaScript.

### Design system

**Primary colours**

| Token | Colour |
|---|---|
| Warm Ivory | `#F3EFE8` |
| Deep Ink | `#201E1A` |
| Warm Sand | `#D7C8B5` |
| Burnt Amber | `#A65F3D` |
| Deep Moss | `#3E4438` |
| Rich Charcoal | `#171715` |

**Typography**

- Instrument Serif: Editorial headings.
- DM Sans: Body text and interface elements.

### Frontend production requirements

- Responsive layouts.
- Mobile navigation.
- Accessible forms.
- Keyboard navigation.
- Image optimization.
- Lazy loading where appropriate.
- Consistent error messages.
- Loading states.
- Empty states.
- Form validation.
- Accessible colour contrast.
- Graceful handling of API failures.

### Browser testing

Test supported current versions of:

- Google Chrome.
- Safari.
- Firefox.
- Microsoft Edge.

Test both desktop and mobile viewports.

---

# 17. SEO and Performance

### Existing SEO functionality

- Page titles.
- Meta descriptions.
- Canonical URLs.
- Open Graph metadata.
- Twitter Cards.
- Product structured data.
- Dynamic sitemap.
- Robots.txt.

### Production SEO requirements

- Unique metadata for every product.
- Accurate product prices and availability in structured data.
- Correct canonical URLs.
- No accidental indexing of staging environments.
- Optimized images.
- Descriptive image alt text.
- Valid sitemap.
- No broken internal links.

### Performance optimization

Recommended areas for ongoing optimization:

- Database query efficiency.
- Appropriate database indexes.
- Cache frequently requested catalogue data.
- Optimize image dimensions and formats.
- Minimize unnecessary JavaScript.
- Reduce CSS payload.
- Enable compression.
- Configure static asset caching.
- Monitor Core Web Vitals.

The application already documents a 30-second TTL cache for product facets.

Any additional caching must respect inventory, price and order correctness.

---

# 18. Testing and Quality Assurance

AUTOFRAG includes automated tests using unittest and pytest-compatible tooling.

### Run automated tests

```bash
.venv/bin/pytest -v
# or
.venv/bin/python -m unittest discover -s tests -v
```

### JavaScript syntax checks

```bash
for f in app/static/js/*.js; do
    node --check "$f" || exit 1
done
```

### Important testing areas

**Unit Testing**

- Pricing calculations.
- Coupon validation.
- Indian phone validation.
- PIN code validation.
- Quiz scoring.
- Product validation.
- Inventory calculations.

**Integration Testing**

- Guest cart.
- Checkout.
- Order creation.
- Razorpay verification.
- Webhook processing.
- Admin operations.
- Database migrations.

**Security Testing**

- CSRF validation.
- Unauthorized administrative requests.
- RLS isolation.
- Session security.
- Input validation.
- XSS protection.
- Rate limiting.

**Browser Testing**

- Homepage.
- Shop.
- Product detail.
- Fragrance finder.
- Wishlist.
- Cart.
- Checkout.
- Order confirmation.
- Order tracking.
- Admin dashboard.

### Recommended additional tests

- Concurrent inventory updates.
- Duplicate checkout requests.
- Webhook replay attempts.
- Database connection failures.
- Storage upload failures.
- Expired sessions.
- Production configuration validation.
- Backup restoration.
- Load and stress testing.

### Release acceptance criteria

Do not deploy a release if:

- Critical tests fail.
- Security checks fail.
- Database migrations are unverified.
- Checkout calculations are incorrect.
- Payment verification fails.
- Customer data can be accessed without authorization.
- Critical frontend journeys are broken.

---

# 19. Production Deployment

Production deployment must use a production WSGI server.

The project includes a Gunicorn Procfile entrypoint.

### Production entrypoint

```bash
gunicorn "app:create_app('production')"
```

The Procfile contains the configured production entrypoint.

### Deployment prerequisites

Before deploying:

1. Configure production environment variables.
2. Configure production Supabase credentials.
3. Apply reviewed database migrations.
4. Configure production admin credentials.
5. Configure production Razorpay credentials when approved.
6. Set production application URL.
7. Configure allowed origins.
8. Configure HTTPS.
9. Configure persistent database backups.
10. Verify health endpoint.
11. Run automated tests.
12. Complete staging verification.

### Hosting architecture

A typical deployment architecture:

```text
                CUSTOMER
                   |
                   v
              DNS / HTTPS
                   |
                   v
              CDN / WAF
                   |
                   v
          APPLICATION HOSTING
                   |
                   v
             GUNICORN
                   |
                   v
               FLASK
                   |
          +--------+--------+
          |                 |
          v                 v
       SUPABASE          RAZORPAY
          |
     +----+----+
     |         |
     v         v
 POSTGRES    STORAGE
```

The application host must support:

- Python runtime.
- Gunicorn.
- Environment variables.
- HTTPS or trusted HTTPS termination.
- Persistent application logs.
- Health checks.
- Restart policies.
- Appropriate resource limits.

### Production configuration

Use:

```text
APP_ENV=production
```

Use the actual environment variable names supported by the application configuration.

Ensure:

- Debug mode is disabled.
- Strong Flask secret key is configured.
- Production database credentials are used.
- Production origins are restricted.
- Secure cookies are enabled.
- Error pages do not expose internal details.

### Health & Readiness endpoints

The application exposes:

```text
GET /health
GET /health/ready
```

Expected documented responses:

```json
{
  "ok": true,
  "status": "healthy"
}
```

`/health/ready` verifies Supabase connectivity and returns `503` (`{"ok": false, "status": "degraded", "database": "unavailable"}`) if the database is unreachable.

A successful HTTP response should not be treated as proof that every external dependency is operational.

For production monitoring, separately monitor database connectivity, payment processing, storage availability and background operational dependencies.

### Database migration deployment

Recommended release procedure:

1. Take or verify a recoverable database backup.
2. Review pending migrations.
3. Test migrations against staging.
4. Confirm backward compatibility where required.
5. Apply migrations to production.
6. Deploy the matching application release.
7. Verify application health.
8. Test critical customer journeys.
9. Monitor application errors.

Avoid running schema-changing migrations independently on multiple application instances without migration locking and deployment coordination.

---

# 20. CI/CD and Release Management

A production application should use an automated build and deployment pipeline.

### Recommended CI pipeline

```text
        CODE PUSH
            |
            v
       INSTALL DEPENDENCIES
            |
            v
       PYTHON TESTS
            |
            v
      JAVASCRIPT CHECKS
            |
            v
      SECURITY SCANNING
            |
            v
       BUILD VALIDATION
            |
            v
      STAGING DEPLOYMENT
            |
            v
       SMOKE TESTS
            |
            v
      PRODUCTION APPROVAL
            |
            v
      PRODUCTION RELEASE
```

### Recommended GitHub Actions checks

- Python test execution.
- JavaScript syntax validation.
- Dependency vulnerability scanning.
- Secret scanning.
- Migration validation.
- Build verification.

These are recommended pipeline stages, not claims that an existing CI workflow has already been configured.

### Release management

Every production release should have:

- Version number.
- Release notes.
- Database migration details.
- Test results.
- Deployment timestamp.
- Rollback instructions.

### Rollback strategy

If a release causes a critical failure:

1. Stop further rollout.
2. Assess whether database changes are involved.
3. Restore the previous compatible application release.
4. Preserve payment and order records.
5. Restore database backups only when necessary and after assessing data loss.
6. Verify checkout and order tracking.
7. Investigate the cause before redeployment.

Never assume that reverting application code automatically reverses database migrations.

---

# 21. Monitoring and Observability

Production monitoring is essential for identifying failures before they significantly affect customers.

### Application monitoring

Monitor:

- HTTP 5xx errors.
- Request latency.
- Application crashes.
- Worker availability.
- Database failures.
- Payment verification failures.
- Checkout failures.
- Webhook processing failures.
- Rate-limit events.

### Business monitoring

Track:

- Total orders.
- Paid revenue.
- Average order value.
- Checkout conversion.
- Payment success rate.
- Coupon usage.
- Cancellation rate.
- Low-stock products.
- Product popularity.

### Recommended monitoring tools

Choose appropriate tools for your hosting environment:

- Sentry for application error reporting.
- UptimeRobot or an equivalent service for availability monitoring.
- Hosting provider metrics for resource monitoring.
- Supabase monitoring for database and storage health.

These are recommendations; external integrations should be configured separately.

### Logging guidelines

Use structured application logs where possible.

Never log:

- Passwords.
- Secret keys.
- Authentication tokens.
- Full payment credentials.
- Unnecessary customer personal information.

Retain operational logs according to a documented retention policy.

---

# 22. Backup and Disaster Recovery

A production commerce application must have a tested recovery strategy.

### Database backup

Enable appropriate Supabase database backups.

Where available and appropriate, configure:

- Automated backups.
- Point-in-time recovery.
- Backup retention.
- Recovery testing.

### Storage backup

Product photography and other business assets should have an independent backup strategy.

Do not assume database backups also protect Supabase Storage objects.

### Disaster recovery procedure

1. Identify the affected infrastructure.
2. Determine the scope of data loss.
3. Select the appropriate recovery point.
4. Restore the database.
5. Verify database integrity.
6. Restore required storage assets.
7. Restart application services.
8. Verify customer and admin access.
9. Test checkout and payment reconciliation.
10. Document the incident.

### Recovery objectives

Define two measurable operational targets:

**RPO — Recovery Point Objective**

How much recent data can the business afford to lose?

**RTO — Recovery Time Objective**

How long can the application remain unavailable?

Set these targets according to the business's actual requirements and verify them through recovery exercises.

---

# 23. Privacy and Legal Compliance

AUTOFRAG operates in India and processes customer information.

Compliance must be reviewed before real customer traffic.

### Customer information

The application may process:

- Customer name.
- Email address.
- Mobile number.
- Delivery address.
- Order history.
- Payment references.
- Customer support messages.

### Privacy requirements

- Publish an accurate privacy policy.
- Explain data collection purposes.
- Provide appropriate privacy notices.
- Collect only necessary information.
- Restrict access to customer information.
- Establish retention and deletion procedures.
- Protect personal data.
- Document grievance handling.
- Review applicable consent requirements.
- Assess third-party data processors.

### Indian regulatory review

Obtain qualified legal and accounting advice concerning:

- Digital Personal Data Protection Act, 2023 and applicable rules.
- Consumer Protection Act and E-Commerce Rules.
- Applicable 2026 amendments.
- GST registration and tax treatment.
- HSN classification.
- Legal Metrology requirements.
- Cosmetics Rules.
- Product ingredient and safety disclosures.
- Grievance officer requirements.
- Packaging and product labelling.
- Perfume transportation and courier restrictions.

### Perfume shipping

Perfumes can contain alcohol and may be subject to transport restrictions.

Before promising nationwide delivery:

- Obtain Safety Data Sheets (SDS) for every relevant SKU.
- Confirm courier acceptance.
- Verify surface and air transport restrictions.
- Confirm packaging requirements.
- Document approved delivery methods.

Do not promise delivery methods that have not been verified with the logistics provider.

---

# 24. Production Readiness Checklist

This checklist is the final release gate for AUTOFRAG.

Items should only be marked complete after actual verification.

## A. Application

- [ ] Application starts successfully in production configuration.
- [ ] Debug mode disabled.
- [ ] Production error handling verified.
- [ ] Environment validation successful.
- [ ] Application factory tested.
- [ ] All required blueprints registered.
- [ ] No development-only configuration exposed.

## B. Database

- [ ] All migrations applied.
- [ ] Database schema verified.
- [ ] RLS policies independently tested.
- [ ] Database grants reviewed.
- [ ] Transactional RPCs tested.
- [ ] Inventory concurrency tested.
- [ ] Database backups enabled.
- [ ] Database restoration tested.

## C. Security

- [ ] Strong production SECRET_KEY configured.
- [ ] Production secrets protected.
- [ ] Admin password strengthened.
- [ ] HTTPS enabled.
- [ ] Secure cookie settings verified.
- [ ] CSRF protection tested.
- [ ] XSS protection reviewed.
- [ ] SQL injection protection reviewed.
- [ ] Admin authorization tested.
- [ ] Rate limiting tested.
- [ ] File uploads tested.
- [ ] Security headers verified.
- [ ] Dependency vulnerability scan completed.

## D. E-Commerce

- [ ] Real product catalogue uploaded.
- [ ] Product variants verified.
- [ ] Inventory verified.
- [ ] Product prices verified.
- [ ] GST rules verified.
- [ ] Shipping rules verified.
- [ ] Coupon rules tested.
- [ ] COD eligibility tested.
- [ ] Cart persistence tested.
- [ ] Guest checkout tested.
- [ ] Order tracking security verified.
- [ ] Order cancellation tested.

## E. Payments

- [ ] Razorpay KYC approved.
- [ ] Live merchant credentials configured.
- [ ] Webhook endpoint configured.
- [ ] Payment signature verification tested.
- [ ] Webhook signature verification tested.
- [ ] Duplicate webhook handling tested.
- [ ] Failed payment handling tested.
- [ ] Payment reconciliation verified.
- [ ] Refund process verified.

## F. Frontend and Experience

- [ ] Real product photography uploaded.
- [ ] Placeholder images removed.
- [ ] Mobile responsiveness tested.
- [ ] Desktop experience tested.
- [ ] Checkout usability tested.
- [ ] Navigation verified.
- [ ] Product details verified.
- [ ] Empty states tested.
- [ ] Error states tested.
- [ ] Accessibility reviewed.

## G. Infrastructure

- [ ] Production hosting configured.
- [ ] Gunicorn running.
- [ ] HTTPS configured.
- [ ] Domain configured.
- [ ] DNS verified.
- [ ] Health monitoring configured.
- [ ] Application logging configured.
- [ ] Error monitoring configured.
- [ ] Backup policy configured.
- [ ] Recovery procedure tested.

## H. Business and Compliance

- [ ] Legal entity details configured.
- [ ] Grievance officer details configured.
- [ ] Privacy policy reviewed.
- [ ] Terms and conditions reviewed.
- [ ] Shipping policy reviewed.
- [ ] Cancellation policy reviewed.
- [ ] Returns policy reviewed.
- [ ] GST and HSN reviewed.
- [ ] Product labelling verified.
- [ ] SDS documentation obtained.
- [ ] Courier restrictions confirmed.

**Production launch approval should only happen after all critical release blockers have been resolved and documented.**

---

# 25. Troubleshooting

### Application fails to start

Check:

- Python version.
- Virtual environment.
- Installed dependencies.
- Environment variables.
- Flask configuration.
- Application logs.

### Supabase connection errors

Check:

- Supabase URL.
- Correct API key.
- Database availability.
- Database credentials.
- RLS policies.
- Database grants.

### Database migration failures

Check:

```bash
python3 scripts/migrate.py --status
```

Review migration execution logs and database schema before retrying.

Do not blindly rerun partially completed migrations.

### Razorpay payment failures

Check:

- Correct environment.
- Correct key ID.
- Matching key secret.
- Payment signature.
- Webhook configuration.
- Webhook secret.
- Server logs.
- Payment event records.

### Cart persistence problems

Check:

- Cookie configuration.
- Cookie expiration.
- HTTPS settings.
- Guest cart ownership.
- Database cart records.
- Cart session validation.

### Static assets not loading

Check:

- Static file paths.
- Template references.
- Deployment asset configuration.
- Browser console.
- Network response status.
- Caching configuration.

---

# 26. Development Guidelines

All contributors should follow these principles.

### Backend

- Keep route handlers focused.
- Move business logic into service modules.
- Validate all external inputs.
- Use server-side calculations.
- Handle exceptions safely.
- Avoid exposing internal errors.
- Keep sensitive operations protected.

### Database

- Use version-controlled migrations.
- Avoid undocumented schema changes.
- Enforce integrity constraints.
- Verify RLS policies.
- Test transactional operations.
- Preserve historical order information.

### Frontend

- Keep JavaScript modular.
- Avoid unnecessary dependencies.
- Escape dynamic content.
- Preserve responsive behavior.
- Maintain consistent design tokens.
- Provide accessible interactive components.

### Security

- Never commit credentials.
- Never trust client-side prices.
- Never bypass authorization.
- Never expose secret keys.
- Review dependencies regularly.
- Test security-sensitive changes.

### Git workflow

Recommended branch structure:

```text
main
develop
feature/*
bugfix/*
hotfix/*
```

Recommended commit convention:

```text
feat: add fragrance recommendation feature

fix: correct cart quantity validation

security: strengthen admin authorization

perf: optimize product catalogue queries

docs: update production deployment guide

test: add payment webhook integration tests
```

---

# 27. Future Roadmap

The following features are potential future improvements and are not represented as already implemented.

### Intelligent Fragrance Discovery

- AI fragrance concierge.
- Personalized scent recommendations.
- Customer fragrance preference profiles.
- Natural-language product discovery.
- Fragrance comparison assistant.

### Customer Retention

- Loyalty programme.
- Referral programme.
- Replenishment reminders.
- Personalized offers.
- Customer segmentation.

### Commerce Expansion

- Gift packaging.
- Subscription fragrance boxes.
- Advanced promotional campaigns.
- Additional logistics integrations.
- Automated refund workflows.

### Business Intelligence

- Advanced sales analytics.
- Customer lifetime value.
- Product profitability.
- Inventory forecasting.
- Marketing attribution.
- Conversion funnel analysis.

### Infrastructure Evolution

- Background task processing.
- Distributed caching.
- Dedicated observability.
- Automated deployment pipelines.
- Load testing.
- Advanced disaster recovery.

Future features should be introduced without compromising the platform's existing security and architectural principles.

---

# 28. Companion Documentation

Additional project documentation:

| Document | Purpose |
|---|---|
| `APPLICATION_AUDIT_REPORT.md` | Full-stack architecture, security, and performance audit |
| `BUG_REPORT.md` | Discovered bugs, root causes, fixes, and verification |
| `TESTING_REPORT.md` | Automated, API, security, responsive, and browser test results |
| `PRODUCTION_READINESS_CHECKLIST.md` | Production readiness checklist and launch blockers |
| `migrations/README.md` | Database architecture and migrations (`001`–`011`) |
| `docs/DATABASE_OPERATIONS.md` | Database backup/restore, migrations, and webhook reconciliation |
| `docs/SECURITY_AUDIT.md` | Security controls and hardening summary |
| `docs/TESTING.md` | Testing architecture and `FakeSupabase` guide |
| `docs/production.md` | Production configuration and deployment guide |

---

# 29. License

This project is licensed under the MIT License — see [LICENSE](LICENSE) for full details.

---

# Final Production Philosophy

AUTOFRAG is designed to be more than a simple perfume shopping website.

It is intended to be a reliable digital commerce platform where customers can discover fragrances, understand products, purchase confidently, and receive a consistent experience.

Production readiness is not a single deployment event.

It requires continuous attention to:

- Security.
- Reliability.
- Customer experience.
- Data integrity.
- Payment correctness.
- Performance.
- Privacy.
- Operational monitoring.
- Recovery planning.

**Build for customer trust. Engineer for reliability. Optimize for growth.**

**AUTOFRAG — Discover Your Signature Scent.**
