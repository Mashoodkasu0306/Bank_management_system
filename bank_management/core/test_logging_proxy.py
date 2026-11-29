from django.conf import settings
from django.test import SimpleTestCase


class ProxyAndLoggingTests(SimpleTestCase):
    def test_proxy_header_is_not_trusted_by_default(self):
        self.assertIsNone(getattr(settings, "SECURE_PROXY_SSL_HEADER", None))

    def test_logging_goes_to_the_console(self):
        self.assertIn("console", settings.LOGGING["handlers"])
        self.assertIn("console", settings.LOGGING["root"]["handlers"])

    def test_security_warnings_are_always_logged(self):
        self.assertEqual(settings.LOGGING["loggers"]["django.security"]["level"], "WARNING")