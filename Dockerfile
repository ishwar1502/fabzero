# FabZero v1.0.0 Standalone Local Studio (pure Python stdlib, AGPL-3.0)
FROM python:3.12-slim

WORKDIR /app
COPY fabzero/ ./fabzero/
COPY catalog/ ./catalog/
COPY chips/ ./chips/
COPY examples/ ./examples/
COPY pyproject.toml README.md LICENSE ./

RUN pip install --no-cache-dir --no-deps .

EXPOSE 8765
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8765/api/health')"
CMD ["fabzero", "serve", "--host", "0.0.0.0", "--port", "8765"]
