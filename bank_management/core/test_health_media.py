from unittest import mock

from django.conf import settings
from django.test import TestCase
from pathlib import Path


class HealthCheckTests(TestCase):
    def test_healthz_is_public_and_ok(self):
        response = self.client.get("/healthz/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})
        self.assertIn("no-store", response["Cache-Control"])

    def test_healthz_returns_503_when_the_database_is_down(self):
        with mock.patch("core.health.connection") as fake:
            fake.cursor.side_effect = RuntimeError("db down")
            response = self.client.get("/healthz/")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"status": "error"})


class MediaIsolationTests(TestCase):
    def test_tests_never_write_into_the_real_media_folder(self):
        real = Path(settings.BASE_DIR) / "media"
        self.assertNotEqual(Path(settings.MEDIA_ROOT).resolve(), real.resolve())