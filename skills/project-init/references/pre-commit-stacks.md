# 多技术栈 `.pre-commit-config.yaml` 参考模板

统一策略：**通用 `pre-commit-hooks` 基础文件校验 + 本地工具链驱动（`language: system`）**，确保与项目锁文件版本完全一致且适合离线/沙箱复现。

---

## 1. Python（`uv` + `ruff` + `mypy` + `pytest`）

```yaml
default_install_hook_types: [pre-commit]
default_stages: [pre-commit]

repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v5.0.0
    hooks:
      - id: check-ast
      - id: check-yaml
      - id: check-toml
      - id: end-of-file-fixer
      - id: trailing-whitespace
      - id: check-added-large-files
        args: ["--maxkb=500"]
      - id: detect-private-key
      - id: check-merge-conflict

  - repo: local
    hooks:
      - id: ruff-check
        name: ruff check (uv)
        entry: uv run ruff check --fix --exit-non-zero-on-fix
        language: system
        types_or: [python, pyi]

      - id: ruff-format
        name: ruff format (uv)
        entry: uv run ruff format
        language: system
        types_or: [python, pyi]

      - id: mypy
        name: mypy type check (uv)
        entry: uv run mypy src
        language: system
        pass_filenames: false
        types: [python]

      - id: pytest-fast
        name: pytest fast unit tests (uv)
        entry: uv run pytest -m "not slow and not llm" -q
        language: system
        pass_filenames: false
        always_run: true
```

---

## 2. Node.js / TypeScript（`pnpm` 或 `npm` + `eslint` / `prettier` + `tsc` + `vitest`）

```yaml
default_install_hook_types: [pre-commit]
default_stages: [pre-commit]

repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v5.0.0
    hooks:
      - id: check-json
      - id: check-yaml
      - id: end-of-file-fixer
      - id: trailing-whitespace
      - id: check-added-large-files
        args: ["--maxkb=500"]
      - id: detect-private-key
      - id: check-merge-conflict

  - repo: local
    hooks:
      - id: format
        name: prettier format
        entry: pnpm exec prettier --write
        language: system
        types_or: [javascript, jsx, ts, tsx, json, css, markdown, yaml]

      - id: lint
        name: eslint
        entry: pnpm run lint
        language: system
        pass_filenames: false
        types_or: [javascript, jsx, ts, tsx]

      - id: typecheck
        name: tsc typecheck
        entry: pnpm run typecheck
        language: system
        pass_filenames: false
        types_or: [ts, tsx]

      - id: test-unit
        name: unit tests
        entry: pnpm test
        language: system
        pass_filenames: false
        always_run: true
```

---

## 3. Go（`gofmt` + `golangci-lint` + `go test`）

```yaml
default_install_hook_types: [pre-commit]
default_stages: [pre-commit]

repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v5.0.0
    hooks:
      - id: check-yaml
      - id: end-of-file-fixer
      - id: trailing-whitespace
      - id: check-added-large-files
        args: ["--maxkb=500"]
      - id: detect-private-key
      - id: check-merge-conflict

  - repo: local
    hooks:
      - id: gofmt
        name: gofmt
        entry: gofmt -w
        language: system
        types: [go]

      - id: go-vet
        name: go vet
        entry: go vet ./...
        language: system
        pass_filenames: false
        types: [go]

      - id: go-test
        name: go test (short)
        entry: go test -short ./...
        language: system
        pass_filenames: false
        always_run: true
```

---

## 4. Rust（`cargo fmt` + `cargo clippy` + `cargo test`）

```yaml
default_install_hook_types: [pre-commit]
default_stages: [pre-commit]

repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v5.0.0
    hooks:
      - id: check-toml
      - id: check-yaml
      - id: end-of-file-fixer
      - id: trailing-whitespace
      - id: check-added-large-files
        args: ["--maxkb=500"]
      - id: detect-private-key
      - id: check-merge-conflict

  - repo: local
    hooks:
      - id: cargo-fmt
        name: cargo fmt
        entry: cargo fmt --all -- --check
        language: system
        pass_filenames: false
        types: [rust]

      - id: cargo-clippy
        name: cargo clippy
        entry: cargo clippy --all-targets -- -D warnings
        language: system
        pass_filenames: false
        types: [rust]

      - id: cargo-test
        name: cargo test
        entry: cargo test --lib
        language: system
        pass_filenames: false
        always_run: true
```
