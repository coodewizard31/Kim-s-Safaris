"""Staging-first migration. Run only through a reviewed owner connection.
No automatic application, and no changes to existing prices or payment flags.
"""
from sqlalchemy import text
from models.booking import Booking  # Register FK metadata.
from models.payment import Payment
from models.payment_checkout import PaymentCheckout
from models.payment_quote import PaymentQuote


def upgrade(connection, backend_role=None):
    if connection.dialect.name == 'postgresql':
        connection.execute(text("SET LOCAL lock_timeout = '5s'"))
        connection.execute(text("SET LOCAL statement_timeout = '30s'"))
        connection.execute(text('SET LOCAL search_path = public'))
        if not backend_role:
            raise ValueError('Explicit unprivileged runtime role required')
        role = connection.execute(text('SELECT rolsuper, rolbypassrls, rolcreatedb, rolcreaterole, rolreplication FROM pg_roles WHERE rolname=:role'), {'role': backend_role}).first()
        runner = connection.execute(text('SELECT current_user')).scalar_one()
        membership = connection.execute(text('SELECT 1 FROM pg_auth_members WHERE member=(SELECT oid FROM pg_roles WHERE rolname=:role)'), {'role': backend_role}).first()
        if not role or any(role) or membership or backend_role == runner or backend_role in ('anon', 'authenticated', 'service_role'):
            raise ValueError('Unprivileged runtime role required')
    PaymentQuote.__table__.create(connection)
    if connection.dialect.name == 'postgresql':
        connection.execute(text('ALTER TABLE public.payment_quotes ENABLE ROW LEVEL SECURITY'))
        for role in ('PUBLIC', 'anon', 'authenticated', 'service_role'):
            if role != 'PUBLIC' and not connection.execute(text('SELECT 1 FROM pg_roles WHERE rolname=:role'), {'role': role}).first():
                continue
            quoted = role if role == 'PUBLIC' else '"' + role + '"'
            connection.execute(text('REVOKE ALL ON public.payment_quotes FROM ' + quoted))
            connection.execute(text('REVOKE ALL ON SEQUENCE public.payment_quotes_id_seq FROM ' + quoted))
        quoted = '"' + backend_role.replace('"', '""') + '"'
        connection.execute(text('REVOKE ALL ON public.payment_quotes FROM ' + quoted))
        connection.execute(text('REVOKE ALL ON SEQUENCE public.payment_quotes_id_seq FROM ' + quoted))
        connection.execute(text('GRANT SELECT, INSERT ON public.payment_quotes TO ' + quoted))
        connection.execute(text('GRANT USAGE ON SEQUENCE public.payment_quotes_id_seq TO ' + quoted))
        connection.execute(text('CREATE POLICY quote_read ON public.payment_quotes FOR SELECT TO ' + quoted + ' USING (true)'))
        connection.execute(text('CREATE POLICY quote_append ON public.payment_quotes FOR INSERT TO ' + quoted + ' WITH CHECK (true)'))


def downgrade(connection):
    if connection.dialect.name == 'postgresql':
        connection.execute(text('LOCK TABLE public.payment_quotes IN ACCESS EXCLUSIVE MODE'))
    if connection.execute(text('SELECT 1 FROM payment_quotes LIMIT 1')).first():
        raise ValueError('Preserve populated quote history. Disable payments instead.')
    PaymentQuote.__table__.drop(connection)
