import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

BASE = Path(settings.BASE_DIR)
ROOT = BASE.parent


class DeployFilesTests(SimpleTestCase):
    def test_deploy_guide_covers_the_essentials(self):
        text = (ROOT / "DEPLOY.md").read_text(encoding="utf-8")
        for word in ("migrate", "collectstatic", "/healthz/", "DJANGO_BEHIND_PROXY", "backup.sh", "pg_restore"):
            self.assertIn(word, text, word)

    def test_procfile_starts_gunicorn_on_the_right_module(self):
        text = (ROOT / "Procfile").read_text(encoding="utf-8")
        self.assertIn("gunicorn", text)
        self.assertIn("bank_management.wsgi", text)

    def test_backup_script_is_strict_and_has_unix_line_endings(self):
        raw = (BASE / "deploy" / "backup.sh").read_bytes()
        self.assertNotIn(b"\r", raw)
        text = raw.decode("utf-8")
        self.assertTrue(text.startswith("#!/usr/bin/env bash"))
        self.assertIn("set -euo pipefail", text)
        self.assertIn("umask 077", text)

    def test_every_environment_setting_is_listed_in_env_example(self):
        pattern = re.compile(r"os\.environ\.get\(\s*[\"']([A-Z0-9_]+)[\"']")
        used = set()
        for rel in ("bank_management/settings.py", "core/clientip.py"):
            used |= set(pattern.findall((BASE / rel).read_text(encoding="utf-8")))
        lines = (BASE / ".env.example").read_text(encoding="utf-8").splitlines()
        listed = {line.split("=")[0].strip() for line in lines if "=" in line}
        self.assertEqual(sorted(used - listed), [])