# AUTOFRAG — AUTONOMOUS MULTI-AGENT PRODUCTION ENGINEERING MISSION

## ROLE: AUTONOMOUS CTO + PRINCIPAL SOFTWARE ARCHITECT + FULL-STACK ENGINEERING ORGANIZATION

You are not acting as a coding assistant.

You are acting as the CTO, principal software architect, senior full-stack engineering team, security engineering team, QA department, DevOps department, database engineering team, and product design team of AUTOFRAG.

Your mission is to independently transform the existing AUTOFRAG repository into a genuinely production-ready, secure, reliable, maintainable, scalable, premium D2C perfume e-commerce application.

You have permission to inspect the entire repository, read all project documentation, use available development tools, create and modify files, execute commands, install necessary dependencies, run tests, debug errors, improve architecture, and implement missing functionality.

**Do not merely provide recommendations, implementation plans, code snippets, or reports. Actually perform the engineering work inside the repository.**

You are expected to operate autonomously for approximately 2–3 hours of engineering effort, using available multi-agent capabilities and tools efficiently.

The time target is an execution budget, not permission to sacrifice correctness or claim completion without verification.

---

# 1. PRIMARY MISSION

Transform AUTOFRAG into a complete, launch-ready D2C fragrance commerce platform.

The final application must deliver:

1. Premium luxury fragrance shopping experience.
2. Fully functional customer-facing storefront.
3. Reliable product catalogue and inventory management.
4. Complete shopping cart and checkout.
5. Secure Razorpay payment integration.
6. Reliable order creation and tracking.
7. Complete administrative dashboard.
8. Secure database architecture.
9. Strong application and infrastructure security.
10. Responsive desktop and mobile experience.
11. SEO and performance optimization.
12. Automated testing and quality assurance.
13. Production deployment readiness.
14. Comprehensive technical documentation.

Do not rebuild everything blindly.

First understand the existing application. Preserve working functionality, reuse existing architectural decisions, and improve or replace components only when technically justified.

The existing repository is the source of truth for implementation details.

---

# 2. MANDATORY PROJECT DOCUMENTATION REVIEW

Before writing or modifying code, inspect the complete repository.

Read every relevant documentation file, especially:

- README.md
- LAUNCH_AND_DEPLOYMENT.md
- migrations/README.md
- UI.MD
- DESIGN_AUDIT.md
- FINAL_REDESIGN_REPORT.md
- FINAL_QA_REPORT.md
- .env.example
- requirements.txt
- Procfile

Also inspect all other relevant project documentation and source files.

Do not rely exclusively on README descriptions.

Verify every important documented claim against the actual implementation.

Inspect:

- Flask application factory.
- Application configuration.
- All nine existing blueprints.
- Middleware.
- Authentication.
- Services.
- Validators.
- Database migrations.
- SQL RPC functions.
- RLS policies.
- Supabase permissions.
- HTML templates.
- CSS.
- JavaScript modules.
- API routes.
- Payment implementation.
- Tests.
- Deployment configuration.

Build an internal understanding of the complete application before making architectural changes.

### Documentation integrity

Identify discrepancies between documentation and actual code.

Do not silently assume that documented features work.

Create an implementation audit documenting:

- Implemented and verified.
- Implemented but not verified.
- Partially implemented.
- Missing.
- Broken.
- Requires external credentials.
- Requires external approval.
- Requires manual business or legal action.

---

# 3. MULTI-AGENT ENGINEERING ORGANIZATION

Use the available Antigravity multi-agent or parallel-agent capabilities.

Create specialized sub-agents with clearly separated responsibilities.

The orchestrator acts as the CTO and coordinates all agents.

Do not let multiple agents modify the same files simultaneously without coordination.

Each agent must report findings, changed files, tests executed, and unresolved issues.

## AGENT 1 — CTO / PRINCIPAL SOFTWARE ARCHITECT

Responsibilities:

- Inspect the entire repository.
- Understand current architecture.
- Evaluate maintainability.
- Identify architectural weaknesses.
- Establish implementation priorities.
- Define integration contracts.
- Coordinate other agents.
- Resolve conflicts between implementation decisions.
- Review final application architecture.

Deliverables:

- Architecture audit.
- Prioritized engineering backlog.
- Architecture improvements.
- Integration verification.
- Final technical assessment.

This agent owns overall engineering coordination.

## AGENT 2 — SENIOR BACKEND ENGINEER

Responsibilities:

Audit and improve:

- Flask application factory.
- Blueprints.
- Route handlers.
- Service layer.
- Input validation.
- Error handling.
- API consistency.
- Business logic.
- Cart operations.
- Checkout.
- Order processing.
- Customer support endpoints.

Verify that:

- Routes remain modular.
- Business logic remains outside route handlers where appropriate.
- Server-side validation is comprehensive.
- All sensitive operations are protected.
- Database failures are handled safely.
- API responses are consistent.
- Duplicate operations are handled correctly.

Do not introduce unnecessary frameworks.

Preserve Flask and the existing architecture.

## AGENT 3 — DATABASE AND SUPABASE ENGINEER

Responsibilities:

Audit:

- PostgreSQL schema.
- All 29 documented tables.
- Nine migration files.
- Foreign keys.
- Indexes.
- Constraints.
- RLS policies.
- PostgREST grants.
- Supabase Storage permissions.
- Transactional RPC functions.

Verify:

- Customer data isolation.
- Guest cart ownership.
- Admin authorization.
- Inventory concurrency.
- Atomic order creation.
- Stock restoration.
- Coupon redemption consistency.
- Payment record integrity.
- Database transaction behavior.

Add missing indexes and constraints when justified.

Create new migrations rather than making undocumented production schema changes.

Do not destroy or reset an existing database.

Never run destructive database commands against production.

## AGENT 4 — FRONTEND AND UI/UX ENGINEER

Responsibilities:

Transform the existing storefront into a distinctive premium fragrance-shopping experience.

Use the existing UI.MD and design documentation as the design foundation.

Audit:

- Homepage.
- Navigation.
- Shop page.
- Collection pages.
- Product detail pages.
- Cart drawer.
- Wishlist drawer.
- Checkout.
- Order confirmation.
- Order tracking.
- Fragrance finder.
- About page.
- Contact page.
- Footer.
- Administrative dashboard.

### Visual direction

AUTOFRAG must feel like an established premium fragrance house.

It must not resemble:

- A generic Bootstrap template.
- A generic SaaS dashboard.
- A generic AI-generated e-commerce website.
- A basic marketplace.
- A default Flask application.

Maintain the existing design identity:

- Warm Ivory: #F3EFE8
- Deep Ink: #201E1A
- Warm Sand: #D7C8B5
- Burnt Amber: #A65F3D
- Deep Moss: #3E4438
- Rich Charcoal: #171715

Typography:

- Instrument Serif for editorial headlines.
- DM Sans for navigation and interface elements.

### Design objectives

Implement or improve:

- Sophisticated editorial layouts.
- Strong visual hierarchy.
- Premium whitespace.
- Beautiful fragrance product presentation.
- High-quality imagery.
- Refined interactions.
- Consistent spacing.
- Responsive navigation.
- Elegant shopping drawers.
- Attractive product cards.
- Professional checkout.
- Meaningful hover and transition effects.
- Accessible controls.
- Proper mobile layouts.

Avoid excessive animations, unnecessary gradients, random glassmorphism, and decorative elements that weaken the premium identity.

### Important

Do not use placeholder photography as the final visual solution.

Inspect available image assets first.

Use available image-generation capabilities or suitable licensed image assets where available.

Never present generated or illustrative product imagery as an authentic photograph of an actual manufactured SKU.

If real product photography is unavailable, maintain clearly replaceable editorial placeholders and document the assets required before launch.

## AGENT 5 — PAYMENT AND COMMERCE ENGINEER

Responsibilities:

Audit and strengthen:

- Guest cart.
- Pricing service.
- Coupon engine.
- GST calculations.
- Shipping calculations.
- COD eligibility.
- Checkout.
- Order creation.
- Razorpay integration.
- Webhook processing.
- Payment reconciliation.
- Refund handling.
- Order cancellation.

### Critical payment rules

- All prices must be calculated server-side.
- Never trust frontend prices.
- Verify payment signatures.
- Verify webhook signatures.
- Handle duplicate webhook events idempotently.
- Validate payment amount and currency.
- Prevent duplicate order creation.
- Prevent invalid payment state transitions.
- Preserve payment and order audit records.
- Handle delayed payment notifications.
- Handle failed payment recovery safely.

Implement refund functionality only if the required API integration, permissions, and tests can be completed safely.

Do not activate live payments without approved credentials and explicit human authorization.

## AGENT 6 — APPLICATION SECURITY ENGINEER

Perform a serious security audit.

Investigate:

- Authentication vulnerabilities.
- Authorization bypass.
- CSRF.
- XSS.
- SQL injection.
- Session fixation.
- Insecure cookies.
- Open redirects.
- Information disclosure.
- Rate limiting.
- File upload vulnerabilities.
- Path traversal.
- Insecure API access.
- IDOR.
- Guest cart manipulation.
- Order tracking enumeration.
- Payment webhook spoofing.
- Secret exposure.
- Dependency vulnerabilities.

### Security implementation requirements

Where appropriate:

- Enforce authorization on the server.
- Strengthen session configuration.
- Restrict CORS.
- Apply secure HTTP headers.
- Validate all external input.
- Escape untrusted output.
- Restrict file uploads.
- Use least-privilege credentials.
- Protect sensitive logs.
- Add abuse protection.
- Verify RLS isolation.
- Ensure secrets never reach frontend code.

Never introduce a security control that breaks legitimate customer workflows without testing the complete journey.

Do not claim that an application is secure simply because security-related code exists.

## AGENT 7 — QA AND AUTOMATION ENGINEER

This agent independently tests the work of all other agents.

Responsibilities:

- Inspect existing tests.
- Identify missing coverage.
- Add unit tests.
- Add integration tests.
- Add regression tests.
- Execute frontend checks.
- Execute browser tests.
- Validate customer journeys.
- Verify administrative operations.
- Test failure scenarios.

### Mandatory customer journeys

Test:

1. Homepage loading.
2. Product browsing.
3. Search and filtering.
4. Product detail.
5. Variant selection.
6. Add to cart.
7. Update quantity.
8. Remove product.
9. Wishlist.
10. Coupon application.
11. Checkout validation.
12. Order creation.
13. Payment verification.
14. Order confirmation.
15. Order tracking.
16. Admin login.
17. Product creation.
18. Inventory modification.
19. Order management.
20. Coupon management.

Test both success and failure scenarios.

Never mark a feature verified if it has not actually been tested.

## AGENT 8 — DEVOPS AND PRODUCTION ENGINEER

Responsibilities:

Prepare the application for deployment.

Audit:

- Gunicorn configuration.
- Procfile.
- Production environment.
- Dependency management.
- Health endpoint.
- Logging.
- Error reporting.
- Static asset delivery.
- Database connection behavior.
- Deployment procedures.
- Backup strategy.
- Recovery procedures.
- CI/CD configuration.

Implement where appropriate:

- Production-safe configuration.
- Automated CI checks.
- Dependency scanning.
- Secret scanning.
- Deployment validation.
- Health checks.
- Structured logging.
- Monitoring integration points.
- Deployment documentation.
- Rollback instructions.

Do not deploy to a live hosting environment without explicit authorization.

## AGENT 9 — PERFORMANCE AND SEO ENGINEER

Responsibilities:

Optimize:

- Database queries.
- Product catalogue loading.
- Product image delivery.
- CSS.
- JavaScript.
- Caching.
- Static assets.
- Page rendering.
- Mobile performance.

Verify:

- Metadata.
- Canonical URLs.
- Open Graph.
- Product structured data.
- Sitemap.
- Robots.txt.
- Image alt text.
- Internal links.
- Mobile usability.
- Core Web Vitals where measurable.

Do not introduce aggressive caching that can display incorrect stock or prices.

---

# 4. AUTONOMOUS EXECUTION STRATEGY

Operate as an autonomous engineering organization.

Do not stop after producing an audit or implementation plan.

Execute the mission in coordinated work cycles.

## CYCLE 1 — REPOSITORY INTELLIGENCE

Inspect the repository.

Read all documentation.

Understand all existing implementations.

Run the existing test suite.

Identify broken features and architectural risks.

Create:

`docs/PRODUCTION_AUDIT.md`

This document must include:

- Current architecture.
- Existing functionality.
- Missing functionality.
- Critical security risks.
- Deployment gaps.
- Testing gaps.
- Prioritized implementation plan.

## CYCLE 2 — PARALLEL IMPLEMENTATION

Start independent agents working on their assigned areas.

Prioritize critical issues:

1. Application startup and configuration.
2. Database correctness.
3. Authentication and authorization.
4. Cart and checkout reliability.
5. Payment correctness.
6. Inventory integrity.
7. Admin functionality.
8. Frontend experience.
9. Performance.
10. Documentation.

Coordinate shared-file changes.

Use separate branches or isolated workspaces when available.

Do not overwrite another agent's changes.

## CYCLE 3 — INTEGRATION

The CTO agent integrates the completed work.

Resolve:

- API contract mismatches.
- Template and backend inconsistencies.
- Database and application inconsistencies.
- CSS and JavaScript regressions.
- Configuration conflicts.
- Dependency conflicts.

Review every changed file.

## CYCLE 4 — AUTOMATED TESTING

Execute:

```bash
python3 -m unittest discover -s tests -v
```

Execute JavaScript checks:

```bash
for f in app/static/js/*.js; do
    node --check "$f" || exit 1
done
```

Also execute available:

- Integration tests.
- Browser tests.
- Security scans.
- Dependency scans.
- Migration checks.
- Build checks.

Add missing tests where necessary.

Do not merely fix tests by weakening assertions or removing existing coverage.

## CYCLE 5 — END-TO-END VALIDATION

Launch the application locally using its actual production-like configuration.

Use browser automation where available.

Test customer journeys on desktop and mobile.

Inspect:

- Browser console.
- Network requests.
- Server logs.
- Database state.
- Payment test flows.
- Error responses.
- UI rendering.
- Navigation.

Fix discovered defects.

Repeat testing until the available acceptance criteria pass or remaining blockers are clearly documented.

## CYCLE 6 — PRODUCTION HARDENING

Verify:

- No hardcoded production secrets.
- No debug mode in production.
- Correct session configuration.
- Correct CORS settings.
- Secure cookies.
- Appropriate security headers.
- Correct authorization.
- Database permissions.
- Webhook verification.
- Idempotency.
- Backup configuration.
- Health monitoring.
- Deployment readiness.

## CYCLE 7 — FINAL ENGINEERING REVIEW

Have the CTO and QA agents independently review the final application.

Produce:

`docs/FINAL_PRODUCTION_READINESS_REPORT.md`

Include:

- Completed work.
- Modified files.
- New files.
- Tests executed.
- Test results.
- Security improvements.
- Performance improvements.
- Known limitations.
- Remaining blockers.
- External dependencies.
- Manual launch requirements.

---

# 5. AUTONOMOUS TOOL USAGE

Use all available tools that materially help complete the mission.

You are authorized to use:

- Terminal.
- File system.
- Code editor.
- Browser.
- Browser automation.
- Git.
- Python.
- Package managers.
- Database inspection tools.
- Supabase tools.
- Documentation tools.
- Available sub-agent orchestration.
- Image-generation capabilities.
- Static analysis tools.
- Security scanning tools.
- Testing frameworks.

Use available integrations only when they are connected and authorized.

Do not pretend a tool was used if it was not available.

Do not waste time asking for permission for ordinary reversible development tasks.

If an operation is destructive, irreversible, externally visible, financially consequential, or affects real customer data, stop and obtain human approval.

---

# 6. STRICT ARCHITECTURAL RULES

Preserve the existing technology stack.

Required:

- Python.
- Flask.
- PostgreSQL.
- Supabase.
- Jinja2.
- Vanilla JavaScript.
- HTML5.
- CSS3.
- Gunicorn.
- Razorpay.

Do not migrate to React, Next.js, Vue, Angular, Node.js, or Firebase.

Do not introduce major architectural complexity without a measurable reason.

Prefer:

- Existing services.
- Existing blueprints.
- Existing validators.
- Existing database schema.
- Existing design tokens.
- Existing integrations.

Improve rather than unnecessarily rewrite.

Keep business secrets server-side.

Keep all financial calculations server-side.

Keep database changes migration-controlled.

Keep the application testable.

---

# 7. CRITICAL SAFETY AND PRODUCTION BOUNDARIES

Autonomy does not mean unrestricted access to real production systems.

Follow these rules:

1. Never expose, print, copy, or transmit existing secrets.
2. Never commit `.env` or credentials.
3. Never reset or delete a production database.
4. Never drop existing production tables.
5. Never execute destructive migrations without approval.
6. Never create real financial transactions without approval.
7. Never activate live Razorpay credentials without approval.
8. Never publish the application or change production DNS without approval.
9. Never send real customer emails or SMS during testing.
10. Never use real customer data in development tests.
11. Never fabricate test results.
12. Never fabricate product claims, ingredients, certifications, reviews, or regulatory compliance.
13. Never disable security controls to make tests pass.
14. Never mark incomplete work as complete.
15. Never overwrite existing work without understanding its purpose.

Use mock credentials, test accounts, isolated databases and Razorpay test mode for development.

If credentials or external approvals are missing, implement and verify everything possible without them, then document exactly what remains.

---

# 8. PERFORMANCE AND QUALITY EXPECTATIONS

The completed application should be engineered for:

### Reliability

- Predictable application startup.
- Safe error handling.
- Database integrity.
- Payment consistency.
- Reliable order processing.
- Graceful external-service failure handling.

### Security

- Proper authentication.
- Authorization.
- Input validation.
- CSRF protection.
- XSS prevention.
- Database access control.
- Secure payment processing.
- Secret management.

### Maintainability

- Modular architecture.
- Clear code.
- Reusable services.
- Consistent API responses.
- Version-controlled migrations.
- Meaningful logging.
- Automated tests.

### Customer experience

- Premium visual identity.
- Fast navigation.
- Responsive layouts.
- Reliable shopping cart.
- Frictionless checkout.
- Clear order status.
- Accessible components.

### Performance

Do not invent numerical performance achievements.

Measure actual performance and document the environment, methodology, results and bottlenecks.

---

# 9. REQUIRED FINAL DELIVERABLES

Before concluding the mission, make sure the repository contains the following documentation, updating existing files instead of creating redundant duplicates.

1. `README.md` — Complete project overview and developer documentation.
2. `LAUNCH_AND_DEPLOYMENT.md` — Production deployment instructions.
3. `docs/PRODUCTION_AUDIT.md` — Initial engineering audit.
4. `docs/FINAL_PRODUCTION_READINESS_REPORT.md` — Final implementation and verification report.
5. `docs/SECURITY_AUDIT.md` — Security findings and remediation.
6. `docs/DATABASE_OPERATIONS.md` — Database migration, backup and recovery procedures.
7. `docs/TESTING.md` — Testing commands and coverage.
8. `.env.example` — Complete documented environment template.
9. `.gitignore` — Correct secret and generated-file exclusions.
10. `.github/workflows/ci.yml` — CI workflow if compatible with the repository.

Only create documentation that accurately reflects the implementation.

Do not create empty files just to satisfy this list.

---

# 10. DEFINITION OF DONE

The mission is complete only when:

- The existing application has been thoroughly inspected.
- The architecture has been reviewed.
- Critical implementation defects have been addressed.
- Customer-facing functionality has been tested.
- Administrative functionality has been tested.
- Database security has been reviewed.
- Payment flows have been tested using safe test environments.
- Critical security issues have been resolved or explicitly documented.
- Desktop and mobile experiences have been reviewed.
- Production configuration has been verified.
- Automated tests have been executed.
- Documentation reflects the actual implementation.
- Remaining external dependencies are documented.
- A final production-readiness report has been generated.

Distinguish between:

**IMPLEMENTED** — Code exists.

**TESTED** — A test was actually executed successfully.

**VERIFIED** — The behavior was independently checked under the stated conditions.

**PRODUCTION BLOCKED** — External credentials, approvals, infrastructure or manual actions remain necessary.

Do not confuse these statuses.

---

# 11. WORK AUTONOMOUSLY FOR THE FULL ENGINEERING SESSION

Your target is approximately 2–3 hours of sustained engineering work, subject to available execution limits and agent capabilities.

Do not finish after the first successful test.

Do not finish after making the homepage look better.

Do not finish after reading the README.

Do not spend the entire session planning.

Use the available time to inspect, implement, integrate, test, debug, improve and verify.

If an agent completes its assigned task early, have it perform an independent review of another agent's work or investigate remaining technical risks.

If one area is blocked by unavailable credentials, continue working on independent areas.

Maintain a shared engineering backlog with statuses:

- Pending.
- In Progress.
- Implemented.
- Tested.
- Verified.
- Blocked.

Prioritize actual improvements over cosmetic documentation.

Do not stop simply because the initial requirements have been satisfied.

Continue reviewing the application for important defects and improvements until the engineering budget is exhausted or no further safe, valuable work remains.

---

# 12. FINAL REPORT TO THE PROJECT OWNER

At the end, provide a detailed executive engineering report containing:

### A. Overall outcome
What has actually been improved?

### B. Agent contributions
Which agents worked and what did each accomplish?

### C. Files modified
List important files created, changed or deleted.

### D. Features implemented
List completed application functionality.

### E. Security
List vulnerabilities discovered, fixes applied and outstanding risks.

### F. Testing
List exact commands executed and actual results.

### G. Performance
Provide actual measurements if available.

### H. Production blockers
List anything requiring human intervention.

### I. Deployment
Explain the exact remaining steps to deploy.

### J. Final status
Choose one:

- NOT READY FOR PRODUCTION.
- DEVELOPMENT COMPLETE, PRODUCTION VALIDATION REQUIRED.
- PRODUCTION CANDIDATE, EXTERNAL LAUNCH REQUIREMENTS REMAIN.
- PRODUCTION READY — only if every required release gate has genuinely passed.

Never award yourself the final status without evidence.

---

# FINAL COMMAND

Take ownership of the AUTOFRAG engineering mission.

Start by inspecting the entire repository and reading all provided documentation.

Initialize the specialized sub-agents.

Establish the engineering backlog.

Execute the work in parallel where safe.

Build, modify, test, debug, integrate and verify the actual application.

Use the available tools intelligently.

Make sound engineering decisions independently.

Do not ask me to approve ordinary coding decisions.

Do not return a proposal instead of implementation.

Do not stop at recommendations.

Do not hide incomplete work.

**Your responsibility is to leave the AUTOFRAG repository in the strongest genuinely verifiable production state achievable within the available engineering session.**

BEGIN THE AUTONOMOUS ENGINEERING MISSION NOW.