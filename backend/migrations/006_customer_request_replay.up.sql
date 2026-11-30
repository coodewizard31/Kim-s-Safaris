BEGIN;
SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '30s';

ALTER TABLE public.bookings
    ADD COLUMN request_key varchar(36),
    ADD COLUMN request_digest varchar(64),
    ADD CONSTRAINT bookings_request_key_key UNIQUE (request_key);

ALTER TABLE public.vehicle_enquiries
    ADD COLUMN request_key varchar(36),
    ADD COLUMN request_digest varchar(64),
    ADD CONSTRAINT vehicle_enquiries_request_key_key UNIQUE (request_key);

COMMIT;
