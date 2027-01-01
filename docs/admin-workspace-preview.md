# Staging admin workspace review

The original design previews remain available under Sample preview. Saved records is now the default for the connected staging workspaces. See admin-workspace-backend.md for the implemented routes, private tables and deployment boundaries. Production and payment activation are unchanged.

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

Within Sample preview, Customers, Analytics, Partner Assignments and Settings use fictional in-memory data. Customer identity matching, duplicates and profile edits are not implemented. Analytics totals are fictional, not business revenue. Partner assignments do not check availability or save allocations. Settings controls do not change account access, privacy policy, retention or payment activation. Existing real activity history remains inside each booking and transfer record.

## Current connection status

- Customers now reads conservative contact groups and request/payment history from authenticated endpoints. Verified customer account creation and automatic person merging are not introduced.
- Analytics now reads bounded, Kenya-time request reports. All staging payments stay out of business-revenue totals.
- Partners and Assignments now have private models, active/inactive records, confirmed-request validation, version checks and immutable audit history. Notifications remain off.
- Settings now saves business contact overrides and in-app enquiry alert preferences. Privacy-policy edits, retention/deletion, payment activation and account permissions remain outside these settings.
- Activity now has an authenticated, paginated backend feed combining request status changes with partner, assignment and settings events.

Mock layout checks complement, rather than replace, signed-in staging persistence and administrator-permission checks.
