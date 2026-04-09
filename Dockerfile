# Dockerfile for Railway deployment
FROM python:3.10-slim

WORKDIR /app

COPY requirements_optimization.txt .
RUN pip install --no-cache-dir -r requirements_optimization.txt

COPY . .

EXPOSE 8000

CMD ["gunicorn", "--bind", "0.0.0.0:8000", "optimization_app:app"]