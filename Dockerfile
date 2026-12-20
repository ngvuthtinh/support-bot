FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.9.7 /uv /usr/local/bin/uv

WORKDIR /app
# Dependencies first, so that code changes do not reinstall them.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY main.py ask.py ./
COPY supportbot ./supportbot

ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
RUN useradd --system app
USER app

# `docker run <image>` and `docker run <image> main.py` both run the job once.
ENTRYPOINT ["python"]
CMD ["main.py"]
