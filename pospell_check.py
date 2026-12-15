"""Read spelling findings from GitHub Actions job logs."""

import json
import logging
import os
import re
from dataclasses import dataclass
from urllib.parse import urlencode

from urllib3 import request
from urllib3.exceptions import HTTPError

logger = logging.getLogger('pydocs-translation-dashboard')
FINDING = re.compile(r'^.+\.po:\d+:\S+\s*$', re.MULTILINE)
TEMP_FINDING = re.compile(r'/tmp/tmp[^:\s]+:\d+:\S+')


@dataclass(frozen=True)
class SpellcheckWorkflow:
    workflow: str
    job_name: str
    step_name: str | None = None
    finding_pattern: re.Pattern[str] = FINDING


SPELLCHECK_WORKFLOWS = {
    'python/python-docs-pl': SpellcheckWorkflow('update-and-build.yml', 'pospell'),
    'python/python-docs-es': SpellcheckWorkflow(
        'main.yml', 'test', 'Pospell', TEMP_FINDING
    ),
    'python/python-docs-el': SpellcheckWorkflow('precommit.yaml', 'pre-commit.ci'),
}


def github_api(endpoint: str) -> bytes:
    headers = {
        'Accept': 'application/vnd.github+json',
        'X-GitHub-Api-Version': '2022-11-28',
    }
    if token := os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN'):
        headers['Authorization'] = f'Bearer {token}'
    response = request(
        'GET', f'https://api.github.com/{endpoint}', headers=headers, timeout=30
    )
    if response.status != 200:
        raise HTTPError(f'GitHub returned HTTP {response.status} for {endpoint}')
    return response.data


def latest_spellcheck(repo: str, branch: str) -> tuple[int, str] | None:
    """Return the finding count and Actions job URL for the latest run."""
    workflow_config = SPELLCHECK_WORKFLOWS[repo]
    query = urlencode({'branch': branch, 'per_page': 20})
    runs = json.loads(
        github_api(
            f'repos/{repo}/actions/workflows/{workflow_config.workflow}/runs?{query}'
        )
    )['workflow_runs']
    for run in runs:
        if (
            run['status'] != 'completed'
            or run.get('event') not in {'push', 'schedule', 'workflow_dispatch'}
            or (run.get('head_repository') or {}).get('full_name') != repo
        ):
            continue
        jobs = json.loads(
            github_api(f'repos/{repo}/actions/runs/{run["id"]}/jobs?per_page=100')
        )['jobs']
        for job in jobs:
            if (
                job['status'] != 'completed'
                or workflow_config.job_name not in job.get('name', '').lower()
            ):
                continue
            check_conclusion = job.get('conclusion')
            if workflow_config.step_name:
                check_step = next(
                    (
                        step
                        for step in job.get('steps', [])
                        if step.get('name', '').casefold()
                        == workflow_config.step_name.casefold()
                    ),
                    None,
                )
                if (
                    check_step is None
                    or check_step.get('status') != 'completed'
                    or check_step.get('conclusion') not in {'success', 'failure'}
                ):
                    continue
                check_conclusion = check_step['conclusion']
                logs_endpoint = (
                    f'repos/{repo}/actions/jobs/{job["id"]}'
                    f'/steps/{check_step["number"]}/logs'
                )
            else:
                logs_endpoint = f'repos/{repo}/actions/jobs/{job["id"]}/logs'
            try:
                content = github_api(logs_endpoint)
            except HTTPError:
                if check_conclusion == 'success':
                    return 0, job['html_url']
                continue
            log = content.decode('utf-8-sig', errors='replace')
            findings = workflow_config.finding_pattern.findall(log)
            if findings:
                return len(findings), job['html_url']
            if check_conclusion == 'success':
                return 0, job['html_url']
    return None


def fetch_spellcheck_result(repo: str, branch: str) -> tuple[int, str] | None:
    try:
        return latest_spellcheck(repo, branch)
    except (HTTPError, ValueError, KeyError, TypeError) as error:
        logger.warning('Cannot fetch pospell log for %s: %s', repo, error)
        return None
