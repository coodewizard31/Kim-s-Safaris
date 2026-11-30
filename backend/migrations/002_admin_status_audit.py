"""Explicit, reversible audit migration. Never runs at application startup.

CLI is restricted to SQLite files or loopback PostgreSQL for local verification.
Functions accept an existing connection for a separately reviewed release process.
"""
import argparse
from sqlalchemy import (CheckConstraint, Column, DateTime, Index, Integer, MetaData,
                        String, Table, create_engine, func, text)
from sqlalchemy.engine import make_url

metadata = MetaData()
audit = Table(
    'admin_status_audit', metadata,
    Column('id', Integer, primary_key=True),
    Column('record_type', String(30), nullable=False),
    Column('record_id', Integer, nullable=False),
    Column('previous_status', String(30), nullable=False),
    Column('new_status', String(30), nullable=False),
    Column('admin_user_id', String(128), nullable=False),
    Column('created_at', DateTime(timezone=True), nullable=False, server_default=func.now()),
    CheckConstraint("record_type IN ('booking', 'vehicle_enquiry')", name='ck_audit_record_type'),
)
Index('ix_audit_record_history', audit.c.record_type, audit.c.record_id, audit.c.id)


def upgrade(connection):
    if connection.dialect.name == 'postgresql':
        connection.execute(text("SET LOCAL lock_timeout = '5s'"))
        connection.execute(text("SET LOCAL statement_timeout = '30s'"))
        connection.execute(text('SET LOCAL search_path = public'))
    audit.create(connection)
    if connection.dialect.name == 'postgresql':
        connection.execute(text('ALTER TABLE public.admin_status_audit ENABLE ROW LEVEL SECURITY'))
        connection.execute(text('REVOKE ALL ON TABLE public.admin_status_audit FROM PUBLIC'))
        # Supabase may apply default grants to these roles on newly created tables.
        connection.execute(text("""DO $$ DECLARE role_name text; BEGIN
            FOREACH role_name IN ARRAY ARRAY['anon', 'authenticated'] LOOP
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = role_name) THEN
                    EXECUTE format('REVOKE ALL ON TABLE public.admin_status_audit FROM %I', role_name);
                    EXECUTE format('REVOKE ALL ON SEQUENCE public.admin_status_audit_id_seq FROM %I', role_name);
                END IF;
            END LOOP;
        END $$"""))
        connection.execute(text('REVOKE ALL ON SEQUENCE public.admin_status_audit_id_seq FROM PUBLIC'))


def downgrade(connection):
    # Rollback removes audit history only. Booking/enquiry rows are never altered.
    if connection.dialect.name == 'postgresql':
        connection.execute(text("SET LOCAL lock_timeout = '5s'"))
        connection.execute(text("SET LOCAL search_path = public"))
    audit.drop(connection)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('direction', choices=['up', 'down'])
    parser.add_argument('--database-url', required=True)
    parser.add_argument('--allow-audit-history-deletion', action='store_true')
    args = parser.parse_args()
    url = make_url(args.database_url)
    if url.get_backend_name() != 'sqlite' and not (
        url.get_backend_name() == 'postgresql' and url.host in ('localhost', '127.0.0.1', '::1')
    ):
        parser.error('Only isolated SQLite or loopback PostgreSQL databases are permitted by this CLI.')
    if args.direction == 'down' and not args.allow_audit_history_deletion:
        parser.error('Rollback deletes audit history. Explicit --allow-audit-history-deletion is required.')
    engine = create_engine(url)
    with engine.begin() as connection:
        (upgrade if args.direction == 'up' else downgrade)(connection)
    engine.dispose()
