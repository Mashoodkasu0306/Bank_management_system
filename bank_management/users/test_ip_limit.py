import os
from unittest import mock

from django.contrib.messages import get_messages
from django.test import Client, RequestFactory, SimpleTestCase, TestCase
from django.urls import reverse

from audit.lockout import IP_FAILURE_LIMIT
from audit.models import Actions, AuditLog
from core.clientip import client_ip
from services.tests import make_customer


def request_with(**meta):
    request = RequestFactory().get("/")
    request.META.update(meta)
    return request


def texts(response):
    return [str(m) for m in get_messages(response.wsgi_request)]


class ClientIpTests(SimpleTestCase):
    def test_forwarded_header_is_ignored_by_default(self):
        with mock.patch.dict(os.environ, {"DJANGO_BEHIND_PROXY": "0"}):
            request = request_with(REMOTE_ADDR="10.0.0.1", HTTP_X_FORWARDED_FOR="6.6.6.6")
            self.assertEqual(client_ip(request), "10.0.0.1")

    def test_behind_a_proxy_the_entry_the_proxy_added_is_used(self):
        env = {"DJANGO_BEHIND_PROXY": "1", "DJANGO_PROXY_COUNT": "1"}
        with mock.patch.dict(os.environ, env):
            request = request_with(REMOTE_ADDR="10.0.0.1", HTTP_X_FORWARDED_FOR="6.6.6.6, 203.0.113.9")
            self.assertEqual(client_ip(request), "203.0.113.9")

    def test_two_proxies_count_from_the_right(self):
        env = {"DJANGO_BEHIND_PROXY": "1", "DJANGO_PROXY_COUNT": "2"}
        with mock.patch.dict(os.environ, env):
            request = request_with(
                REMOTE_ADDR="10.0.0.1", HTTP_X_FORWARDED_FOR="6.6.6.6, 203.0.113.9, 10.1.1.1")
            self.assertEqual(client_ip(request), "203.0.113.9")

    def test_a_junk_header_falls_back_to_the_connection_address(self):
        with mock.patch.dict(os.environ, {"DJANGO_BEHIND_PROXY": "1"}):
            request = request_with(REMOTE_ADDR="10.0.0.1", HTTP_X_FORWARDED_FOR="not-an-ip")
            self.assertEqual(client_ip(request), "10.0.0.1")

    def test_no_request_gives_none(self):
        self.assertIsNone(client_ip(None))


class IpLimitTests(TestCase):
    def setUp(self):
        make_customer(username="alina")
        self.client = Client()

    def post(self, username, password, ip, **extra):
        return self.client.post(
            reverse("login"), {"username": username, "password": password}, REMOTE_ADDR=ip, **extra)

    def spray(self, count, ip):
        # a different username each time, so the per-username lockout never triggers
        for i in range(count):
            self.post("ghost%d" % i, "wrong-password", ip)

    def logged_in(self):
        return "_auth_user_id" in self.client.session

    def test_just_under_the_limit_is_allowed(self):
        self.spray(IP_FAILURE_LIMIT - 1, "203.0.113.7")
        response = self.post("alina", "testpass123", "203.0.113.7")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(self.logged_in())

    def test_reaching_the_limit_blocks_even_a_correct_password(self):
        self.spray(IP_FAILURE_LIMIT, "203.0.113.7")
        response = self.post("alina", "testpass123", "203.0.113.7")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(any("Too many failed attempts" in t for t in texts(response)))
        self.assertFalse(self.logged_in())

    def test_other_addresses_are_not_affected(self):
        self.spray(IP_FAILURE_LIMIT, "203.0.113.7")
        response = self.post("alina", "testpass123", "203.0.113.8")
        self.assertEqual(response.status_code, 302)

    def test_the_audit_log_records_the_real_address_behind_a_proxy(self):
        env = {"DJANGO_BEHIND_PROXY": "1", "DJANGO_PROXY_COUNT": "1"}
        with mock.patch.dict(os.environ, env):
            self.post("alina", "wrong-password", "10.0.0.1", HTTP_X_FORWARDED_FOR="203.0.113.50")
        row = AuditLog.objects.filter(action=Actions.LOGIN_FAILED).order_by("-created_at").first()
        self.assertEqual(row.ip_address, "203.0.113.50")