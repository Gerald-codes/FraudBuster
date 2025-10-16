
import requests
import json
import re


# Function to extract ASIN from an Amazon product URL
def extract_asin_from_url(url):
    # Regular expression to match the ASIN in Amazon URLs
    asin_match = re.search(r'/dp/([A-Za-z0-9]{10})', url)
    
    if asin_match:
        # Return the ASIN found in the URL
        return asin_match.group(1)
    else:
        return None
    
def scrape_amazon_reviews(url):
    # Placeholder function for scraping logic
    # This is where you would add scraping logic for Amazon product reviews
    # For now, we'll just return a list of dummy reviews
    asin = extract_asin_from_url(url)

    payload = {'api_key': '0278f8394e96e90e65f2d7871b6a87ae', 'asin': asin, 'country': 'sg', 'tld': 'sg'}
    r = requests.get('https://api.scraperapi.com/structured/amazon/product', params=payload)
    # print(r.headers['Content-Type'])
    # print(r.text)
    # Clean the data to extract product name, total reviews, and all individual reviews
    r = r.json()
    cleaned_data = {
        "product_name": r['name'],
        #"total_reviews": r['total_reviews'],
        "feature_bullets":r['feature_bullets'],
        "reviews": []
    }
    # Extract each review's details
    for review in r['reviews']:
        cleaned_data["reviews"].append({
            "reviewer": review['username'],
            # "stars": review['stars'],
            # "date": review['date'],
            "review_text": review['review']
        })

    # Print the cleaned data with all reviews
    print(json.dumps(cleaned_data, indent=4))
    return cleaned_data