FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
      libgomp1 libxrender1 libxext6 libsm6 \
    && rm -rf /var/lib/apt/lists/*
COPY requirements*.txt ./
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu 'torch==2.7.1+cpu' \
    && pip install --no-cache-dir --constraint requirements-linux-cpu.lock.txt --requirement requirements.txt
RUN useradd --create-home --uid 10001 atlas
COPY --chown=atlas:atlas . .
USER atlas
EXPOSE 8000
CMD ["uvicorn", "atlas.api:app", "--host", "0.0.0.0", "--port", "8000"]
