import grpc
from concurrent import futures
import torch
from transformers import BertForSequenceClassification, BertTokenizer
import review_classifier_pb2
import review_classifier_pb2_grpc
import time

class ReviewClassifierServicer(review_classifier_pb2_grpc.ReviewClassifierServicer):
    def __init__(self):
        print("Loading BERT model...")
        self.model = BertForSequenceClassification.from_pretrained('./review_classifier_model')
        self.tokenizer = BertTokenizer.from_pretrained('./review_classifier_model')
        self.model.eval()
        print("Model loaded successfully!")

    def ClassifyReview(self, request, context):
        try:
            review_text = request.review_text
            
            # Tokenize the review
            inputs = self.tokenizer(
                review_text, 
                return_tensors='pt', 
                truncation=True, 
                padding=True, 
                max_length=512
            )

            # Get predictions
            with torch.no_grad():
                logits = self.model(**inputs).logits
                probabilities = torch.softmax(logits, dim=-1)
                predicted_class = torch.argmax(logits, dim=-1).item()
                confidence = probabilities[0][predicted_class].item()

            # Return the classification
            classification = 'Machine-generated' if predicted_class == 1 else 'Original'
            
            return review_classifier_pb2.ReviewResponse(
                classification=classification,
                confidence=confidence
            )
        except Exception as e:
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(f'Error processing review: {str(e)}')
            return review_classifier_pb2.ReviewResponse()

def serve():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    review_classifier_pb2_grpc.add_ReviewClassifierServicer_to_server(
        ReviewClassifierServicer(), server
    )
    server.add_insecure_port('[::]:50051')
    print("BERT Model Service starting on port 50051...")
    server.start()
    server.wait_for_termination()

if __name__ == '__main__':
    serve()