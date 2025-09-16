FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    libpq-dev \
    git \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Install application in development mode
RUN pip install -e .

# Create necessary directories
RUN mkdir -p /tmp/io_manager_storage

# Set environment variables
ENV PYTHONPATH=/app/src
ENV DAGSTER_HOME=/app

EXPOSE 3000