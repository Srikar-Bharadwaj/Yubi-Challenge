FROM python:3.12.16-slim-bookworm
WORKDIR /app
COPY pyproject.toml README.md SUBMISSION.md ./
COPY src ./src
COPY tests ./tests
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
CMD ["python", "-m", "src.main", "--ticks", "10000", "--seed", "7", "--regime", "mixed"]
