"""Read spelling findings from GitHub Actions job logs."""

import io
import json
import logging
import os
import re
import zipfile
from urllib.parse import urlencode

from urllib3 import request
from urllib3.exceptions import HTTPError

logger = logging.getLogger('pydocs-translation-dashboard')
FINDING = re.compile(r'^.+\.po:\d+:\S+\s*$', re.MULTILINE)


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


def read_job_log(content: bytes) -> str:
    """Handle both zipped run logs and plain-text job logs."""
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zipped:
            return '\n'.join(
                zipped.read(name).decode('utf-8-sig', errors='replace')
                for name in zipped.namelist()
            )
    except zipfile.BadZipFile:
        return content.decode('utf-8-sig', errors='replace')


def latest_spellcheck(repo: str, branch: str) -> tuple[int, str] | None:
    """Return the finding count and Actions job URL for the latest run."""
    query = urlencode({'branch': branch, 'per_page': 20})
    runs = json.loads(github_api(f'repos/{repo}/actions/runs?{query}'))['workflow_runs']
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
            if job['status'] != 'completed':
                continue
            try:
                content = github_api(f'repos/{repo}/actions/jobs/{job["id"]}/logs')
                log = read_job_log(content)
            except HTTPError:
                continue
            findings = FINDING.findall(log)
            if findings or 'pospell' in log.lower():
                return len(findings), job['html_url']
    return None


def store_and_count_failures(repo: str, branch: str) -> tuple[int, str] | None:
    try:
        return latest_spellcheck(repo, branch)
    except (HTTPError, ValueError, KeyError, TypeError) as error:
        logger.warning('Cannot fetch pospell log for %s: %s', repo, error)
        return None
