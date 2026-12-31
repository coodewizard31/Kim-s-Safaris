# Approved Stitch fidelity correction

Scope: staging frontend only. Backend files, database schema, API services, payment settings and production services are unchanged.

## Reference source

User-owned Stitch project: https://stitch.google.com/projects/9003128283391541934 . Homepage export plus 16 exported catalogue, transfer, receipt and admin screens guide this correction. Export files remain in the private working folder, not the shipped site.

## Implemented

- Playfair Display headings and Poppins body, self-hosted with font licences.
- Cream, navy, coral and aqua tokens, 80px desktop header, 1280px maximum container, 64px desktop headline and matching mobile typography.
- Homepage 5/7 hero split, 6/3/3 featured experience cards, additional experiences strip, coastal route illustration, story, transfer strip, steps and direct trip request form.
- Exported images, including the illustrative vehicle, with responsive crops and image provenance recorded separately.
- Catalogue search, destination, interest, price sorting and reset. All displayed records and prices come from the existing public API.
- Experience detail to request, review and saved-reference receipt, with focus restoration and existing duplicate-request protection.
- Separate transfer form/sidebar layout and existing request review/recovery.
- Navy admin sidebar, page typography, dashboard cards and mobile navigation. Existing authorised API routes still control records, edits, status changes and history.

## Required differences from static prototype

- Only published backend records appear. No sample experiences, prices, customer records, revenue figures or made-up activity are inserted to fill the design.
- Homepage requests use the API's supported experience, date, guest count, name, email and phone fields. Email and phone remain required. Free-form dates, pickup notes and a combined email-or-WhatsApp field are not substituted for supported fields.
- Transfer vehicle preference and required phone remain compatible with the current API. Flight/luggage details use the existing notes field rather than pretending separate unsupported fields are saved.
- Request review, ambiguous-response recovery and the saved reference remain visible even where absent from the static design.
- Minimum two guests is a frontend rule in this release. Server-side enforcement requires a separately scoped backend change.
- Admin modules without supporting routes display honest empty states. No new draft-creation, fleet inventory, CRM, analytics, assignments or settings APIs are introduced.
- Exported imagery is illustrative and requires rights and location verification before production.

## Verification

Local lint, unit tests, production build, release-artifact checks and desktop/mobile browser tests cover the changed public journeys and existing administrator protection. Browser fixtures verify layout without depending on hosted catalogue availability. Hosted read-only checks and the exact staging deployment must be recorded in the release handoff, separately from fixture results.

## Our Story and bottom request form follow-up

- Added /our-story with dedicated title, description, canonical metadata and sitemap entry. Navigation and the homepage story teaser link to this page.
- Copy focuses on Kim's personal coordination, coastal experiences and own transport, using confirmed information only. No invented biography, founding date or credentials.
- The homepage and story page share a permanently rendered request form. Catalogue loading, failure or an empty catalogue never removes contact/date/guest fields. Submission requires a published experience, with inline retry/contact recovery. Retrying retains entered details.
- Review, supported booking fields, pending receipt and idempotency remain unchanged. Payments are not enabled.
