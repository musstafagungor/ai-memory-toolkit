# Contributing

Small, focused pull requests are welcome. Discuss larger changes in an issue first.
Use Python 3.10 or newer and keep the runtime and tests standard-library-only.

1. Fork the repository and create a topic branch.
2. Make your change and add regression tests for changed behavior.
3. Run `python -m unittest discover -s tests -v` and `python -m compileall -q memory_toolkit.py tests`.
4. Check documentation and examples, then open a pull request with the problem,
   resulting behavior, test results, and any privacy implications.

Use synthetic data exclusively. Never attach real stores, exports, credentials,
chat logs, private repository details, or personal information. Review staged
files with `git diff --cached` before committing. For secret-pattern fixtures,
construct dummy values in code; never copy a real credential.

Keep exports opt-in, avoid network access and telemetry, and do not execute
exported context. Changes to the storage schema require an explicit migration
plan. Contributions are provided under the repository's MIT license.
