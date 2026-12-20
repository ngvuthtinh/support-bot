"""Gemini File Search store behind the small interface that sync() needs."""

import io
import os
import time

from google import genai
from google.genai import types

from supportbot.sync import CHUNK_OVERLAP, CHUNK_TOKENS, Document

DEFAULT_STORE_NAME = "support-bot-kb"
INDEXING_TIMEOUT_SECONDS = 600


def make_client(attempts: int = 8, timeout_ms: int | None = None) -> genai.Client:
    key = os.environ.get("API_KEY") or os.environ.get("GEMINI_API_KEY")
    if not key:
        raise SystemExit("Set API_KEY (see .env.sample)")
    # The free tier is rate limited, so back off and retry instead of failing.
    retry = types.HttpRetryOptions(attempts=attempts, initial_delay=2, max_delay=60)
    options = types.HttpOptions(retry_options=retry, timeout=timeout_ms)
    return genai.Client(api_key=key, http_options=options)


class GeminiStore:
    def __init__(self, client: genai.Client, display_name: str | None = None):
        self.client = client
        display_name = display_name or os.environ.get("STORE_NAME") or DEFAULT_STORE_NAME
        # Looked up by display name, so nothing has to be saved between runs.
        found = next(
            (s for s in client.file_search_stores.list() if s.display_name == display_name), None
        )
        found = found or client.file_search_stores.create(config={"display_name": display_name})
        self.name = found.name

    def list_documents(self) -> list[Document]:
        documents = []
        for item in self.client.file_search_stores.documents.list(parent=self.name):
            metadata = {m.key: m.string_value for m in item.custom_metadata or []}
            documents.append(
                Document(
                    name=item.name,
                    article_id=metadata.get("article_id", ""),
                    content_hash=metadata.get("content_hash", ""),
                    active=item.state == types.DocumentState.STATE_ACTIVE,
                )
            )
        return documents

    def upload(self, article_id: str, digest: str, filename: str, text: str) -> None:
        operation = self.client.file_search_stores.upload_to_file_search_store(
            file_search_store_name=self.name,
            file=io.BytesIO(text.encode("utf-8")),
            config={
                "display_name": filename,
                "mime_type": "text/markdown",
                "custom_metadata": [
                    {"key": "article_id", "string_value": article_id},
                    {"key": "content_hash", "string_value": digest},
                ],
                "chunking_config": {
                    "white_space_config": {
                        "max_tokens_per_chunk": CHUNK_TOKENS,
                        "max_overlap_tokens": CHUNK_OVERLAP,
                    }
                },
            },
        )
        deadline = time.monotonic() + INDEXING_TIMEOUT_SECONDS
        while not operation.done:
            if time.monotonic() > deadline:
                raise TimeoutError(f"indexing {filename} took too long")
            time.sleep(2)
            operation = self.client.operations.get(operation)
        if operation.error:
            raise RuntimeError(f"indexing {filename} failed: {operation.error}")

    def delete(self, name: str) -> None:
        self.client.file_search_stores.documents.delete(name=name, config={"force": True})

    def stats(self):
        return self.client.file_search_stores.get(name=self.name)
