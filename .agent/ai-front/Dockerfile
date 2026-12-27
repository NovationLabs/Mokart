FROM python:3.15-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py ./
COPY static/ ./static/
COPY templates/ ./templates/

RUN useradd --system --uid 10001 --no-create-home mokart
USER mokart

EXPOSE 4000
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "4000"]
