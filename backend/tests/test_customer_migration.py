"""Exercise migration 006 on disposable numeric-loopback PostgreSQL only."""
import importlib.util
import os
from pathlib import Path
import unittest
from uuid import uuid4

from sqlalchemy import create_engine, text

spec = importlib.util.spec_from_file_location('customer_migration_guard', Path(__file__).parents[1] / 'migrations/004_database_authorization.py')
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


@unittest.skipUnless(os.getenv('KIMS_LOCAL_PG_URL'), 'Explicit local PostgreSQL URL required')
class CustomerMigrationTests(unittest.TestCase):
    def setUp(self):
        self.control = guard.local_engine(os.environ['KIMS_LOCAL_PG_URL']).execution_options(isolation_level='AUTOCOMMIT')
        self.name = 'kims_test_replay_' + uuid4().hex[:12]
        with self.control.connect() as connection:
            connection.execute(text('CREATE DATABASE ' + guard.ident(self.name)))
        self.engine = create_engine(self.control.url.set(database=self.name))
        self.addCleanup(self.cleanup)
        with self.engine.begin() as connection:
            for table in ('bookings', 'vehicle_enquiries'):
                connection.execute(text(f'CREATE TABLE {table} (id serial PRIMARY KEY, customer_name text NOT NULL)'))
                connection.execute(text(f"INSERT INTO {table}(customer_name) VALUES ('Existing customer')"))

    def cleanup(self):
        self.engine.dispose()
        with self.control.connect() as connection:
            connection.execute(text('DROP DATABASE IF EXISTS ' + guard.ident(self.name) + ' WITH (FORCE)'))
        self.control.dispose()

    def migrate(self, direction):
        script = (Path(__file__).parents[1] / f'migrations/006_customer_request_replay.{direction}.sql').read_text()
        raw = self.engine.raw_connection()
        try:
            raw.driver_connection.autocommit = True
            with raw.cursor() as cursor:
                try:
                    cursor.execute(script)
                except Exception:
                    cursor.execute('ROLLBACK')
                    raise
        finally:
            raw.close()

    def test_roundtrip_preserves_legacy_rows_and_unique_keys(self):
        self.migrate('up')
        with self.engine.connect() as connection:
            for table in ('bookings', 'vehicle_enquiries'):
                self.assertEqual(connection.execute(text(f'SELECT customer_name,request_key,request_digest FROM {table}')).one(), ('Existing customer', None, None))
        self.migrate('down')
        self.migrate('up')
        with self.engine.begin() as connection:
            for table in ('bookings', 'vehicle_enquiries'):
                connection.execute(text(f'UPDATE {table} SET request_key=:key,request_digest=:digest'), {'key': str(uuid4()), 'digest': 'a' * 64})
        with self.assertRaisesRegex(Exception, 'Customer request keys exist'):
            self.migrate('down')
        with self.engine.connect() as connection:
            for table in ('bookings', 'vehicle_enquiries'):
                self.assertEqual(connection.execute(text(f'SELECT count(*) FROM {table} WHERE request_key IS NOT NULL')).scalar(), 1)
