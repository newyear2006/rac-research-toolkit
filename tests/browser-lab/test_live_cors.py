"""Offline regression tests for the live probe's UI interaction and failure stages."""
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import Mock

spec = importlib.util.spec_from_file_location('live_cors', Path(__file__).with_name('live-cors.py'))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class ProbeTests(unittest.TestCase):
    def page(self, *, panel=True, closed=True, mirror=True):
        page = Mock()
        loc = {key: Mock() for key in ('#diagnostics', '#cors', '#corsResult', '#status')}
        page.locator.side_effect = loc.__getitem__
        page.goto.return_value.ok = True
        loc['#diagnostics'].count.return_value = int(panel)
        loc['#diagnostics'].evaluate.return_value = closed
        loc['#corsResult'].text_content.return_value = json.dumps({'results': [
            {'label': 'Direct ZIP HEAD', 'ok': False},
            {'label': 'Same-origin Pages ZIP Range GET', 'ok': mirror, 'zipMagic': mirror},
        ]})
        return page, loc

    def test_closed_panel_opens_before_click(self):
        page, loc = self.page()
        order = []
        loc['#diagnostics'].locator.return_value.click.side_effect = lambda **_: order.append('summary')
        loc['#cors'].click.side_effect = lambda **_: order.append('probe')
        result = {}
        mod.run_probe(page, 'https://example.test/', result, True)
        self.assertEqual(order, ['summary', 'probe'])
        self.assertEqual(result['status'], 'completed')

    def test_open_panel_not_toggled(self):
        page, loc = self.page(closed=False)
        mod.run_probe(page, '', {}, True)
        loc['#diagnostics'].locator.assert_not_called()
        loc['#cors'].click.assert_called_once()

    def test_legacy_markup(self):
        page, loc = self.page(panel=False)
        mod.run_probe(page, '', {}, True)
        loc['#diagnostics'].evaluate.assert_not_called()
        loc['#cors'].click.assert_called_once()

    def test_failed_mirror_remains_failure(self):
        page, _ = self.page(mirror=False)
        result = {}
        with self.assertRaises(RuntimeError):
            mod.run_probe(page, '', result, True)
        self.assertEqual(result['stage'], 'verify-mirror')
        self.assertEqual(result['status'], 'mirror-probe-failed')

    def test_diagnostic_only_records_blocked_mirror(self):
        page, _ = self.page(mirror=False)
        result = {}
        mod.run_probe(page, '', result, False)
        self.assertEqual(result['status'], 'completed')

    def test_click_failure_stage(self):
        page, loc = self.page()
        loc['#cors'].click.side_effect = RuntimeError('click failed')
        result = {}
        with self.assertRaises(RuntimeError):
            mod.run_probe(page, '', result, True)
        self.assertEqual(result['stage'], 'run-probes')

    def test_query_redaction(self):
        self.assertEqual(mod.redact('https://example.test/a?token=secret'), 'https://example.test/a?[redacted]')


if __name__ == '__main__':
    unittest.main()
