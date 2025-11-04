FROM python:3.10-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY flask-app/requirements-flask.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements-flask.txt

# Copy proto files from centralized protos directory and generate gRPC code
COPY protos/review_classifier.proto .
RUN python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. review_classifier.proto

COPY protos/relevance_scorer.proto .
RUN python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. relevance_scorer.proto

COPY protos/scraper.proto .
RUN python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. scraper.proto

COPY protos/mongo_store.proto .
RUN python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. mongo_store.proto

# Copy application files
COPY flask-app/app_grpc.py .
COPY flask-app/review_recommendation.py .
COPY flask-app/redis_helper.py .
COPY flask-app/templates/ ./templates/
COPY flask-app/static/ ./static/

# Expose Flask port
EXPOSE 5000

ENV PYTHONUNBUFFERED=1

# Run the Flask app
CMD ["python", "app_grpc.py"]
