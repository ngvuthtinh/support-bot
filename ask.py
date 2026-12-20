"""Ask the assistant a question: python ask.py "How do I add a YouTube video?" """

import os
import sys
from collections.abc import Callable
from typing import Any

import httpx
from google.genai import errors, types

from supportbot.gemini_store import GeminiStore, make_client

# Verbatim from the brief.
SYSTEM_PROMPT = """You are OptiBot, the customer-support bot for OptiSigns.com.
• Tone: helpful, factual, concise.
• Only answer using the uploaded docs.
• Max 5 bullet points; else link to the doc.
• Cite up to 3 "Article URL:" lines per reply."""

# Follows the "Article URL:" citation format of the system prompt.
DEFAULT_MODEL = "gemini-3.6-flash"
# Only when the main model is overloaded or out of free quota; it often drops that label.
FALLBACK_MODEL = "gemini-3.5-flash-lite"


def first_available(models: list[str], generate: Callable[[str], Any]) -> tuple[str, Any]:
    for model in models:
        try:
            return model, generate(model)
        except (errors.APIError, httpx.TimeoutException) as error:
            code = getattr(error, "code", "timeout")
            busy = code == "timeout" or code == 429 or code >= 500
            if not busy or model == models[-1]:
                raise
            print(f"{model} unavailable ({code}), trying the next model", file=sys.stderr)


def ask(question: str) -> tuple[str, types.GenerateContentResponse]:
    # Someone is waiting, so give up on a model quickly and try the other one.
    client = make_client(attempts=1, timeout_ms=60_000)
    search = types.FileSearch(file_search_store_names=[GeminiStore(client).name])
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT, tools=[types.Tool(file_search=search)]
    )
    models = [os.environ.get("GEMINI_MODEL") or DEFAULT_MODEL, DEFAULT_MODEL, FALLBACK_MODEL]
    return first_available(
        list(dict.fromkeys(models)),
        lambda model: client.models.generate_content(model=model, contents=question, config=config),
    )


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    question = " ".join(sys.argv[1:]) or "How do I add a YouTube video?"
    model, response = ask(question)
    print(f"Q: {question}\nModel: {model}\n")
    print(response.text)
    grounding = response.candidates[0].grounding_metadata
    titles = {c.retrieved_context.title for c in (grounding and grounding.grounding_chunks) or []}
    print("\nRetrieved from:", ", ".join(sorted(t for t in titles if t)) or "nothing")
