from __future__ import annotations

from dataclasses import dataclass
import json

from langchain.chat_models import init_chat_model
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import StructuredTool

from .config import AgentSessionConfig


SYSTEM_PROMPT = """You are a concise CLI assistant.
Use tools whenever they are needed to answer accurately.
If a relevant tool is available, prefer using it over guessing.
After tool results are returned, produce a direct final answer."""


@dataclass(slots=True)
class ToolInvocationRecord:
    name: str
    args: dict
    result: str


@dataclass(slots=True)
class AgentRunResult:
    final_response: str
    tool_invocations: list[ToolInvocationRecord]


def _build_model(config: AgentSessionConfig):
    return init_chat_model(
        model=config.model,
        model_provider="openai",
        base_url=config.base_url,
        api_key=config.api_key,
    )


def _message_to_text(message) -> str:
    if hasattr(message, "text"):
        text = message.text
        if text:
            return text

    content = message.content
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        blocks: list[str] = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                blocks.append(str(block.get("text", "")))
            else:
                blocks.append(str(block))
        return "\n".join(part for part in blocks if part)
    return str(content)


def run_agent(config: AgentSessionConfig, tool_registry: dict[str, StructuredTool]) -> AgentRunResult:
    enabled_registry = {name: tool_registry[name] for name in config.enabled_tool_names}
    enabled_tools = list(enabled_registry.values())
    model = _build_model(config).bind_tools(enabled_tools)
    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=config.question),
    ]
    tool_invocations: list[ToolInvocationRecord] = []

    for _ in range(5):
        ai_message = model.invoke(messages)
        messages.append(ai_message)

        if not ai_message.tool_calls:
            final_text = _message_to_text(ai_message)
            return AgentRunResult(final_response=final_text, tool_invocations=tool_invocations)

        for tool_call in ai_message.tool_calls:
            tool_name = tool_call["name"]
            tool_args = tool_call.get("args", {})
            tool = enabled_registry.get(tool_name)
            if tool is None:
                result = json.dumps(
                    {"error": f"Tool '{tool_name}' is not enabled in this session."},
                    indent=2,
                )
            else:
                result = tool.invoke(tool_args)

            tool_invocations.append(
                ToolInvocationRecord(name=tool_name, args=tool_args, result=result)
            )
            messages.append(
                ToolMessage(content=result, tool_call_id=tool_call["id"], name=tool_name)
            )

    raise RuntimeError("Model did not reach a final answer within 5 tool-calling rounds.")
