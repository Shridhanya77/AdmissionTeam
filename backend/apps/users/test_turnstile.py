from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase, override_settings
from rest_framework.exceptions import ValidationError

from apps.turnstile import verify_turnstile


class TurnstileConfigurationTests(SimpleTestCase):
    @override_settings(DEBUG=True, TURNSTILE_SECRET_KEY="")
    def test_debug_mode_does_not_require_turnstile_secret(self):
        verify_turnstile(None)

    @override_settings(DEBUG=False, TURNSTILE_SECRET_KEY="")
    @patch("apps.turnstile.sys.argv", ["manage.py"])
    def test_production_mode_requires_turnstile_secret(self):
        with self.assertRaises(ValidationError):
            verify_turnstile(None)

    @override_settings(DEBUG=False, TURNSTILE_SECRET_KEY="test-secret")
    @patch("apps.turnstile.sys.argv", ["manage.py"])
    def test_production_mode_verifies_token_with_turnstile(self):
        response = MagicMock()
        response.__enter__.return_value = response
        response.read.return_value = b'{"success": true}'
        request = SimpleNamespace(
            data={"cf_turnstile_token": "valid-token"},
            headers={},
            META={"REMOTE_ADDR": "127.0.0.1"},
        )

        with patch("apps.turnstile.urlopen", return_value=response) as urlopen:
            verify_turnstile(request)

        urlopen.assert_called_once()
