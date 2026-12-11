import concurrent.futures
import itertools
import logging
from collections.abc import Iterator, Sequence
from datetime import UTC, datetime
from json import loads
from pathlib import Path
from sys import argv

import dacite
import humanize
from git import Repo
from jinja2 import Environment, FileSystemLoader
from urllib3 import request

import build_warnings
import pospell_check
import sphinx_lint
from generate import LanguageProjectData
from repositories import Language

logger = logging.getLogger('pydocs-translation-dashboard')
generation_time = datetime.now(UTC)


def get_projects_build_details(
    completion_progress: Sequence[LanguageProjectData],
) -> Iterator[tuple[int, int, datetime | None, tuple[int, str] | None]]:
    with concurrent.futures.ProcessPoolExecutor() as executor:
        return executor.map(
            get_build_details,
            *zip(*map(get_language_repo_and_completion, completion_progress)),
            itertools.repeat(Path('clones')),
        )


def get_build_details(
    language: Language,
    repo: str | None,
    branch: str,
    completion: float,
    clones_dir: str,
) -> tuple[int, int, datetime | None, tuple[int, str] | None]:
    if not repo or not (repo_path := Path(clones_dir, 'translations', repo)).exists():
        return 0, 0, None, None
    latest_commit = Repo(repo_path).head.commit.committed_datetime
    spelling_failures = (
        pospell_check.store_and_count_failures(repo, branch)
        if repo
        in {'python/python-docs-pl', 'python/python-docs-es', 'python/python-docs-el'}
        else None
    )
    if not completion:
        return 0, 0, latest_commit, spelling_failures
    return (
        build_warnings.number(clones_dir, repo, language.code),
        sphinx_lint.store_and_count_failures(clones_dir, repo, language.code),
        latest_commit,
        spelling_failures,
    )


def get_language_repo_and_completion(
    project: LanguageProjectData,
) -> tuple[Language, str | None, str, float]:
    return project.language, project.repository, project.branch, project.completion


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    logger.info('starting at %s', generation_time)
    env = Environment(loader=FileSystemLoader('templates'))
    env.filters['naturaltime'] = humanize.naturaltime
    if (index_path := Path('build/index.json')).exists():
        index_json = loads(Path('build/index.json').read_text())
    else:
        index_json = request('GET', argv[1]).json()

    completion_progress = [
        dacite.from_dict(LanguageProjectData, project) for project in index_json
    ]

    output = env.get_template('build-details.html.jinja').render(
        build_details=zip(
            completion_progress, get_projects_build_details(completion_progress)
        ),
        generation_time=generation_time,
        duration=(datetime.now(UTC) - generation_time).seconds,
    )

    Path('build/build-details.html').write_text(output)
