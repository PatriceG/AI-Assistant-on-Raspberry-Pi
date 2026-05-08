from logging import config
import sys
import logging
from typing import Generator
from openai import OpenAI

from .agent import run_agent
from .config import get_session_config
from .tools import build_tool_registry

OPENAI_BASE_URL = "http://localhost:11434/v1"
OPENAI_API_KEY = ""
#OPENAI_MODEL = "qwen3:0.6b"
OPENAI_MODEL = "lukaspetrik/gemma3-tools:1b"
MAX_TOKENS = 2048


class LlmChat:
    """
    LLM chat backed by an OpenAI-compatible local endpoint.
    """

    def __init__(self) -> None:
        self.log = logging.getLogger("llm")
        self._client = None
        try:
            self._client = OpenAI(
                base_url=OPENAI_BASE_URL,
                api_key=OPENAI_API_KEY,
            )
        except Exception as e:
            self.log.exception("Failed to initialize OpenAI-compatible client: %s", e)

        #initialize tools
        self.tool_registry = build_tool_registry()

        try:
            self.config = get_session_config(sorted(self.tool_registry))
        except ValueError as exc:
            print(f"Configuration error: {exc}", file=sys.stderr)
            return 1
    
        print(f"  enabled_tools: {', '.join(self.config.enabled_tool_names)}")

    def stream_chat(
        self,
        prompt: str,
        context_chunks: "list[str] | None" = None,
    ) -> Generator[str, None, None]:
        """
        Stateless single-turn chat.
        Streams tokens as they are generated.
        """
        if self._client is None:
            self.log.error("LLM not available.")
            return

        try:
            # When RAG supplies context chunks, build an augmented prompt
            # that follows the requested SYSTEM / CONTEXT / USER structure.
            if context_chunks:
                context_text = "\n\n".join(context_chunks)
                messages = [
                    {
                        "role": "system",
                        "content": (
                            "Use the provided context to answer briefly."                           
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"CONTEXT:\n{context_text}\n\nUSER:\n{prompt}",
                    },
                ]
            else:
                # Fallback to the original concise, stateless prompt.
                messages = [
                    {
                        "role": "system",
                        "content": (
                            "You are a concise helpful assistant running fully offline "
                            "on a small device. Answer briefly."
                        ),
                    },
                    {"role": "user", "content": prompt},
                ]


            try:
                self.config.question = prompt
                result = run_agent(self.config, self.tool_registry)
            except Exception as exc:  # pragma: no cover - CLI surface
                print(f"\nAgent execution failed: {exc}", file=sys.stderr)                

            print("\nTool activity")
            if result.tool_invocations:
                for invocation in result.tool_invocations:
                    print(f"  tool: {invocation.name}")
                    print(f"  args: {invocation.args}")
                    print(f"  result: {invocation.result}")
            else:
                print("  No tool was used.")

            print("\nFinal answer")
            print(result.final_response)
            yield result.final_response


            # stream = self._client.chat.completions.create(
            #     model=OPENAI_MODEL,
            #     messages=messages,
            #     max_tokens=MAX_TOKENS,
            #     reasoning_effort="none",
            #     stream=True,
            #     temperature=0.1
            # )

            # for chunk in stream:
            #     part = ""
            #     try:
            #         part = chunk.choices[0].delta.content or ""
            #     except Exception:
            #         part = ""
            #     if part:
            #         yield part


        except Exception:
            self.log.exception("LLM streaming failed.")
            return


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    question = "hello"
    print(f"Question: {question}")

    llm = LlmChat()
    response = ""

    for token in llm.stream_chat(question):
        print(token, end="", flush=True)
        response += token

    print()
    print(f"Answer: {response.strip()}")
