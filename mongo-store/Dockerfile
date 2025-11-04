# Use official Python base image
FROM python:3.11-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Set working directory
WORKDIR /app

# Install system dependencies if needed
RUN apt-get update && \
    apt-get install -y gcc build-essential && \
    rm -rf /var/lib/apt/lists/*

# Copy requirements (replace requirements.txt with your file if different)
COPY mongo-store/requirements.txt /app/

# Install Python dependencies
RUN pip install --upgrade pip && pip install -r requirements.txt

# Copy proto file and generate gRPC code
COPY protos/mongo_store.proto .
RUN python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. mongo_store.proto

# Copy the rest of the code
COPY mongo-store/mongo_store.py /app/

# Expose the port your gRPC server listens on
EXPOSE 50052

# Replace below with the actual command to run your server
# For example, if your entrypoint is mongo_store.py:
CMD ["python", "mongo_store.py", "--uri", "mongodb://your-mongodb-uri:27017", "--db", "reviewsdb"]
