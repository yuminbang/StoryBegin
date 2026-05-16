FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

# Use a mirror for faster pip install (optional but recommended for China servers)
RUN pip install --no-cache-dir -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

COPY . .

EXPOSE 8000

# Run auto-migration before starting the server
CMD ["sh", "-c", "python3 scripts/auto_migrate.py && uvicorn main:app --host 0.0.0.0 --port 8000"]
