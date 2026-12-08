import io
import json
import unittest
import zipfile
from unittest.mock import patch

import support

with support.import_scripts():
    import pospell_check


class TestPospellCheck(unittest.TestCase):
    def test_counts_standard_output_and_returns_job_url(self):
        log = 'tutorial/guide.po:12:Błont\ntutorial/guide.po:14:literufka\n'
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, 'w') as zipped:
            zipped.writestr('1_Check spelling.txt', log)
        responses = [
            json.dumps(
                {
                    'workflow_runs': [
                        {
                            'id': 42,
                            'status': 'completed',
                            'event': 'push',
                            'head_repository': {'full_name': 'python/python-docs-pl'},
                        }
                    ]
                }
            ).encode(),
            json.dumps(
                {
                    'jobs': [
                        {
                            'id': 11,
                            'status': 'completed',
                            'html_url': (
                                'https://github.com/python/python-docs-pl/actions/'
                                'runs/42/job/11'
                            ),
                        }
                    ]
                }
            ).encode(),
            archive.getvalue(),
        ]
        with patch('pospell_check.github_api', side_effect=responses) as api:
            self.assertEqual(
                pospell_check.latest_spellcheck('python/python-docs-pl', '3.15'),
                (2, 'https://github.com/python/python-docs-pl/actions/runs/42/job/11'),
            )
        self.assertIn('branch=3.15', api.call_args_list[0].args[0])

    def test_clean_log_returns_zero(self):
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, 'w') as zipped:
            zipped.writestr('1_Check spelling.txt', 'pospell --language el_GR')
        with patch(
            'pospell_check.github_api',
            side_effect=(
                json.dumps(
                    {
                        'workflow_runs': [
                            {
                                'id': 42,
                                'status': 'completed',
                                'event': 'push',
                                'head_repository': {
                                    'full_name': 'python/python-docs-el'
                                },
                            }
                        ]
                    }
                ).encode(),
                json.dumps(
                    {
                        'jobs': [
                            {
                                'id': 11,
                                'status': 'completed',
                                'html_url': 'https://github.com/job/11',
                            }
                        ]
                    }
                ).encode(),
                archive.getvalue(),
            ),
        ):
            self.assertEqual(
                pospell_check.latest_spellcheck('python/python-docs-el', '3.14'),
                (0, 'https://github.com/job/11'),
            )
