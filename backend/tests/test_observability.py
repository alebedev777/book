import unittest
from types import SimpleNamespace
from unittest.mock import patch

import app.observability as observability


class ObservabilityTests(unittest.TestCase):
    def test_missing_langfuse_sdk_disables_tracing_without_breaking_startup(self):
        settings = SimpleNamespace(
            langfuse_public_key="public",
            langfuse_secret_key="secret",
            langfuse_base_url="",
        )
        with patch.object(observability, "_LANGFUSE_AVAILABLE", False), patch.object(
            observability, "get_settings", return_value=settings
        ):
            self.assertFalse(observability.configure_langfuse())

