FROM python:3.12-slim AS build
WORKDIR /opt/causaliq
RUN pip install --no-cache-dir uv==0.14.0
COPY pyproject.toml uv.lock ./
COPY apps/pyproject.toml apps/uv.lock apps/
RUN uv sync --project apps --locked --no-dev --no-install-package causaliq
COPY src/ src/
RUN uv sync --project apps --locked --no-dev --no-editable

FROM python:3.12-slim
WORKDIR /opt/causaliq
ENV PATH="/opt/causaliq/apps/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd --create-home --uid 10001 app
COPY --from=build /opt/causaliq/apps/.venv apps/.venv
COPY alembic.ini .
COPY migrations/ migrations/
COPY portfolio/ portfolio/
COPY apps/*.py apps/
COPY apps/.streamlit/ .streamlit/
USER app
CMD ["uvicorn","apps.api:app","--host","0.0.0.0","--port","8000"]
