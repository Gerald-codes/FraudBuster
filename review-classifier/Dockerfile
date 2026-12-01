# The fine-tuned BERT weights aren't committed to git, so this build copies them
# out of an existing review-classifier image on Docker Hub (MODEL_IMAGE).
# If review-classifier/review_classifier_model/ exists locally, that copy wins.
#
# The weights are just files, so the source image is always pulled as amd64:
# it works whichever platform this build targets (Apple Silicon or Windows/x86).
ARG MODEL_IMAGE=caffeinatedkong/review-classifier:latest
FROM --platform=linux/amd64 ${MODEL_IMAGE} AS model-source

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

# Model: prefer a local copy, otherwise use the one from MODEL_IMAGE
COPY --from=model-source /app/review_classifier_model/ ./model-from-image/
COPY review-classifier/ ./build-src/
RUN if [ -f build-src/review_classifier_model/config.json ]; then \
        echo "Using local model files"; mv build-src/review_classifier_model ./review_classifier_model; \
    else \
        echo "Using model from MODEL_IMAGE"; mv model-from-image ./review_classifier_model; \
    fi \
    && test -f review_classifier_model/config.json \
    && rm -rf build-src model-from-image

# Copy proto file and generate gRPC code
COPY protos/review_classifier.proto .
RUN python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. review_classifier.proto

# Copy the service code
COPY review-classifier/review_classifier.py .

# Expose gRPC port
EXPOSE 50051

# Run the service
CMD ["python", "review_classifier.py"]
