FROM python:3.10-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY relevance-scorer/requirements-relevance-scorer.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements-relevance-scorer.txt 

# Copy proto file and generate gRPC code
COPY protos/relevance_scorer.proto .
RUN python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. relevance_scorer.proto

# Copy the service code
COPY relevance-scorer/relevance_scorer.py .

# Expose gRPC port
EXPOSE 50052

# Run the service
CMD ["python", "relevance_scorer.py"]
