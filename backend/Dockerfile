# Built from the top folder. Training and serving share one Python and one set of library versions, because a saved
# scikit-learn model is only safe to load with the versions that wrote it. The exact Python version is part of
# models/model.json, so another one would show up as a difference after training.
FROM python:3.14.11-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app/backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt
COPY backend/ml ml

# Training, measuring and tests.
FROM base AS tools
COPY backend/requirements-dev.txt .
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements-dev.txt
COPY backend/pytest.ini .
COPY backend/api api
COPY backend/tests tests
COPY data ../data
COPY models ../models

FROM base AS api
COPY backend/api api
COPY models ../models
RUN useradd --uid 1000 --no-create-home edgesense
USER 1000
EXPOSE 5000
CMD ["gunicorn", "--bind=0.0.0.0:5000", "--workers=1", "--threads=8", "--worker-tmp=/dev/shm", "--no-control-socket", "api.app:create_app()"]
