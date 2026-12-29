FROM python:3.12-slim

RUN pip install --no-cache-dir uv==0.13.6

WORKDIR /app

# The dependencies change rarely and the code changes often: installed first, they come from the build cache.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev

COPY . .

ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONUNBUFFERED=1
EXPOSE 8003
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8003"]
