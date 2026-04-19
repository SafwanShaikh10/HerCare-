# --- HERCARE+ ULTRASOUND API DOCKERFILE ---
FROM python:3.11-slim

WORKDIR /app

# Install dependencies (TensorFlow, MLflow, etc.)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application files
COPY . .

# Expose port
EXPOSE 5003

CMD ["python", "app.py"]
