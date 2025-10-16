from flask import Flask, render_template, request
import random  # For generating random scores
from transformers import BertForSequenceClassification, BertTokenizer
import torch
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


from scraper import scrape_amazon_reviews
app = Flask(__name__)
# Load the model and tokenizer from the saved directory
model = BertForSequenceClassification.from_pretrained('./review_classifier_model')
tokenizer = BertTokenizer.from_pretrained('./review_classifier_model')
# Home route to render the index page
@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        amazon_url = request.form["amazon_url"]
        # Call the scraping function here (we'll add that later)
        product_name,scraped_reviews,feature_bullets = get_amazon_reviews(amazon_url)  # Placeholder scraping
        authentic_reviews_score, relevance_score = score_reviews(scraped_reviews,feature_bullets)
        return render_template("index.html", result={"authentic_reviews_score": authentic_reviews_score, "relevance_score": relevance_score,"product_name": product_name,"reviews":scraped_reviews})
    return render_template("index.html", result=None)

def get_amazon_reviews(url):
    #  function for scraping logic

    reviews = scrape_amazon_reviews(url)

    return reviews['product_name'],reviews['reviews'],reviews['feature_bullets']


# Function to classify reviews
def classify_fake_review(review_text):
    # Tokenize the review
    inputs = tokenizer(review_text, return_tensors='pt', truncation=True, padding=True, max_length=512)

    # Get predictions
    with torch.no_grad():
        logits = model(**inputs).logits
        predicted_class = torch.argmax(logits, dim=-1).item()

    # Return the classification
    return 'Machine-generated' if predicted_class == 1 else 'Original'

def score_reviews(reviews,feature_bullets):
    total_relevance_score = 0
    relevance_score = 0
    original_reviews = 0
    total_reviews = len(reviews)
    # Scoring fake reviews (Machine-generated reviews) - place holder
    for review in reviews:
        review_text = review['review_text']
        review['classification'] = classify_fake_review(review_text)  # Add prediction to the review
        if review['classification'] == 'Original':
            original_reviews += 1
                # Calculate the relevance score for each review based on feature bullets
        relevance_score= calculate_relevance_score(review_text, feature_bullets) *100
        review['relevance_score']  = round(relevance_score,2) 
        total_relevance_score += relevance_score 


    # Calculate the score (percentage of original reviews)
    authentic_reviews_score = (original_reviews / total_reviews) * 100 if total_reviews > 0 else 0
    print(authentic_reviews_score)
    average_relevance_score = total_relevance_score / total_reviews if total_reviews > 0 else 0


    
    return round(authentic_reviews_score, 2), round(average_relevance_score, 2)


# Function to calculate relevance score based on TF-IDF and Cosine Similarity
def calculate_relevance_score(review_text, product_description):
    # Create a TF-IDF vectorizer
    vectorizer = TfidfVectorizer()
    product_description = " ".join(product_description)  # Join all feature bullets into one string

    # Combine the product description and review text into a list for vectorization
    corpus = [review_text, product_description]

    # Fit and transform the corpus (reviews and product description)
    tfidf_matrix = vectorizer.fit_transform(corpus)

    # Calculate cosine similarity between the review and the product description
    cosine_sim = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])

    # Return the similarity score (higher similarity means higher relevance)
    return cosine_sim[0][0]
if __name__ == "__main__":
    app.run(debug=True)
