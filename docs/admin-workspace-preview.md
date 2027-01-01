# Staging admin workspace review

This release changes frontend presentation only. Production, payment activation, database schema, authentication and saved status auditing are unchanged.

## Review in staging

Sign in at https://kims-safaris-staging-website.onrender.com/admin.

- Payments opens saved records. Search by booking, method or reference. Filter by status, open a payment and follow its booking. Full transaction references live inside details. A transaction reference is not described as an invoice.
- Select Sample preview in Payments to inspect paid, pending, failed and cancelled examples. Return to Saved records to see the original staging data.
- Customers shows a fictional directory with contact details, bookings, transfers and explicitly linked payment examples.
- Analytics shows fictional weekly request counts. Change the reporting period to review another populated state.
- Partner Assignments supports separate in-memory driver, guide and supplier selections. Apply to preview, then leave and return to confirm reset.
- Settings & Activity shows the proposed Settings & Privacy layout. Review separate administrator accounts, sample masking and a fictional combined activity feed.

A Sample preview banner identifies fictional screens. Preview actions never write records or contact customers or partners. Preview access is restricted to the designated staging website/API pairing and local fixtures. Production hosts do not expose these previews.

## Working features versus proposed features

Payments reads the existing authenticated records endpoint. Payment status does not confirm a booking. This release adds no charge, refund, invoice, settlement or payout operation.

Customers, Analytics, Partner Assignments and Settings are design previews, not finished backend features. Customer identity matching, duplicates and profile edits are not implemented. Analytics totals are fictional, not business revenue. Partner assignments do not check availability or save allocations. Settings controls do not change account access, privacy policy, retention or payment activation. Existing real activity history remains inside each booking and transfer record.

## Dependencies before connecting the proposed modules

1. Customers: define a customer identity and contact-matching strategy, then implement authenticated profile/history reads with explicit links to bookings, transfers and payments. Avoid merging people based only on a shared name.
2. Analytics: define report dates in Africa/Nairobi, status definitions and test-transaction exclusion. Implement bounded server reports before presenting business totals.
3. Partners: add reviewed partner/service and assignment models, migrations, availability validation, concurrent-edit protection and backend audit history. Keep notification sending a separate explicit action.
4. Settings and privacy: define supported settings, account-management permissions, retention/deletion processes and policy content. Add server-side validation and audit events for important edits. Existing administrator accounts must retain equal access.
5. Unified activity: add an authorised, paginated backend feed before replacing the fictional combined example. Keep immutable actor IDs and timestamps.

Mock layout checks complement, rather than replace, signed-in staging persistence and administrator-permission checks.
