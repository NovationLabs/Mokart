FROM python:3.12-slim

RUN pip install --no-cache-dir uv

WORKDIR /app

COPY pyproject.toml uv.lock ./

RUN uv sync --no-dev

COPY agent.py agent_api.py ./

# Force uv to use the venv already built above
ENV PATH="/app/.venv/bin:$PATH"

RUN useradd --system --uid 10001 --no-create-home mokart
USER mokart

EXPOSE 8000

CMD ["uvicorn", "agent_api:app", "--host", "0.0.0.0", "--port", "8000"]
