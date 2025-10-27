
# README

## Overview

This repository contains scripts for deploying a machine learning model using **Amazon SageMaker**. The main script is `sage-maker.py`, which uses **Hugging Face** to deploy a model for inference. The inference script, `inference.py`, handles the prediction logic on the SageMaker endpoint.

## Prerequisites

Before running the script, you must configure your AWS credentials. Here's how to do that:

### 1. **AWS Credentials Configuration**

To authenticate with AWS services, you'll need to configure your **AWS Access Key ID** and **AWS Secret Access Key**. You can do this in two ways:

#### Option 1: Using AWS CLI
If you have AWS CLI installed, you can configure your credentials by running:

```bash
aws configure
```

This command will prompt you to enter your **AWS Access Key ID**, **AWS Secret Access Key**, **Region**, and **Output format**.

#### Option 2: Manually Setting Credentials
You can also set the environment variables directly in your terminal:

```bash
export AWS_ACCESS_KEY_ID="your-access-key-id"
export AWS_SECRET_ACCESS_KEY="your-secret-access-key"
export AWS_DEFAULT_REGION="your-region"
```

Replace `your-access-key-id`, `your-secret-access-key`, and `your-region` with your actual AWS credentials and region (e.g., `ap-southeast-1`).

## Running the Script

### 1. **Run the `sage-maker.py` script**

Once your AWS credentials are set up, you can deploy the model to SageMaker by running:

```bash
python sage-maker.py
```

This script will:
1. Define the **SageMaker role** and **model data location** in S3.
2. Deploy the model to SageMaker using **Hugging Face**.
3. Make a sample prediction using the deployed endpoint.

### 2. **Dependencies**

Ensure you have the required Python libraries installed. You can install them using pip:

```bash
pip install sagemaker torch transformers
```

### 3. **Important Files**
- `sage-maker.py`: Main script that handles model deployment.
- `inference.py`: Inference script that processes incoming requests to the model and returns predictions.

---
### 4. **Run the Redis**
```bash
docker pull redis
docker run --name redis-container -p 6379:6379 -d redis
pip install redis```
```

### 5. **Run the Flask app**
```bash
docker compose down

docker compose up --build

```

## Notes

- Ensure that your **S3 bucket** (`review-classifier-model`) and **model data** are properly set up before running the script.
- Adjust the **IAM role** (`ReviewClassifierV2`) with the necessary SageMaker permissions.
- The script uses an **ml.m5.large** instance type by default; you can adjust this based on your use case.
