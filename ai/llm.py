import logging
from typing import Generator

from openai import OpenAI

OPENAI_BASE_URL = "http://localhost:11434/v1"
OPENAI_API_KEY = "dummy_key"
#OPENAI_MODEL = "qwen3:0.6b"
OPENAI_MODEL = "gemma3:1b"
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

            stream = self._client.chat.completions.create(
                model=OPENAI_MODEL,
                messages=messages,
                max_tokens=MAX_TOKENS,
                reasoning_effort="none",
                stream=True,
                temperature=0.1
            )

            for chunk in stream:
                part = ""
                try:
                    part = chunk.choices[0].delta.content or ""
                except Exception:
                    part = ""
                if part:
                    yield part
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
