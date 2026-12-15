FROM python:3.12-slim
# uv from PyPI (IPv6-reachable; ghcr.io is IPv4-only)
RUN pip install --no-cache-dir uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY mailearn ./mailearn
RUN uv sync --frozen --no-dev
ENV DB_PATH=/data/app.db PYTHONUNBUFFERED=1
VOLUME /data
EXPOSE 8000
# One worker: token-refresh locks and the chart-sync job are in-process.
CMD ["uv", "run", "--no-sync", "uvicorn", "mailearn.app:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*", "--no-access-log"]
