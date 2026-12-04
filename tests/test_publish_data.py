import importlib.util
import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('publish_data', Path(__file__).resolve().parents[1] / 'scripts/publish-data.py')
publisher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publisher)


class PublishTests(unittest.TestCase):
    config = {'SITE_URL': 'https://back-to-the-top-han.han110656.chatgpt.site',
              'DATA_WRITE_KEY': 'test-write-secret', 'SITES_SERVICE_TOKEN': 'test-service-secret'}
    data = {'generatedAt': '2026-12-04T06:00:00Z'}

    def result(self, value, status=200):
        return subprocess.CompletedProcess([], 0, json.dumps(value) + '\n' + str(status), '')

    def test_publish_verifies_snapshot_and_keeps_secrets_off_argv(self):
        receipt = {'completedDays': 1, 'throughDate': '2026-12-03'}
        with patch.object(Path, 'read_bytes', return_value=json.dumps(self.data).encode()), patch.object(publisher.subprocess, 'run', side_effect=[self.result(receipt), self.result(self.data)]) as run:
            publisher.publish(self.config)
        self.assertEqual(run.call_count, 2)
        for call in run.call_args_list:
            self.assertNotIn('test-write-secret', str(call.args))
            self.assertNotIn('test-service-secret', str(call.args))
        self.assertIn('test-write-secret', run.call_args_list[0].kwargs['input'])

    def test_forbidden_does_not_expose_response_or_credentials(self):
        with patch.object(Path, 'read_bytes', return_value=json.dumps(self.data).encode()), patch.object(publisher.subprocess, 'run', return_value=self.result('private response', 403)):
            with self.assertRaisesRegex(RuntimeError, r'HTTP=403') as raised:
                publisher.publish(self.config)
        self.assertNotIn('private response', str(raised.exception))

    def test_mismatched_readback_fails(self):
        with patch.object(Path, 'read_bytes', return_value=json.dumps(self.data).encode()), patch.object(publisher.subprocess, 'run', side_effect=[self.result({}), self.result({})]):
            with self.assertRaisesRegex(RuntimeError, 'differs'):
                publisher.publish(self.config)
