SHELL := /bin/bash
.PHONY: help sync dry-sync unsync new check docs install-external

help: ## 显示可用命令
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z0-9_-]+:.*## / {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

sync: ## 将 skills/* 软链同步到本机 Agent 目录并清理断链
	@./scripts/sync.sh

dry-sync: ## 预览软链同步操作（不做任何修改）
	@./scripts/sync.sh --dry-run

unsync: ## 移除本仓库创建的软链（保留第三方 skills）
	@./scripts/sync.sh --unsync

new: ## 创建新 skill（用法：make new NAME=my-skill）
	@if [ -z "$(NAME)" ]; then \
		echo "Usage: make new NAME=<kebab-case-name>"; \
		exit 1; \
	fi
	@python3 scripts/new-skill.py "$(NAME)"

check: ## 校验所有 skills 与 README 索引一致性
	@python3 scripts/validate.py
	@python3 scripts/gen-readme.py --check

docs: ## 根据 skills/*/SKILL.md 自动刷新 README.md 索引表
	@python3 scripts/gen-readme.py

install-external: ## 按 external-skills.txt 安装第三方 skills
	@./scripts/install-external.sh
