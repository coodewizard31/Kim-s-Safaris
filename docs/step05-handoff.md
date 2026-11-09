# Kim’s Safaris, Step 05 local handoff

Branch: `MJ/FeatPayment-platform-integration`.
HEAD: `4b18436`, unchanged. All development remains uncommitted. No staging,
commit, checkout, reset, stash, production migration or hosted record operation ran.

## Existing work preserved

The starting working tree already contained sandbox payment implementation and theme
changes. This inventory records what existed at handoff, not an assertion that every
file belongs to payment Step 04:

- `backend/migrations/003_payment_checkouts.py`
- `backend/models/payment_checkout.py`
- `backend/routes/payment_checkout.py`
- `backend/services/payment_provider.py`
- `backend/tests/serve_payment_fixture.py`
- `backend/tests/test_payment_checkout.py`
- `prod-ca-2021.crt`
- `public/fonts/Montserrat-OFL.txt`
- `public/fonts/Montserrat-Variable.ttf`
- `public/fonts/Poppins-Bold.ttf`
- `public/fonts/Poppins-OFL.txt`
- `public/fonts/Poppins-SemiBold.ttf`
- `public/fonts/README.md`
- `public/theme-init.js`
- `src/AdminPayments.jsx`
- `src/PaymentCheckout.css`
- `src/PaymentCheckout.jsx`
- `src/ThemeToggle.jsx`
- `src/lib/theme.js`
- `tests/README-payments.md`
- `tests/theme.test.mjs`
- `README.md`
- `backend/main.py`
- `backend/models/__init__.py`
- `backend/routes/payments.py`
- `index.html`
- `src/AdminDashboard.jsx`
- `src/App.css`
- `src/App.jsx`
- `src/Home.jsx`
- `src/index.css`

Only `src/Home.jsx` and `backend/main.py` from this inventory changed during Step 05.
Home adds ordinary booking requests and isolates its existing payment panel behind
`import.meta.env.DEV && VITE_ENABLE_PAYMENT_SANDBOX === 'true'`. The sandbox
component, saved-checkout behavior and button remain available under that explicit
local opt-in. main.py adds installation of independent response-privacy middleware.
All other 29 pre-existing modified/untracked files match their starting SHA-256
hashes, including every sandbox provider/model/route/test file and the certificate.
The initial diff and hash inventory are retained in this chat’s work directory.
Environment files and secrets were not edited. No production database was contacted.

## Implemented

### Safari booking

- Experience cards open a separate, non-payment booking request form.
- Departure, duration, travel date, party size and contact information are shown.
- Review before submission, edit without losing input, pending confirmation reference,
  loading locks and helpful validation/network errors.
- Receipt states Kim will confirm availability, departure details, final quote and
  payment arrangements. Request receipt does not imply a confirmed trip or email.
- Full payment and deposit options are explained as future arrangements. No selectable
  payment preference is collected because no payment arrangement is being made at
  this stage. No deposit percentage, amount, provider, fees or money collection is
  invented. Provider-specific UI appears only in the opt-in development sandbox.
- Ordinary request records use the existing bookings table and status workflow.

### Vehicle enquiries and follow-up

- Previously disabled form now posts to the existing vehicle enquiry API.
- Review/edit/submit flow, optional email/notes normalization, EAT pickup interpretation,
  passenger validation, pending reference and clear quote/availability next steps.
- Review uses human-readable vehicle names and pickup dates in Kenya time.
- Admin searches pickup and destination as well as existing fields. Detail panels add
  phone/email follow-up links and explain Contacted status. No messages are sent.
- Existing Step 03 status review, save and history behavior remains in place.

### Accessibility, resilience and privacy

- Skip link, labelled inputs, fieldsets, review/receipt heading focus, live receipt and
  error states, mobile form sizing, readable wrapping and at least 44px new controls.
- Failed requests preserve fields. Ambiguous saves tell users to contact Kim before
  retrying rather than imply the record was never saved. Repeat requests are locked
  while pending in one mounted form. Server idempotency is still outstanding.
- Experience loading failures now offer a retry action.
- Server validates trimmed contact fields, lengths, phone structure, whole-number
  party sizes and Kenya travel dates. Public clients cannot set administrative fields.
  The 1,000-person maximum is an input bound, not a vehicle capacity or availability
  promise. Kim confirms capacity separately.
- New API middleware sets no-store on customer/admin/payment responses, no-referrer
  and nosniff, and excludes customer input from validation error responses.
- New customer forms do not persist personal information in browser storage.

## Step 05 files

Modified previously clean files:
- `backend/routes/bookings.py`
- `backend/routes/vehicle_enquiries.py`
- `src/VehicleEnquiry.jsx`
- `src/AdminRecordManager.jsx`
- `src/lib/adminRecords.js`

Added to already modified files, preserving their prior work:
- `src/Home.jsx`
- `backend/main.py`

New files:
- `backend/customer_security.py`
- `backend/routes/customer_validation.py`
- `backend/tests/test_customer_flows.py`
- `src/BookingRequest.jsx`
- `src/CustomerForms.css`
- `src/lib/customerRequest.js`
- `src/lib/useCustomerSubmit.js`
- `tests/customer-utils.test.mjs`
- `docs/prelaunch-security.md`
- `docs/step05-handoff.md`, this report

## Verification results

- Backend: 50 tests passed. Seven new customer-flow tests cover pending persistence,
  forbidden/invalid fields, unpublished experiences, past dates, EAT normalization,
  optional fields, absent public listing, rollback, validation privacy and headers.
  Existing admin, audit, draft and sandbox payment tests all passed unchanged.
- Frontend: 14 Node tests passed, including four new tests for Kenya dates/EAT,
  journey search, the non-payment request path and ambiguous/invalid responses.
- ESLint passed. Production build passed. `git diff --check` passed.
- Browser: real local SQLite fixture, mocked Auth and no hosted calls. Safari review,
  editing, a server validation failure, corrected resubmission and pending receipt
  verified. Transport review and pending receipt verified. Admin enquiry details,
  follow-up link, destination search, Contacted save and audit history verified.
- Responsive DOM measurements: width equals document scroll width at 320, 375 and
  1280 CSS pixels. Narrow-screen form screenshot inspected. Admin width was 375px
  with table scrolling inside its existing region. All public inputs had labels.
  Default customer page contained zero sandbox/checkout controls. No browser warning
  or error logs were captured in the checked tab.
- PostgreSQL initialization attempted twice, before and after local networking access.
  Both failed at shmget with “Operation not permitted”. PostgreSQL DDL, role grants,
  RLS and row locks were not executed or verified. SQLite does not prove RLS safety.
- No automated full-browser regression suite was added. Browser checks above were
  performed interactively. Screen-reader/device coverage is limited to these checks.

## Database changes and release status

No new schema migration is needed for these forms. Existing tables and columns are
used. Existing Step 04 `003_payment_checkouts.py` was preserved and not applied.
No production or local application database migration was run.

`docs/prelaunch-security.md` contains the source-based audit and reviewed permission
change instructions, including a SQL review template. This is not an approved,
executable migration. Actual hosted permissions, role memberships, privileged
functions, exposed views, TLS configuration and storage access remain unknown.
Review a schema/privilege snapshot, prepare the exact migration from that inventory,
test it against isolated PostgreSQL and obtain production authorization first.
Do not treat the new API privacy controls as proof the database is secure for launch.

## Outstanding decisions and launch work

1. Kim confirms Paybill ownership/access, fee handling and international payment
   preferences. Provider selection stays on hold.
2. Kim approves the deposit amount/percentage, timing, balance and cancellation terms.
3. Confirm real experience details/prices, vehicle capacity, driver arrangements,
   availability and follow-up operating process. No response-time promise was added.
4. Verify hosted RLS/grants and backend role access, admin MFA/account lifecycle,
   HTTPS/TLS, log redaction, personal-data retention and deletion procedures.
5. Add deployment abuse controls/request-size limits and consider server idempotency
   before launch. Emails/SMS are not sent automatically by the new forms.

## Exact local verification

Use separate terminals. These commands do not edit environment files.

### Automated checks, repository root

```sh
cd /Users/cate/Kim-s-Safaris
PYTHONPATH=backend backend/.venv/bin/python -m unittest discover -s backend/tests -v
node --test tests/*.test.mjs
npm run lint
npm run build
git diff --check
git status --short
git log -1 --oneline
```

Do not run `backend/test_db.py`, `create_tables.py`, a normal backend startup wired
to the configured database, or any migration against the existing environment for
these checks. The tests replace DB access with in-memory SQLite.

### Disposable browser backend

```sh
cd /Users/cate/Kim-s-Safaris/backend
.venv/bin/python tests/serve_admin_fixture.py
```

This existing fixture listens on 127.0.0.1:8013, creates fresh in-memory records and
mocks authentication. Data disappears when stopped. It does not load main.py’s new
middleware, which is separately exercised in customer-flow tests.

### Browser frontend

```sh
cd /Users/cate/Kim-s-Safaris
npm run dev -- --config tests/vite.admin-fixture.config.js
```

Open http://127.0.0.1:5178/. Use Request booking. Enter fictional contact details
with a valid example.com email, a future Kenya date and a whole guest count. Review,
edit, send and confirm the pending reference and next steps. There should be no
checkout control. Complete a transport enquiry with a future pickup time in EAT.
Check blank required fields, invalid phone/email and a past pickup time. Check
review labels and editing, then submit and retain the reference.

Open http://127.0.0.1:5178/admin. The explicit fixture configuration supplies mocked
sign-in. Review the new records. Search by destination. Inspect follow-up links
without launching phone/email applications. Review and save Contacted on a fictional
enquiry, then inspect status history. Test widths 320, 375 and 1280 and both themes.
Stop each server with Ctrl+C after review. Never deploy the fixture configuration.

### Existing sandbox regression, optional

Backend sandbox tests already run in the full suite above without provider calls.
For interactive sandbox review follow the existing `tests/README-payments.md`, using
its disposable payment fixture, not the admin fixture. Enable the existing UI only
for that development process with `VITE_ENABLE_PAYMENT_SANDBOX=true`. Do not put this
setting in production configuration or send funds. Production builds always hide
this customer sandbox UI. Existing provider sandbox configuration remains unchanged.

## Evidence

The chat outputs include `local-booking-confirmation.png`, captured from the local
fixture using fictional data. The report and prelaunch review are also saved in the
repository under docs. All application changes remain uncommitted.
