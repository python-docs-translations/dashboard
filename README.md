![website status](https://img.shields.io/website?url=https%3A%2F%2Ftranslations.python.org&logoColor=yellow&label=website%20status)
[![lint](https://github.com/python-docs-translations/dashboard/actions/workflows/lint.yml/badge.svg)](https://github.com/python-docs-translations/dashboard/actions/workflows/lint.yml)

This project generates a dashboard presenting the Python documentation translations projects available at [translations.python.org](https://translations.python.org).

There are two entrypoints:
- `generate.py`: Generates dashboard HTML and JSON files.
- `generate_build_details.py`: Generates the build details HTML file.

Build details reads pospell output from the latest completed GitHub Actions job
on the dashboard-selected branch for Polish, Spanish, and Greek translation
repositories. Each count links to that job’s logs. Set `GH_TOKEN` (or
`GITHUB_TOKEN`) when running locally if GitHub API rate limits require authentication.
