from django.conf import settings
from django.test import SimpleTestCase

from core.dburl import database_from_url


class DatabaseUrlTests(SimpleTestCase):
    def test_full_postgres_url(self):
        cfg = database_from_url("postgres://bob:p%40ss@db.example.com:5433/bank?sslmode=require")
        self.assertEqual(cfg["ENGINE"], "django.db.backends.postgresql")
        self.assertEqual(cfg["NAME"], "bank")
        self.assertEqual(cfg["USER"], "bob")
        self.assertEqual(cfg["PASSWORD"], "p@ss")
        self.assertEqual(cfg["HOST"], "db.example.com")
        self.assertEqual(cfg["PORT"], "5433")
        self.assertEqual(cfg["OPTIONS"], {"sslmode": "require"})

    def test_postgresql_scheme_without_port(self):
        cfg = database_from_url("postgresql://u:p@localhost/bank")
        self.assertEqual(cfg["PORT"], "")
        self.assertNotIn("OPTIONS", cfg)

    def test_other_databases_are_refused(self):
        with self.assertRaises(ValueError):
            database_from_url("mysql://u:p@h/db")

    def test_missing_database_name_is_refused(self):
        with self.assertRaises(ValueError):
            database_from_url("postgres://u:p@h:5432/")


class StaticServingTests(SimpleTestCase):
    def test_whitenoise_sits_right_after_security_middleware(self):
        mw = settings.MIDDLEWARE
        i = mw.index("django.middleware.security.SecurityMiddleware")
        self.assertEqual(mw[i + 1], "whitenoise.middleware.WhiteNoiseMiddleware")

    def test_collectstatic_target_is_separate_from_source(self):
        self.assertTrue(settings.STATIC_ROOT)
        self.assertNotIn(str(settings.STATIC_ROOT), [str(p) for p in settings.STATICFILES_DIRS])

    def test_static_files_use_whitenoise_storage(self):
        backend = settings.STORAGES["staticfiles"]["BACKEND"]
        self.assertIn("whitenoise", backend)