FROM python:3.10-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*


# Copy requirements
COPY requirements-flask.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements-flask.txt

# Copy proto file and generate gRPC code
COPY review_classifier.proto .
RUN python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. review_classifier.proto

# Copy proto file and generate gRPC code
COPY relevance_scorer.proto .
RUN python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. relevance_scorer.proto

# Copy proto file and generate gRPC code
COPY scraper.proto .
RUN python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. scraper.proto

# Copy proto file and generate gRPC code
COPY mongo_store.proto .
RUN python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. mongo_store.proto

# Copy proto file and generate gRPC code
COPY scraper.proto .
RUN python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. scraper.proto

# Copy proto file and generate gRPC code
COPY mongo_store.proto .
RUN python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. mongo_store.proto

# Copy proto file and generate gRPC code
COPY scraper.proto .
RUN python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. scraper.proto

# Copy proto file and generate gRPC code
COPY mongo_store.proto .
RUN python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. mongo_store.proto

# Copy application files
COPY app_grpc.py .
COPY review_recommendation.py .
COPY redis_helper.py .
COPY templates/ ./templates/
COPY static/ ./static/

# Expose Flask port
EXPOSE 5000

# Run the Flask app
CMD ["python", "app_grpc.py"]   