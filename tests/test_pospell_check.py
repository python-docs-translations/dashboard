import json
import unittest
from unittest.mock import patch

import support
from urllib3.exceptions import HTTPError

with support.import_scripts():
    import pospell_check


class TestPospellCheck(unittest.TestCase):
    def test_counts_standard_output_and_returns_job_url(self):
        log = 'tutorial/guide.po:12:Błont\ntutorial/guide.po:14:literufka\n'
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
                            'name': 'spellcheck / pospell',
                            'status': 'completed',
                            'html_url': (
                                'https://github.com/python/python-docs-pl/actions/'
                                'runs/42/job/11'
                            ),
                        }
                    ]
                }
            ).encode(),
            log.encode(),
        ]
        with patch('pospell_check.github_api', side_effect=responses) as api:
            self.assertEqual(
                pospell_check.latest_spellcheck('python/python-docs-pl', '3.15'),
                (2, 'https://github.com/python/python-docs-pl/actions/runs/42/job/11'),
            )
        self.assertIn(
            'actions/workflows/update-and-build.yml/runs?branch=3.15',
            api.call_args_list[0].args[0],
        )

    def test_clean_log_returns_zero(self):
        log = 'pospell --language el_GR'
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
                                'name': 'Run pre-commit.ci',
                                'status': 'completed',
                                'html_url': 'https://github.com/job/11',
                            }
                        ]
                    }
                ).encode(),
                log.encode(),
            ),
        ):
            self.assertEqual(
                pospell_check.latest_spellcheck('python/python-docs-el', '3.14'),
                (0, 'https://github.com/job/11'),
            )

    def test_expired_logs_for_successful_job_return_zero(self):
        responses = (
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
                            'name': 'Run pre-commit.ci',
                            'status': 'completed',
                            'conclusion': 'success',
                            'html_url': 'https://github.com/job/11',
                        }
                    ]
                }
            ).encode(),
            HTTPError('job logs have expired'),
        )
        with patch('pospell_check.github_api', side_effect=responses):
            self.assertEqual(
                pospell_check.latest_spellcheck('python/python-docs-el', '3.14'),
                (0, 'https://github.com/job/11'),
            )

    def test_expired_logs_for_failed_job_do_not_return_zero(self):
        responses = (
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
                            'name': 'Run pre-commit.ci',
                            'status': 'completed',
                            'conclusion': 'failure',
                            'html_url': 'https://github.com/job/11',
                        }
                    ]
                }
            ).encode(),
            HTTPError('job logs have expired'),
        )
        with patch('pospell_check.github_api', side_effect=responses):
            self.assertIsNone(
                pospell_check.latest_spellcheck('python/python-docs-el', '3.14')
            )
