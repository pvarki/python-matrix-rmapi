# Agent instructions

- Use the [`ponytail`](https://github.com/DietrichGebert/ponytail) skill for all coding work.
- This repository uses [`release-please`](https://github.com/googleapis/release-please) do not change package version numbers.
- Run `uv run --locked prek install` when you set up this repository. This installs the basic pre-commit checks.
- Run `uv run --locked prek run --all-files` regularly. Run it before pushing or creating a PR when those actions are authorized.
- Run `ponytail-audit` regularly. Run it before pushing or creating a PR when those actions are authorized. Fix findings before pushing.
- Use conventional commits, keep commits focused and their messages concise.
- Write all documentation in Simplified Technical English (STE). Use short, active sentences and consistent terms. Give one instruction per sentence. Preserve exact commands and identifiers.
- If authorized to push, create a draft PR at first opportunity so CI can be utilized most effectively.
