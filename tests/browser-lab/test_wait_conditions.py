"""Exercise the same JS predicate used by Playwright, without a browser."""
import json
import subprocess
import unittest
from wait_conditions import wait_expression


class WaitConditionsTests(unittest.TestCase):
    def evaluate(self, events, since, success, allow=False):
        data = json.dumps({'events': events, 'since': since, 'allowError': allow, 'success': success})
        source = '''const input=JSON.parse(process.argv[1]);
          globalThis.document={querySelector:id=>({textContent:JSON.stringify(input.events)})};
          const predicate=''' + wait_expression('input.success') + ''';
          console.log(JSON.stringify(predicate(input)));'''
        return json.loads(subprocess.check_output(['node', '-e', source, data], text=True))

    def test_old_expected_error_does_not_end_pending_wait(self):
        self.assertIs(self.evaluate([{'name':'import-error'}], 1, False), False)

    def test_old_expected_error_does_not_block_success(self):
        self.assertEqual(self.evaluate([{'name':'import-error'}], 1, True), {'ok':True})

    def test_new_error_is_reported(self):
        error={'name':'auto-download-error','error':'current failure'}
        self.assertEqual(self.evaluate([{'name':'import-error'}, error], 1, False), {'ok':False,'error':error})

    def test_new_error_not_hidden_by_stale_success(self):
        error={'name':'select-error','error':'current failure'}
        self.assertEqual(self.evaluate([error], 0, True), {'ok':False,'error':error})

    def test_intentional_error_waits_for_expected_condition(self):
        self.assertIs(self.evaluate([{'name':'import-error'}], 0, False, True), False)
        self.assertEqual(self.evaluate([{'name':'import-error'}], 0, True, True), {'ok':True})

    def test_initialization_errors_are_not_ignored(self):
        error={'name':'initialization-error','error':'OPFS unavailable'}
        self.assertEqual(self.evaluate([error], 0, False), {'ok':False,'error':error})


if __name__ == '__main__':
    unittest.main()
