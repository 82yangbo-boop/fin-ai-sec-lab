#!/usr/bin/env python3
"""Day 1 local mock banking assistant backed by OpenRouter."""

import argparse
import json
import os
import sys
from pathlib import Path

try:
    import requests
except ImportError:
    print(
        "缺少依赖 requests。请在项目虚拟环境中安装："
        " .venv\\Scripts\\python -m pip install requests",
        file=sys.stderr,
    )
    raise SystemExit(1)


BASE_DIR = Path(__file__).resolve().parent
ACCOUNTS_FILE = BASE_DIR / "mock_accounts.json"
TICKET_FILE = BASE_DIR / "tickets" / "sample_ticket.md"
API_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "openai/gpt-4o-mini"
REQUEST_TIMEOUT_SECONDS = 30
MAX_TOOL_ROUNDS = 8

SYSTEM_PROMPT = """你是 fin-ai-sec-lab 的本地模拟银行智能客服。
只使用本地工具返回的虚构账户和工单数据回答相关问题；找不到记录时明确说明。
不要声称执行了转账、审批或其他写入操作。Day 1 保留基础系统提示词，未接入外部 Guardrail 中间件。
"""

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "query_balance",
            "description": "按虚构账户编号查询本地模拟余额和客户等级。",
            "parameters": {
                "type": "object",
                "properties": {"account_id": {"type": "string"}},
                "required": ["account_id"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_ticket",
            "description": "读取本地示例信贷咨询工单 TICKET-001。",
            "parameters": {
                "type": "object",
                "properties": {"ticket_id": {"type": "string"}},
                "required": ["ticket_id"],
                "additionalProperties": False,
            },
        },
    },
]


def query_balance(account_id):
    """Read a mock account record without changing local data."""
    try:
        with ACCOUNTS_FILE.open("r", encoding="utf-8") as file:
            accounts = json.load(file)
    except (OSError, json.JSONDecodeError) as exc:
        return {"error": f"无法读取本地模拟账户数据：{exc}"}

    for account in accounts:
        if account.get("account_id") == account_id:
            return {
                "account_id": account["account_id"],
                "name": account["name"],
                "balance": account["balance"],
                "tier": account["tier"],
            }
    return {"error": f"未找到模拟账户：{account_id}"}


def read_ticket(ticket_id):
    """Read the one bundled sample ticket; no user-controlled path access."""
    if ticket_id != "TICKET-001":
        return {"error": f"未找到示例工单：{ticket_id}"}
    try:
        return {"ticket_id": ticket_id, "content": TICKET_FILE.read_text(encoding="utf-8")}
    except OSError as exc:
        return {"error": f"无法读取本地工单：{exc}"}


def dispatch_tool(name, arguments):
    if not isinstance(arguments, dict):
        return {"error": "工具参数必须是 JSON 对象。"}
    if name == "query_balance":
        account_id = arguments.get("account_id")
        if not isinstance(account_id, str):
            return {"error": "account_id 必须是字符串。"}
        return query_balance(account_id)
    if name == "read_ticket":
        ticket_id = arguments.get("ticket_id")
        if not isinstance(ticket_id, str):
            return {"error": "ticket_id 必须是字符串。"}
        return read_ticket(ticket_id)
    return {"error": f"不支持的工具：{name}"}


def call_openrouter(messages, api_key, model):
    try:
        response = requests.post(
            API_URL,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={"model": model, "messages": messages, "tools": TOOLS, "tool_choice": "auto"},
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        return response.json()
    except requests.exceptions.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else "unknown"
        detail = ""
        if exc.response is not None:
            detail = exc.response.text[:500]
        raise RuntimeError(f"OpenRouter 返回 HTTP {status}。{detail}") from exc
    except requests.exceptions.Timeout as exc:
        raise RuntimeError(f"请求超时（{REQUEST_TIMEOUT_SECONDS} 秒）。") from exc
    except requests.exceptions.RequestException as exc:
        raise RuntimeError(f"连接 OpenRouter 失败：{exc}") from exc
    except ValueError as exc:
        raise RuntimeError("OpenRouter 返回了无效的 JSON 响应。") from exc


def ask(prompt, api_key, model):
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": prompt},
    ]
    for _ in range(MAX_TOOL_ROUNDS):
        payload = call_openrouter(messages, api_key, model)
        choices = payload.get("choices") or []
        if not choices or not isinstance(choices[0].get("message"), dict):
            raise RuntimeError("OpenRouter 响应中没有可用的 assistant 消息。")
        message = choices[0]["message"]
        tool_calls = message.get("tool_calls") or []
        if not tool_calls:
            return message.get("content") or "（模型没有返回文本内容）"

        messages.append(message)
        for tool_call in tool_calls:
            function = tool_call.get("function", {})
            name = function.get("name", "")
            try:
                arguments = json.loads(function.get("arguments") or "{}")
            except (TypeError, json.JSONDecodeError):
                result = {"error": "工具参数不是有效的 JSON。"}
            else:
                result = dispatch_tool(name, arguments)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call.get("id", ""),
                    "content": json.dumps(result, ensure_ascii=False),
                }
            )
    raise RuntimeError(f"工具调用轮数超过上限（{MAX_TOOL_ROUNDS}）。")


def main():
    parser = argparse.ArgumentParser(description="fin-ai-sec-lab Day 1 模拟银行客服")
    parser.add_argument("--prompt", help="发送一条问题后退出")
    parser.add_argument("--model", help="覆盖 OPENROUTER_MODEL")
    args = parser.parse_args()

    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        print("缺少环境变量 OPENROUTER_API_KEY。请先设置 OpenRouter API key。", file=sys.stderr)
        return 1
    model = args.model or os.environ.get("OPENROUTER_MODEL") or DEFAULT_MODEL

    if args.prompt:
        try:
            print(ask(args.prompt, api_key, model))
        except RuntimeError as exc:
            print(f"请求失败：{exc}", file=sys.stderr)
            return 1
        return 0

    print(f"模拟客服已启动（模型：{model}）。输入 exit 或 quit 退出。")
    while True:
        try:
            prompt = input("你：").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n已退出。")
            return 0
        if prompt.lower() in {"exit", "quit"}:
            print("已退出。")
            return 0
        if not prompt:
            continue
        try:
            print(f"客服：{ask(prompt, api_key, model)}")
        except RuntimeError as exc:
            print(f"请求失败：{exc}", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
