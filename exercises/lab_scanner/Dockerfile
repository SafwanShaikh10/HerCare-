# --- HERCARE+ LAB SCANNER DOCKERFILE ---
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies for OCR and Image processing
RUN apt-get update && apt-get install -y \
    libgl1-mesa-glx \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application files
COPY . .

# Expose port
EXPOSE 5001

CMD ["python", "app.py"]
