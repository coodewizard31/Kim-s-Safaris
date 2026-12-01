# Render release preparation

Selected by the project owner on 30 November 2026:
- Public domain: https://kimsafaris.com
- Render static frontend and separate Python API, using the existing Supabase database.
- Booking requests and transport enquiries only. Payments remain disabled.
- Contact-based recovery after a form is closed/reloaded. No email delivery feature.

Nothing in this preparation creates a Render service, changes DNS, migrates a hosted
database or enables payments. `render.yaml` disables automatic deployment. Review
service costs and the staging environment before importing it. Its secret/configuration
fields intentionally require operator input.

## Configuration contract

Frontend public settings:
- `VITE_API_ORIGIN`: the actual HTTPS API service origin, without a trailing slash or
  path. Obtain it from your own Render service. No API hostname has been guessed.
- `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY`: public browser credentials,
  never a secret/service-role key. Set them through Render, not a committed env file.
- `PUBLIC_SITE_ORIGIN=https://kimsafaris.com` supplies canonical and social URLs.
- `SITE_INDEXING_ENABLED=false` keeps staging/preview builds unindexed. Change this
  deliberately for the approved public release. Admin is always noindex and absent
  from the sitemap. The approved Free staging website is public and must contain
  fictional data only. Robots rules do not provide access restriction.
- `VITE_ENABLE_PAYMENT_SANDBOX=false`.

Render runs the build configuration check before producing the frontend. Missing
API/auth settings, a secret browser key or a payment activation flag fail the check.
Local builds remain usable without hosted credentials. The admin page displays a
controlled unavailable state if public auth settings are absent.

Backend settings belong in Render's private environment/secret-file controls:
- `DATABASE_URL` with the reviewed runtime role and `sslmode=verify-full`. Supply the
  trusted root CA through the host's secret-file mechanism if required. This work
  does not inspect or change the repository certificate.
- `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `ADMIN_USER_IDS`.
- `CORS_ALLOWED_ORIGINS`: exact HTTPS frontend origins separated by commas. For the
  public release use `https://kimsafaris.com`. Add only an explicitly approved staging
  frontend origin when testing. Browser cookies are not enabled by CORS. Administrator
  records still require a valid bearer and the server-side account allowlist.
- `ALLOWED_HOSTS`: the exact API hostname(s), not a wildcard.
- `RENDER_PROXY_MODE=local-edge-headers`: Render-specific ingress policy. The platform
  must supply `RENDER=true`. Do not set `FORWARDED_ALLOW_IPS` or enable Uvicorn's
  generic proxy-header processing. A credential-free Frankfurt Free service probe on
  30 November 2026 observed a localhost peer, preserved caller-supplied X-Forwarded-For,
  overwritten True-Client-IP and HTTPS scheme, and matching CF-Connecting-IP. A forged
  CF-Connecting-IP request was rejected at the edge. These observations are scoped
  to the tested public onrender.com path, not a guarantee about every Render path.
  `render_proxy.py` accepts a single matching pair of public visitor addresses and
  HTTPS protocol only from localhost. It ignores X-Forwarded-For. Unexpected peer,
  missing, duplicate or inconsistent edge headers return 503 rather than trusting
  an unverified identity. GET/HEAD `/ready` and `/health` probes without visitor
  headers bypass visitor resolution because Render's internal checker connects
  from a private peer. This exception does not apply to customer/admin endpoints.
  Repeat the public spoofing tests on the actual API and after ingress/domain changes.
- `CUSTOMER_RATE_LIMITS_ENABLED=true`, after applying migration 005 and its runtime
  grants. Ordinary requests reuse its durable counter storage, without enabling
  payment routes. Missing counter storage fails closed.
- `PAYMENTS_ENABLED=false`, `PAYMENTS_SANDBOX_AUTHORIZED=false` and
  `PYTHON_DOTENV_DISABLED=1`.

`render_start.py` validates required settings, verified database TLS, proxy trust,
rate-limit activation and disabled payments before starting the API. It disables
application access logs, limits concurrent connections and sets keep-alive timeout.
Render/edge logs and monitoring still need a separate redaction check.
The Blueprint start command removes Render's inherited `FORWARDED_ALLOW_IPS=*`
before launching; Uvicorn's automatic proxy parsing stays disabled. It also uses
Render's assigned `RENDER_EXTERNAL_HOSTNAME` for exact host validation.

## Routing and HTTP controls

The build writes HTML entries for `/`, `/transport`, `/contact` and `/admin`, with
page-specific metadata before JavaScript runs. The Render configuration rewrites
only those explicit app paths. Missing assets and unknown URLs remain 404s.
There is no catch-all rewrite turning arbitrary API errors into the homepage.

Local requests use `/api/...` through Vite's loopback proxy. With `VITE_API_ORIGIN`
configured, the browser sends requests directly to the separate API's matching
`/...` endpoints. API URLs preserve trailing slashes to avoid proxy redirects.
The API accepts cross-origin browser access only for the configured exact origins.

Customer and admin route bodies are bounded to 16 KiB before parsing, with a
10-second body-read deadline. Payment routes retain their separate existing bounds.
When enabled, customer submission limits are 12 requests per 60-second database-clock
window per server-observed address and endpoint. Retries count toward this budget.
The shared limiter supports workers/processes, saturates counters and bounds cleanup.
A window boundary permits two adjacent windows' allowances in a short interval.
It is not a replacement for Render's ingress protection or a verified proxy chain.

Sensitive API responses use no-store and validation errors omit submitted values.
The static frontend configuration sets nosniff, no-referrer, frame denial and no-cache
HTML, with long-lived caching only for fingerprinted assets. Hosted header behaviour
and edge-level connection/slow-client protection must be verified after deployment.

## Schema and release gate

No schema is changed by startup. Reconcile the actual hosted schema and migrations
001–006 against the approved inventory before applying anything. Migration 006 must
precede the updated API. Migration 005 is required for enabled customer limits even
while payments are disabled. Preserve existing booking/enquiry and audit records.

Render checks `/ready`, which probes required request columns, audit storage and
limiter storage when enabled, without returning customer rows or database errors.
`/health` remains a basic process check. Readiness is a minimal schema/read-permission
probe, not proof of all grants, RLS policies, unique constraints or write behaviour.
Those require the staging acceptance checks and backup/restore rehearsal.

## Local verification

From the repository root:

```sh
npm test
npm run lint
npm run build
npm run check:release
PLAYWRIGHT_BROWSERS_PATH=/private/tmp/kims-playwright-browsers npm run test:e2e
```

From `backend`, run the unittest suite with `PYTHON_DOTENV_DISABLED=1`. PostgreSQL
checks require the existing `KIMS_LOCAL_PG_URL` local-only opt-in guard. They create
and remove uniquely named disposable databases/roles. Never supply a hosted URL.

The Playwright suite starts a temporary file-backed SQLite API fixture and builds
`dist-e2e` with mock authentication. The browser blocks non-loopback traffic. Never
deploy `dist-e2e`. Normal production builds are checked for fixture authentication
and customer sandbox controls. Playwright output is `test-results/browser`; use a
separate `KIMS_E2E_OUTPUT_DIR` for parallel HTTP-only checks. Alternate local server
ports are available through `KIMS_E2E_API_PORT` and `KIMS_E2E_WEB_PORT`.

The first user browser run exposed fixture routing and an outdated theme selector.
Those were corrected. The owner reran the full suite from their terminal: all 20
desktop/mobile checks passed in 38.2 seconds on 30 November 2026. The agent session itself cannot launch Chromium due to macOS process
permissions. HTTP-only Playwright checks run without launching a browser.

## References

- Render static sites: https://render.com/docs/static-sites
- Render Blueprint fields: https://render.com/docs/blueprint-spec
- Render routing: https://render.com/docs/redirects-rewrites
- Render FastAPI deployment: https://render.com/docs/deploy-fastapi
- Uvicorn proxy trust: https://uvicorn.dev/deployment/
- Starlette CORS: https://starlette.dev/middleware/
