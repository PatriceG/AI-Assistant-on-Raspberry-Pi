from __future__ import annotations

from dataclasses import dataclass
import getpass
import os


@dataclass(slots=True)
class AgentSessionConfig:
    question: str
    base_url: str
    api_key: str
    model: str
    enabled_tool_names: list[str]


def _prompt(prompt: str, default: str | None = None) -> str:
    suffix = f" [{default}]" if default else ""
    value = input(f"{prompt}{suffix}: ").strip()
    if value:
        return value
    if default is not None:
        return default
    raise ValueError(f"{prompt} is required.")


def _prompt_secret(prompt: str, env_var: str) -> str:
    env_value = os.getenv(env_var, "").strip()
    if env_value:
        return env_value
    value = getpass.getpass(f"{prompt}: ").strip()
    if value:
        return value
    raise ValueError(f"{prompt} is required.")


def collect_session_config(available_tool_names: list[str]) -> AgentSessionConfig:
    question = _prompt("Question for the agent")
    base_url = _prompt(
        "OpenAI-compatible base URL",
        os.getenv("OPENAI_BASE_URL", "http://localhost:11434/v1"),
    )
    # api_key = _prompt_secret("API key", "OPENAI_API_KEY")
    api_key = "not_used"
    model = _prompt("Model name", os.getenv("OPENAI_MODEL", "qwen3.5:2b"))

    print("\nAvailable tools:")
    for name in available_tool_names:
        print(f"  - {name}")

    tool_input = _prompt(
        "Comma-separated tools to enable (or 'all')",
        "all",
    )
    if tool_input.lower() == "all":
        enabled_tool_names = available_tool_names
    else:
        requested_names = [
            part.strip() for part in tool_input.split(",") if part.strip()
        ]
        unknown_names = sorted(set(requested_names) - set(available_tool_names))
        if unknown_names:
            raise ValueError(f"Unknown tools requested: {', '.join(unknown_names)}")
        enabled_tool_names = requested_names

    return AgentSessionConfig(
        question=question,
        base_url=base_url,
        api_key=api_key,
        model=model,
        enabled_tool_names=enabled_tool_names,
    )

def get_session_config(available_tool_names: list[str]) -> AgentSessionConfig:
        return AgentSessionConfig(
    question="",
    base_url="http://localhost:11434/v1",
    api_key="not_used",
    model="lukaspetrik/gemma3-tools:1b",
    enabled_tool_names=available_tool_names,
)