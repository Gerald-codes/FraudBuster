FROM python:3.10-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*
# Copy requirements
COPY review-classifier/requirements-bert.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements-bert.txt 

# Copy the model files (pre-trained BERT model)
COPY review-classifier/review_classifier_model/ ./review_classifier_model/

# Copy proto file and generate gRPC code
COPY protos/review_classifier.proto .
RUN python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. review_classifier.proto

# Copy the service code
COPY review-classifier/review_classifier.py .

# Expose gRPC port
EXPOSE 50051

# Run the service
CMD ["python", "review_classifier.py"]