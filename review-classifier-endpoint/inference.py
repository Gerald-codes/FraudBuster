"""
Corrected inference.py for SageMaker deployment
SageMaker automatically handles model download from S3
"""

import json
import torch
from transformers import BertForSequenceClassification, BertTokenizer


def model_fn(model_dir,context=None):
    """
    Load the model and tokenizer from model_dir.
    
    SageMaker automatically:
    1. Downloads your model.tar.gz from S3
    2. Extracts it to /opt/ml/model (which is model_dir)
    3. Calls this function with model_dir="/opt/ml/model"
    
    Args:
        model_dir (str): Path where SageMaker extracted your model files
        
    Returns:
        tuple: (model, tokenizer)
    """
    print(f"Loading model from: {model_dir}")
    
    # Load model and tokenizer directly from model_dir
    # SageMaker has already extracted everything here
    model = BertForSequenceClassification.from_pretrained(model_dir)
    tokenizer = BertTokenizer.from_pretrained(model_dir)
    
    # Set to evaluation mode
    model.eval()
    
    print("✓ Model and tokenizer loaded successfully")
    return model, tokenizer


def input_fn(request_body, content_type='application/json'):
    """
    Deserialize the input data from the request.
    
    Args:
        request_body: The request body (bytes or string)
        content_type: Content type of the request
        
    Returns:
        str or list: The text(s) to classify
    """
    print(f"Processing input with content_type: {content_type}")
    
    if content_type == 'application/json':
        input_data = json.loads(request_body)
        
        # Handle different input formats
        if isinstance(input_data, dict):
            # Support {"inputs": "text"}, {"text": "text"}, {"input": "text"}
            text = input_data.get('inputs') or input_data.get('text') or input_data.get('input', '')
        elif isinstance(input_data, str):
            text = input_data
        elif isinstance(input_data, list):
            text = input_data  # Batch of texts
        else:
            raise ValueError(f"Unsupported input format: {type(input_data)}")
        
        print(f"Parsed input: {str(text)[:100]}...")
        return text
    
    elif content_type == 'text/plain':
        return request_body.decode('utf-8') if isinstance(request_body, bytes) else request_body
    
    else:
        raise ValueError(f"Unsupported content type: {content_type}")


def predict_fn(input_data, model_and_tokenizer):
    """
    Perform inference using the model and tokenizer.
    
    Args:
        input_data: Text or list of texts from input_fn
        model_and_tokenizer: Tuple of (model, tokenizer) from model_fn
        
    Returns:
        dict or list: Prediction results
    """
    model, tokenizer = model_and_tokenizer
    
    # Handle single string or list of strings
    if isinstance(input_data, str):
        texts = [input_data]
        single_input = True
    else:
        texts = input_data
        single_input = False
    
    print(f"Making predictions for {len(texts)} text(s)")
    
    # Tokenize
    inputs = tokenizer(
        texts,
        return_tensors='pt',
        truncation=True,
        padding=True,
        max_length=512
    )
    
    # Make predictions
    with torch.no_grad():
        outputs = model(**inputs)
        logits = outputs.logits
        predictions = torch.argmax(logits, dim=-1)
        probabilities = torch.softmax(logits, dim=-1)
    
    # Format results
    results = []
    for pred, probs in zip(predictions, probabilities):
        predicted_class = pred.item()
        confidence = probs[predicted_class].item()
        
        classification = 'Machine-generated' if predicted_class == 1 else 'Original'
        
        results.append({
            'classification': classification,
            'label': f'LABEL_{predicted_class}',
            'confidence': float(confidence)
        })
    
    print(f"Predictions: {results}")
    
    # Return single result for single input
    return results[0] if single_input else results


def output_fn(prediction, accept='application/json'):
    """
    Serialize the prediction output.
    
    Args:
        prediction: Result from predict_fn
        accept: Desired response content type
        
    Returns:
        tuple: (serialized_output, content_type)
    """
    if accept == 'application/json':
        return json.dumps(prediction), accept
    else:
        raise ValueError(f"Unsupported accept type: {accept}")