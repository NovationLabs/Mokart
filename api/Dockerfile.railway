FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends gcc libpq-dev openssl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py ./
COPY auth/ ./auth/
COPY circuits/ ./circuits/
COPY config/ ./config/
COPY dashboard/ ./dashboard/
COPY esp32_ota/ ./esp32_ota/
COPY esp32_test/ ./esp32_test/
COPY models/ ./models/
COPY sessions/ ./sessions/
COPY users/ ./users/

RUN useradd --system --uid 10001 --no-create-home mokart
USER mokart

EXPOSE 5000

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "5000"]
