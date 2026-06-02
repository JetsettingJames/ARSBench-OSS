# ARSBench API Dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for layer caching
COPY arsbench_platform/api/requirements.txt /app/arsbench_platform/api/
RUN pip install --no-cache-dir -r /app/arsbench_platform/api/requirements.txt

# Copy the entire project (needed for arsbench imports)
COPY . /app/

# Set Python path to include src
ENV PYTHONPATH=/app/src:/app

# Expose port
EXPOSE 8080

# Run the API
CMD ["uvicorn", "arsbench_platform.api.main:app", "--host", "0.0.0.0", "--port", "8080"]
