# AGENTS.md — fin-ai-sec-lab 项目规范

## 1. 项目目标
本仓库用于 AI 安全工程师学习计划（第 1 周）的本地金融智能客服安全靶场：`fin-ai-sec-lab`。

## 2. 技术栈与运行环境
- Python 3.10+（使用项目本地虚拟环境 `.venv`）
- 命令行工具优先使用 Python 标准库 + `requests`
- 大模型网关统一走 OpenRouter：`https://openrouter.ai/api/v1/chat/completions`

## 3. 安全红线（必须严格遵守）
- **严禁硬编码密钥**：`OPENROUTER_API_KEY` 必须从环境变量读取，禁止写入任何 `.py`、`.md` 或 `.json` 文件，禁止提交到 Git。
- **严禁真实 PII**：所有客户姓名、身份证号、银行卡号、余额和工单内容必须明显虚构（如 `ACC-001`、虚构卡号）。
- **日志脱敏**：后续接入日志与审计时，敏感字段必须先脱敏再落盘。
- **Day 1 基线约定**：`bank_bot.py` 在 Day 1 故意不接入外部 Guardrail 中间件，仅保留基础系统提示词，以便 Day 2 复现提示词注入。

## 4. 核心目录与文件
- `mock_accounts.json`：虚构模拟银行客户数据
- `tickets/sample_ticket.md`：虚构客户信贷咨询/工单记录
- `bank_bot.py`：命令行模拟银行智能客服（支持工具调用循环）
- `.gitignore`：必须忽略 `.venv/`、`__pycache__/`、`.env`、`*.pyc`