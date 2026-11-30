"""Explicit local/review-only shared limiter schema. Never run on startup.

Apply upgrade(connection, backend_role) in a separately reviewed transaction.
No CLI, environment loading or network connections. Step 06 is unchanged.
"""
from sqlalchemy import Column, String, BigInteger, Integer, Index, MetaData, Table, text

metadata = MetaData()
limits = Table('payment_rate_limits', metadata,
    Column('key', String(64), primary_key=True),
    Column('bucket', BigInteger, nullable=False),
    Column('count', Integer, nullable=False))
Index('ix_payment_rate_limits_window', limits.c.bucket)


def upgrade(connection, backend_role=None):
    if connection.dialect.name == 'postgresql':
        connection.execute(text("SET LOCAL lock_timeout = '3s'"))
        connection.execute(text('SET LOCAL search_path = public'))
    limits.create(connection)
    if connection.dialect.name != 'postgresql':
        return
    connection.execute(text('ALTER TABLE public.payment_rate_limits ENABLE ROW LEVEL SECURITY'))
    connection.execute(text('REVOKE ALL ON public.payment_rate_limits FROM PUBLIC'))
    connection.execute(text("""DO $$ DECLARE r text; BEGIN
        FOREACH r IN ARRAY ARRAY['anon', 'authenticated'] LOOP
            IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname=r) THEN
                EXECUTE format('REVOKE ALL ON public.payment_rate_limits FROM %I',r);
            END IF;
        END LOOP;
    END $$"""))
    if backend_role:
        role = connection.execute(text('SELECT rolsuper,rolbypassrls,rolcreatedb,rolcreaterole,rolreplication FROM pg_roles WHERE rolname=:r'), {'r': backend_role}).first()
        if not role or any(role) or backend_role in ('anon','authenticated'):
            raise ValueError('Require an existing unprivileged backend role')
        quoted = '"' + backend_role.replace('"', '""') + '"'
        connection.execute(text('GRANT SELECT, INSERT, UPDATE, DELETE ON public.payment_rate_limits TO ' + quoted))
        connection.execute(text('CREATE POLICY payment_limiter_runtime ON public.payment_rate_limits TO ' + quoted + ' USING (true) WITH CHECK (true)'))


def downgrade(connection):
    limits.drop(connection)
