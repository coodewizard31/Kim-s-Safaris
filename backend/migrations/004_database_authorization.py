"""Reviewed-inventory PostgreSQL hardening. No environment loading or hosted CLI."""
import argparse
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

TABLES = ('safari_packages', 'bookings', 'vehicle_enquiries', 'admin_status_audit', 'payments')
OPTIONAL = ('payment_checkouts',)


def ident(value):
    return '"' + value.replace('"', '""') + '"'


def literal(value):
    return "'" + value.replace("'", "''") + "'"


def rows(conn, sql, **params):
    return conn.execute(text(sql), params).mappings().all()


def local_engine(url):
    parsed = make_url(url)
    if (parsed.get_backend_name() != 'postgresql' or parsed.host not in ('127.0.0.1', '::1')
            or parsed.query):
        raise ValueError('Only numeric loopback PostgreSQL without URL query options is permitted.')
    return create_engine(parsed)


def upgrade(conn, backend_role, browser_roles=('anon', 'authenticated')):
    """Caller owns transaction. Return effective ACL/RLS rollback SQL, without row changes.

    Existing policies, partitioning and shared sequences require a separate review.
    This deliberately fails rather than guessing how to preserve unknown access paths.
    """
    if conn.dialect.name != 'postgresql':
        raise ValueError('PostgreSQL required')
    conn.execute(text("SET LOCAL lock_timeout = '3s'"))
    conn.execute(text("SET LOCAL statement_timeout = '30s'"))
    role = rows(conn, 'SELECT * FROM pg_roles WHERE rolname=:r', r=backend_role)
    if not role or any(role[0][k] for k in ('rolsuper', 'rolbypassrls', 'rolcreaterole', 'rolcreatedb', 'rolreplication')):
        raise ValueError('Backend must be an existing unprivileged role')
    if backend_role in browser_roles or not browser_roles or len(set(browser_roles)) != len(browser_roles):
        raise ValueError('Specify distinct browser and backend roles')
    for browser in browser_roles:
        found = rows(conn, 'SELECT * FROM pg_roles WHERE rolname=:r', r=browser)
        if not found or found[0]['rolsuper'] or found[0]['rolbypassrls']:
            raise ValueError('Each reviewed browser role must exist without RLS bypass')
    # SET ROLE paths matter even for NOINHERIT memberships. Refuse all memberships.
    for name in (backend_role, *browser_roles):
        if rows(conn, 'SELECT 1 FROM pg_auth_members m JOIN pg_roles r ON r.oid=m.member WHERE r.rolname=:r', r=name):
            raise ValueError('Review and remove role memberships before migration')
    inventory = []
    for name in TABLES + OPTIONAL:
        found = rows(conn, '''SELECT c.oid, c.relkind, c.relrowsecurity, c.relforcerowsecurity,
            pg_get_userbyid(c.relowner) AS owner FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE n.nspname='public' AND c.relname=:name''', name=name)
        if not found:
            if name in OPTIONAL:
                continue
            raise ValueError('Missing required table: ' + name)
        item = dict(found[0], name=name)
        if item['relkind'] != 'r' or item['owner'] in (backend_role, *browser_roles):
            raise ValueError('Require ordinary tables with a separate owner')
        if rows(conn, 'SELECT 1 FROM pg_policy WHERE polrelid=:oid', oid=item['oid']):
            raise ValueError('Existing policies require explicit review: ' + name)
        if rows(conn, 'SELECT 1 FROM pg_inherits WHERE inhrelid=:oid OR inhparent=:oid', oid=item['oid']):
            raise ValueError('Partition/inheritance review required')
        inventory.append(item)
    # Lock before snapshotting permissions. All work is atomic under the caller transaction.
    for item in inventory:
        conn.execute(text('LOCK TABLE public.' + ident(item['name']) + ' IN ACCESS EXCLUSIVE MODE'))
    rollback = []
    objects = []
    for item in inventory:
        name, oid = item['name'], item['oid']
        target = 'public.' + ident(name)
        objects.append(('TABLE', target, oid))
        sequences = rows(conn, '''SELECT DISTINCT pg_get_serial_sequence(:table_name, a.attname) AS seq
            FROM pg_attribute a WHERE a.attrelid=:oid AND a.attnum>0 AND NOT a.attisdropped''',
            table_name='public.' + name, oid=oid)
        for seq in sequences:
            if seq['seq']:
                sequence_oid = conn.execute(text('SELECT CAST(:s AS regclass)::oid'), {'s': seq['seq']}).scalar_one()
                # Shared sequences would change access outside this inventory.
                if rows(conn, '''SELECT 1 FROM pg_depend WHERE refobjid=:oid AND classid='pg_attrdef'::regclass
                    AND objid NOT IN (SELECT oid FROM pg_attrdef WHERE adrelid=:table_oid)''',
                    oid=sequence_oid, table_oid=oid):
                    raise ValueError('Shared sequence requires review')
                objects.append(('SEQUENCE', seq['seq'], sequence_oid))
        rollback.append('DROP POLICY step06_backend ON ' + target + ';')
        rollback.append('ALTER TABLE ' + target + (' ENABLE' if item['relrowsecurity'] else ' DISABLE') + ' ROW LEVEL SECURITY;')
        rollback.append('ALTER TABLE ' + target + (' FORCE' if item['relforcerowsecurity'] else ' NO FORCE') + ' ROW LEVEL SECURITY;')
    # Snapshot explicit ACLs, including grant options. No owner/default ACL mutation.
    for kind, target, oid in objects:
        acl = rows(conn, '''SELECT x.grantee, pg_get_userbyid(x.grantee) AS grantee_name,
            x.privilege_type, x.is_grantable, pg_get_userbyid(x.grantor) AS grantor_name FROM pg_class c CROSS JOIN LATERAL
            aclexplode(COALESCE(c.relacl, acldefault(CASE WHEN c.relkind='S' THEN 'S'::"char" ELSE 'r'::"char" END,c.relowner))) x
            WHERE c.oid=:oid''', oid=oid)
        affected = {'PUBLIC', backend_role, *browser_roles}
        runner = conn.execute(text('SELECT current_user')).scalar_one()
        if any(e['grantor_name'] != runner and ('PUBLIC' if e['grantee'] == 0 else e['grantee_name']) in affected for e in acl):
            raise ValueError('Original ACL grantor differs from migration runner. Review rollback first.')
        for grantee in affected:
            q = 'PUBLIC' if grantee == 'PUBLIC' else ident(grantee)
            rollback.append(f'REVOKE ALL PRIVILEGES ON {kind} {target} FROM {q};')
        for entry in acl:
            grantee = 'PUBLIC' if entry['grantee'] == 0 else entry['grantee_name']
            if grantee in affected:
                q = 'PUBLIC' if grantee == 'PUBLIC' else ident(grantee)
                rollback.append(f"GRANT {entry['privilege_type']} ON {kind} {target} TO {q}" +
                                (' WITH GRANT OPTION' if entry['is_grantable'] else '') + ';')
        # Column ACLs survive table REVOKE. Reject them before changing anything.
        if kind == 'TABLE' and rows(conn, 'SELECT 1 FROM pg_attribute WHERE attrelid=:oid AND attacl IS NOT NULL', oid=oid):
            raise ValueError('Column grants require explicit review: ' + target)
        for grantee in affected:
            q = 'PUBLIC' if grantee == 'PUBLIC' else ident(grantee)
            conn.execute(text(f'REVOKE ALL PRIVILEGES ON {kind} {target} FROM {q}'))
        privileges = 'USAGE' if kind == 'SEQUENCE' else ('SELECT, INSERT' if target == 'public."admin_status_audit"' else 'SELECT, INSERT, UPDATE')
        conn.execute(text(f'GRANT {privileges} ON {kind} {target} TO {ident(backend_role)}'))
        for browser in browser_roles:
            checks = ('USAGE', 'SELECT', 'UPDATE') if kind == 'SEQUENCE' else ('SELECT', 'INSERT', 'UPDATE', 'DELETE', 'TRUNCATE', 'REFERENCES', 'TRIGGER')
            function = 'has_sequence_privilege' if kind == 'SEQUENCE' else 'has_table_privilege'
            for privilege in checks:
                if conn.execute(text(f'SELECT {function}(:r,:oid,:p)'), {'r': browser, 'oid': oid, 'p': privilege}).scalar_one():
                    raise ValueError('Effective browser privilege remains')
    for item in inventory:
        target = 'public.' + ident(item['name'])
        conn.execute(text('ALTER TABLE ' + target + ' ENABLE ROW LEVEL SECURITY'))
        conn.execute(text('CREATE POLICY step06_backend ON ' + target + ' TO ' + ident(backend_role) + ' USING (true) WITH CHECK (true)'))
    # USAGE is needed for the application, but schema CREATE must never be inherited.
    for name in (backend_role, *browser_roles):
        if conn.execute(text("SELECT has_schema_privilege(:r,'public','CREATE')"), {'r': name}).scalar_one():
            raise ValueError('Revoke effective public schema CREATE before migration')
    if not conn.execute(text("SELECT has_schema_privilege(:r,'public','USAGE')"), {'r': backend_role}).scalar_one():
        raise ValueError('Backend requires reviewed schema USAGE')
    return ['BEGIN;', "SET LOCAL lock_timeout='3s';", "SET LOCAL statement_timeout='30s';", *rollback, 'COMMIT;']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database-url', required=True)
    parser.add_argument('--backend-role', required=True)
    parser.add_argument('--browser-role', action='append', required=True)
    parser.add_argument('--rollback-file', required=True)
    parser.add_argument('--apply-local', action='store_true', help='Otherwise validate then roll back')
    args = parser.parse_args()
    engine = local_engine(args.database_url)
    # Exclusive creation avoids overwriting the only rollback record.
    with Path(args.rollback_file).open('x') as output:
        with engine.connect() as conn:
            transaction = conn.begin()
            try:
                undo = upgrade(conn, args.backend_role, tuple(args.browser_role))
                output.write('\n'.join(undo) + '\n')
                output.flush()
                if args.apply_local:
                    transaction.commit()
                else:
                    transaction.rollback()
            except BaseException:
                transaction.rollback()
                raise
    engine.dispose()


if __name__ == '__main__':
    main()
