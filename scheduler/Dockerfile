FROM python:3.10-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements from scheduler directory
COPY scheduler/requirements-scheduler.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements-scheduler.txt

# Copy proto files from centralized protos directory and generate gRPC code
COPY protos/review_classifier.proto .
RUN python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. review_classifier.proto

COPY protos/relevance_scorer.proto .
RUN python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. relevance_scorer.proto

COPY protos/scraper.proto .
RUN python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. scraper.proto

COPY protos/mongo_store.proto .
RUN python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. mongo_store.proto

# Copy shared utility files from flask-app
COPY flask-app/redis_helper.py .
COPY flask-app/review_recommendation.py .

# Copy scheduler script from scheduler directory
COPY scheduler/scheduler.py .

# Environment variable for Python
ENV PYTHONUNBUFFERED=1

# Run the scheduler
CMD ["python", "scheduler.py"]
