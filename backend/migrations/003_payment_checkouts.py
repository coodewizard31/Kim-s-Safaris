"""Explicit, reversible checkout migration. Never runs at application startup.

CLI is restricted to SQLite files or loopback PostgreSQL for local verification.
Functions accept an existing connection for a separately reviewed release process.
"""
import argparse
from sqlalchemy import (Column, DateTime, Integer, MetaData,
                        String, Table, ForeignKey, create_engine, func, text)
from sqlalchemy.engine import make_url

metadata = MetaData()
# Stub existing tables resolve foreign keys without creating or changing them.
Table('bookings', metadata, Column('id', Integer, primary_key=True))
Table('payments', metadata, Column('id', Integer, primary_key=True))
checkouts = Table(
    'payment_checkouts', metadata,
    Column('id', Integer, primary_key=True),
    Column('booking_id', Integer, ForeignKey('bookings.id'), nullable=False, unique=True),
    Column('payment_id', Integer, ForeignKey('payments.id'), nullable=False, unique=True),
    Column('token_hash', String(64), nullable=False, unique=True),
    Column('reference', String(100), nullable=False, unique=True),
    Column('checkout_url', String(1000)),
    Column('invoice_id', String(255), unique=True),
    Column('verified_at', DateTime(timezone=True)),
    Column('created_at', DateTime(timezone=True), server_default=func.now()),
)

def upgrade(connection, backend_role=None):
    if connection.dialect.name == 'postgresql':
        connection.execute(text("SET LOCAL lock_timeout = '5s'"))
        connection.execute(text("SET LOCAL statement_timeout = '30s'"))
        connection.execute(text('SET LOCAL search_path = public'))
    if connection.dialect.name == 'postgresql' and backend_role:
        role = connection.execute(text("""SELECT rolsuper,rolbypassrls,rolcreatedb,rolcreaterole,rolreplication
            FROM pg_roles WHERE rolname=:role"""), {'role': backend_role}).first()
        if not role or any(role) or backend_role in ('anon', 'authenticated'):
            raise ValueError('Require an existing unprivileged backend role')
    checkouts.create(connection)
    if connection.dialect.name == 'postgresql':
        # Existing payment records now hold authoritative financial state.
        # Browser/Data API roles must never create or mutate them directly.
        connection.execute(text('ALTER TABLE public.payments ENABLE ROW LEVEL SECURITY'))
        connection.execute(text('REVOKE ALL ON TABLE public.payments FROM PUBLIC'))
        connection.execute(text("""DO $$ DECLARE role_name text; seq_name text; BEGIN
            seq_name := pg_get_serial_sequence('public.payments', 'id');
            IF seq_name IS NOT NULL THEN
                EXECUTE format('REVOKE ALL ON SEQUENCE %s FROM PUBLIC', seq_name);
            END IF;
            FOREACH role_name IN ARRAY ARRAY['anon', 'authenticated'] LOOP
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = role_name) THEN
                    EXECUTE format('REVOKE ALL ON TABLE public.payments FROM %I', role_name);
                    IF seq_name IS NOT NULL THEN
                        EXECUTE format('REVOKE ALL ON SEQUENCE %s FROM %I', seq_name, role_name);
                    END IF;
                END IF;
            END LOOP;
        END $$"""))
        connection.execute(text('ALTER TABLE public.payment_checkouts ENABLE ROW LEVEL SECURITY'))
        connection.execute(text('REVOKE ALL ON TABLE public.payment_checkouts FROM PUBLIC'))
        # Supabase may apply default grants to these roles on newly created tables.
        connection.execute(text("""DO $$ DECLARE role_name text; BEGIN
            FOREACH role_name IN ARRAY ARRAY['anon', 'authenticated'] LOOP
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = role_name) THEN
                    EXECUTE format('REVOKE ALL ON TABLE public.payment_checkouts FROM %I', role_name);
                    EXECUTE format('REVOKE ALL ON SEQUENCE public.payment_checkouts_id_seq FROM %I', role_name);
                END IF;
            END LOOP;
        END $$"""))
        connection.execute(text('REVOKE ALL ON SEQUENCE public.payment_checkouts_id_seq FROM PUBLIC'))
        if backend_role:
            quoted = '"' + backend_role.replace('"', '""') + '"'
            connection.execute(text('GRANT SELECT, INSERT, UPDATE ON public.payment_checkouts TO ' + quoted))
            connection.execute(text('GRANT USAGE, SELECT ON SEQUENCE public.payment_checkouts_id_seq TO ' + quoted))
            connection.execute(text('CREATE POLICY payment_checkout_runtime ON public.payment_checkouts TO ' + quoted + ' USING (true) WITH CHECK (true)'))


def downgrade(connection):
    # Payment table security stays enabled on rollback. Never reopen financial data.
    # Never discard idempotency records or uncertain-attempt markers.
    if connection.dialect.name == 'postgresql':
        connection.execute(text("SET LOCAL lock_timeout = '5s'"))
        connection.execute(text("SET LOCAL search_path = public"))
        connection.execute(text('LOCK TABLE public.payment_checkouts IN ACCESS EXCLUSIVE MODE'))
    if connection.execute(text('SELECT 1 FROM payment_checkouts LIMIT 1')).first():
        raise ValueError('Cannot rollback populated checkout history. Disable payments and preserve the table.')
    checkouts.drop(connection)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('direction', choices=['up', 'down'])
    parser.add_argument('--database-url', required=True)
    parser.add_argument('--backend-role', help='Unprivileged Step 06 runtime role for the new checkout table')
    args = parser.parse_args()
    url = make_url(args.database_url)
    if url.get_backend_name() != 'sqlite' and not (
        url.get_backend_name() == 'postgresql' and url.host in ('127.0.0.1', '::1') and not url.query
    ):
        parser.error('Only isolated SQLite or loopback PostgreSQL databases are permitted by this CLI.')
    engine = create_engine(url)
    with engine.begin() as connection:
        if args.direction == 'up':
            upgrade(connection, args.backend_role)
        else:
            downgrade(connection)
    engine.dispose()
