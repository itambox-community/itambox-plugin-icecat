# SPDX-License-Identifier: Apache-2.0
"""Host plugin contract verification tests for itambox-plugin-icecat."""

import json
import unittest

from django.test import SimpleTestCase

from itambox.plugins.testing import PluginVerificationError, verify_plugins

PLUGIN_NAME = "itambox_plugin_icecat"


class IcecatPluginContractTests(SimpleTestCase):
    def test_host_verifies_every_declared_extension_point(self):
        report = verify_plugins(
            PLUGIN_NAME,
            environ={
                "ITAMBOX_PLUGINS_CONFIG": json.dumps({PLUGIN_NAME: {"username": "ci-test-user", "language": "en"}}),
                "ITAMBOX_PLUGIN_ITAMBOX_PLUGIN_ICECAT_APP_KEY": "test-only-not-a-credential",
            },
        )

        self.assertEqual(report.active, (PLUGIN_NAME,))
        plugin = report.plugins[PLUGIN_NAME]
        self.assertEqual(
            set(plugin["registered"]),
            {
                "template_extensions",
                "menu_items",
                "viewsets",
                "permission_targets",
            },
        )
        self.assertTrue(plugin["ui"])
        self.assertEqual(plugin["api_prefixes"], ["links"])

    def test_missing_required_username_is_rejected_by_the_host(self):
        with self.assertRaises(PluginVerificationError) as caught:
            verify_plugins(PLUGIN_NAME)

        self.assertEqual(caught.exception.plugin, PLUGIN_NAME)
        self.assertEqual(caught.exception.phase, "resolve")
        self.assertIn("username", caught.exception.detail)

    def test_model_permission_target_is_added_to_the_role_matrix(self):
        from django.apps import apps

        from organization.forms.role_matrix import build_matrix_models

        model = apps.get_model(PLUGIN_NAME, "IcecatProductLink")
        key = f"plugin_{len(model._meta.app_label)}_{model._meta.app_label}_{model._meta.model_name}"
        matrix = build_matrix_models()

        self.assertIn(key, matrix)
        self.assertEqual(matrix[key]["app"], PLUGIN_NAME)
        self.assertEqual(matrix[key]["model_name"], "icecatproductlink")


if __name__ == "__main__":
    unittest.main()
