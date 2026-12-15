"""Read spelling findings from GitHub Actions job logs."""

import json
import logging
import os
import re
from urllib.parse import urlencode

from urllib3 import request
from urllib3.exceptions import HTTPError

logger = logging.getLogger('pydocs-translation-dashboard')
FINDING = re.compile(r'^.+\.po:\d+:\S+\s*$', re.MULTILINE)
SPELLCHECK_WORKFLOWS = {
    'python/python-docs-pl': ('update-and-build.yml', 'pospell', None),
    'python/python-docs-es': ('main.yml', 'test', 'Pospell'),
    'python/python-docs-el': ('precommit.yaml', 'pre-commit.ci', None),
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
    workflow, job_name, step_name = SPELLCHECK_WORKFLOWS[repo]
    query = urlencode({'branch': branch, 'per_page': 20})
    runs = json.loads(
        github_api(f'repos/{repo}/actions/workflows/{workflow}/runs?{query}')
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
                or job_name not in job.get('name', '').lower()
            ):
                continue
            check_conclusion = job.get('conclusion')
            if step_name:
                check_step = next(
                    (
                        step
                        for step in job.get('steps', [])
                        if step.get('name', '').casefold() == step_name.casefold()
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
            try:
                content = github_api(f'repos/{repo}/actions/jobs/{job["id"]}/logs')
            except HTTPError:
                if check_conclusion == 'success':
                    return 0, job['html_url']
                continue
            log = content.decode('utf-8-sig', errors='replace')
            findings = FINDING.findall(log)
            if findings:
                return len(findings), job['html_url']
            if check_conclusion == 'success':
                return 0, job['html_url']
    return None


def store_and_count_failures(repo: str, branch: str) -> tuple[int, str] | None:
    try:
        return latest_spellcheck(repo, branch)
    except (HTTPError, ValueError, KeyError, TypeError) as error:
        logger.warning('Cannot fetch pospell log for %s: %s', repo, error)
        return None
