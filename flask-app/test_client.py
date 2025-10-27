import grpc
import review_classifier_pb2
import review_classifier_pb2_grpc

def test_review_classifier():
    # Connect to gRPC service
    channel = grpc.insecure_channel('localhost:50051')
    stub = review_classifier_pb2_grpc.ReviewClassifierStub(channel)
    
    # Test request
    test_review = "This product is amazing! I love it so much. Highly recommended for everyone."
    
    try:
        request = review_classifier_pb2.ReviewRequest(review_text=test_review)
        response = stub.ClassifyReview(request)
        
        print(f"Review: {test_review}")
        print(f"Classification: {response.classification}")
        print(f"Confidence: {response.confidence:.4f}")
        
    except grpc.RpcError as e:
        print(f"Error: {e.code()}: {e.details()}")
    finally:
        channel.close()

if __name__ == '__main__':
    test_review_classifier()
