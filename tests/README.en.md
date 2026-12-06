# Test layout

[简体中文](README.md)

- `test_plugin.py` and `test_skill.py` check host manifests, logo assets, standalone Skill structure, and plugin package boundaries.
- `test_docs_layout.py` checks documentation entry points, bilingual cross-links, and asset paths.
- `test_release_notes.py` checks bilingual changelog extraction and version consistency.
- `runtime/` contains runtime tests (including `test_login_browser.py`, which exercises the login flow with real Chromium and local mock pages), and `evals.json` stores Skill evaluation cases.

Run tests from the repository root. `unittest discover` imports `tests.runtime` from the repository top level so these tests continue using the Skill's `runtime` package.

```sh
uv run --locked --isolated --directory plugin/skills/wx-video-account-notes python -X utf8 -B -m unittest discover -s ../../../tests -t ../../..
```

Chromium login tests look under `.runtime/client/browsers` inside the repository by default. Follow the [local development guide](../docs/README.en.md#local-development) to set `PLAYWRIGHT_BROWSERS_PATH`, install Chromium in the same shell, and run the tests. With `WX_REQUIRE_BROWSER_TESTS=1`, missing Chromium fails the test suite. See [ci.yml](../.github/workflows/ci.yml) for the cross-platform CI workflow, and see the [manual acceptance checklist](../docs/test-cases.en.md) for real media workflows.
