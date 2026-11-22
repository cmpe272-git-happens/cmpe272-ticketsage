FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt requirements-dev.txt ./
# sentence-transformers pulls in PyTorch. The CPU-only build (as in CI) keeps the image
# several GB smaller than the default CUDA build, which matters on the EC2 disk.
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu \
    && pip install -r requirements-dev.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
