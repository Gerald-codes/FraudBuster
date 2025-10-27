import sagemaker
from sagemaker.huggingface import HuggingFaceModel
from sagemaker import get_execution_role
import time
# Define the execution role
role = "arn:aws:iam::825367342670:role/ReviewClassifierV2"

# S3 path to your model.tar.gz file
model_data = 's3://review-classifier-model/review_classifier_model/review_classifier_model.tar.gz'
image_uri = '763104351884.dkr.ecr.ap-southeast-1.amazonaws.com/huggingface-pytorch-inference:2.1.0-transformers4.37.0-cpu-py310-ubuntu22.04'

# Initialize the Hugging Face Model from SageMaker
huggingface_model = HuggingFaceModel(
    model_data=model_data,  # Path to the model in S3
    role=role,  # IAM role with SageMaker permissions
    entry_point='inference.py',  # Path to your inference script
    image_uri=image_uri  # Specify the image URI for ap-southeast-1
)
# Use a unique name with timestamp
# Deploy the model to SageMaker
predictor = huggingface_model.deploy(
    initial_instance_count=1,  # Start with 1 instance
    instance_type='ml.m5.large',  # Instance type (adjust based on your needs)
    endpoint_name="huggingface-endpoint-final" # Name for your endpoint
)
# Step 4: Make a prediction by sending input data to the endpoint
response = predictor.predict({
    'text': 'This is a test input to classify.'
})
print(f"Prediction: {response}")

# Step 5: Delete the endpoint after you're done to avoid unnecessary charges
