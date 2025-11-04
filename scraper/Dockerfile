FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update && \
    apt-get install -y gcc build-essential && \
    rm -rf /var/lib/apt/lists/*

COPY scraper/requirements.txt /app/
RUN pip install --upgrade pip && pip install -r requirements.txt

# Copy proto file and generate gRPC code
COPY protos/scraper.proto .
RUN python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. scraper.proto

COPY scraper/scraper.py .

EXPOSE 50053 

# Entry point for running the scraper
# Replace below with your actual entry command, e.g. for CLI usage:
CMD ["python", "scraper.py", "--url", "<URL>", "--mongo-uri", "mongodb://your-mongodb-uri:27017", "--db", "reviewsdb"]
