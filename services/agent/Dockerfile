FROM python:3.12-slim

RUN pip install --no-cache-dir uv==0.13.6

WORKDIR /app

# The dependencies change rarely and the code changes often: installed first, they come from the build cache.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev

# The model that finds names in free text (names.py), checked against its hash.
COPY get_names_model.py ./
RUN python get_names_model.py

COPY . .

ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONUNBUFFERED=1
EXPOSE 8003
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8003"]
