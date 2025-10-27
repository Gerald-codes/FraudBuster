import os

# SageMaker Endpoint Configuration
SAGEMAKER_ENDPOINT_NAME = os.getenv('SAGEMAKER_ENDPOINT_NAME', 'huggingface-endpoint-final')
AWS_REGION = os.getenv('AWS_REGION', 'ap-southeast-1')
