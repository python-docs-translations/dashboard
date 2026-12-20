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
        log = 'All checks passed'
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
                                'conclusion': 'success',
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

    def test_pospell_version_does_not_count_when_spellcheck_step_is_skipped(self):
        responses = (
            json.dumps(
                {
                    'workflow_runs': [
                        {
                            'id': 42,
                            'status': 'completed',
                            'event': 'push',
                            'head_repository': {'full_name': 'python/python-docs-es'},
                        }
                    ]
                }
            ).encode(),
            json.dumps(
                {
                    'jobs': [
                        {
                            'id': 11,
                            'name': 'Test',
                            'status': 'completed',
                            'conclusion': 'failure',
                            'html_url': 'https://github.com/job/11',
                            'steps': [
                                {
                                    'name': 'Listar paquetes y versiones',
                                    'status': 'completed',
                                    'conclusion': 'success',
                                },
                                {
                                    'name': 'TRANSLATORS',
                                    'status': 'completed',
                                    'conclusion': 'failure',
                                },
                                {
                                    'name': 'Pospell',
                                    'status': 'completed',
                                    'conclusion': 'skipped',
                                },
                            ],
                        }
                    ]
                }
            ).encode(),
            b'pospell 1.3.0\nTRANSLATORS check failed\n',
        )
        with patch('pospell_check.github_api', side_effect=responses) as api:
            self.assertIsNone(
                pospell_check.latest_spellcheck('python/python-docs-es', '3.14')
            )
        self.assertEqual(api.call_count, 2)

    def test_successful_spellcheck_step_returns_zero_if_job_later_fails(self):
        responses = (
            json.dumps(
                {
                    'workflow_runs': [
                        {
                            'id': 42,
                            'status': 'completed',
                            'event': 'push',
                            'head_repository': {'full_name': 'python/python-docs-es'},
                        }
                    ]
                }
            ).encode(),
            json.dumps(
                {
                    'jobs': [
                        {
                            'id': 11,
                            'name': 'Test',
                            'status': 'completed',
                            'conclusion': 'failure',
                            'html_url': 'https://github.com/job/11',
                            'steps': [
                                {
                                    'name': 'Pospell',
                                    'status': 'completed',
                                    'conclusion': 'success',
                                    'number': 14,
                                },
                                {
                                    'name': 'Construir documentación',
                                    'status': 'completed',
                                    'conclusion': 'failure',
                                },
                            ],
                        }
                    ]
                }
            ).encode(),
            b'pospell --version\n',
        )
        with patch('pospell_check.github_api', side_effect=responses) as api:
            self.assertEqual(
                pospell_check.latest_spellcheck('python/python-docs-es', '3.14'),
                (0, 'https://github.com/job/11'),
            )
        self.assertIn('/steps/14/logs', api.call_args_list[2].args[0])

    def test_counts_findings_from_temporary_spanish_pospell_paths(self):
        responses = (
            json.dumps(
                {
                    'workflow_runs': [
                        {
                            'id': 42,
                            'status': 'completed',
                            'event': 'push',
                            'head_repository': {'full_name': 'python/python-docs-es'},
                        }
                    ]
                }
            ).encode(),
            json.dumps(
                {
                    'jobs': [
                        {
                            'id': 11,
                            'name': 'Test',
                            'status': 'completed',
                            'conclusion': 'failure',
                            'html_url': 'https://github.com/job/11',
                            'steps': [
                                {
                                    'name': 'Pospell',
                                    'status': 'completed',
                                    'conclusion': 'failure',
                                    'number': 14,
                                }
                            ],
                        }
                    ]
                }
            ).encode(),
            (
                b'2026-12-14T19:57:16.9397040Z /tmp/tmpibcpunpe:247:empiza\n'
                b'/tmp/traceback.py:19:ignored\n'
            ),
        )
        with patch('pospell_check.github_api', side_effect=responses) as api:
            self.assertEqual(
                pospell_check.latest_spellcheck('python/python-docs-es', '3.14'),
                (1, 'https://github.com/job/11'),
            )
        self.assertIn('/steps/14/logs', api.call_args_list[2].args[0])

    def test_expired_logs_for_successful_job_return_zero(self):
        responses = (
            json.dumps(
                {
                    'workflow_runs': [
                        {
                            'id': 42,
                            'status': 'completed',
                            'event': 'push',
                            'head_repository': {'full_name': 'python/python-docs-el'},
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
                            'head_repository': {'full_name': 'python/python-docs-el'},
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
