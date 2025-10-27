import grpc
from concurrent import futures
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import relevance_scorer_pb2
import relevance_scorer_pb2_grpc


class RelevanceScorerServicer(relevance_scorer_pb2_grpc.RelevanceScorerServicer):
    def __init__(self):
        print("Relevance Scorer Service initialized!")
        self.vectorizer = TfidfVectorizer()

    def CalculateRelevance(self, request, context):
        try:
            review_text = request.review_text
            feature_bullets = list(request.feature_bullets)
            
            # Calculate relevance using TF-IDF
            product_description = " ".join(feature_bullets)
            corpus = [review_text, product_description]
            tfidf_matrix = self.vectorizer.fit_transform(corpus)
            cosine_sim = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])
            relevance_score = float(cosine_sim[0][0])
            
            return relevance_scorer_pb2.RelevanceResponse(
                relevance_score=relevance_score
            )
        except Exception as e:
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(f'Error calculating relevance: {str(e)}')
            return relevance_scorer_pb2.RelevanceResponse()


def serve():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    relevance_scorer_pb2_grpc.add_RelevanceScorerServicer_to_server(
        RelevanceScorerServicer(), server
    )
    server.add_insecure_port('[::]:50052')  # Different port
    print("Relevance Scorer Service starting on port 50052...")
    server.start()
    server.wait_for_termination()


if __name__ == '__main__':
    serve()
