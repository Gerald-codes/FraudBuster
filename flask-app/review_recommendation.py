def calculate_enhanced_recommendation(
    authentic_percentage: float,
    relevance_score: float,
    product_rating: float,
    total_reviews_scraped: int,
    total_reviews_on_amazon: int
):
    """
    AI-first recommendation focusing on authenticity and relevance analysis.
    """
    
    # Rebalanced weights - AI analysis first!
    WEIGHT_AUTHENTICITY = 0.40  # 40% - Most important
    WEIGHT_RELEVANCE = 0.30     # 30% - Second most important
    WEIGHT_RATING = 0.20        # 20% - Supporting factor
    WEIGHT_VOLUME = 0.10        # 10% - Minor credibility boost
    
    # Sample size confidence multiplier
    if total_reviews_scraped < 3:
        confidence_multiplier = 0.5  # Less harsh penalty
    elif total_reviews_scraped < 5:
        confidence_multiplier = 0.7
    elif total_reviews_scraped < 7:
        confidence_multiplier = 0.85
    else:
        confidence_multiplier = 1.0
    
    # 1. Sample Authenticity (0-40 points) - HIGHEST WEIGHT
    # Use square root to be less harsh on low percentages
    authentic_decimal = authentic_percentage / 100
    relevance_decimal = relevance_score/100
    authenticity_score = authentic_decimal * 40 * confidence_multiplier

    REALISTIC_MAX_RELEVANCE = 0.7

    normalized_relevance = min(relevance_decimal / REALISTIC_MAX_RELEVANCE, 1.0)

    # 2. Sample Relevance (0-30 points) - SECOND HIGHEST
    relevance_contribution = normalized_relevance  * 30 * confidence_multiplier
    
    # 3. Amazon Product Rating (0-20 points) - REDUCED WEIGHT
    rating_contribution = ((product_rating - 1) / 4) * 20
    
    # 4. Review Volume Credibility Boost (0-10 points) - REDUCED WEIGHT
    if total_reviews_on_amazon >= 10000:
        volume_boost = 10
    elif total_reviews_on_amazon >= 5000:
        volume_boost = 8
    elif total_reviews_on_amazon >= 1000:
        volume_boost = 6
    elif total_reviews_on_amazon >= 500:
        volume_boost = 4
    elif total_reviews_on_amazon >= 100:
        volume_boost = 2
    else:
        volume_boost = 0
    
    
    # Calculate final score
    final_score = (
        authenticity_score + 
        relevance_contribution + 
        rating_contribution + 
        volume_boost 
    )
    
    # More reasonable floor and ceiling
    final_score = max(final_score, 15)
    final_score = min(final_score, 100)
    
    # Normalize for percentage display in UI
    authenticity_percent = (authenticity_score / (40 * confidence_multiplier)) * 100 if confidence_multiplier > 0 else 0
    relevance_percent = (relevance_contribution / (30 * confidence_multiplier)) * 100 if confidence_multiplier > 0 else 0
    rating_percent = (rating_contribution / 20) * 100
    volume_percent = (volume_boost / 10) * 100
    
    # More nuanced recommendation thresholds
    if final_score >= 65:
        recommendation = "BUY"
        risk_level = "LOW"
        emoji = "✅"
        color = "success"
        message = f"High authenticity ({authentic_percentage:.1f}%) and good relevance. Product shows genuine reviews."
    elif final_score >= 45:
        recommendation = "CONSIDER"
        risk_level = "MEDIUM"
        emoji = "⚠️"
        color = "warning"
        message = f"Mixed signals. Authenticity: {authentic_percentage:.1f}%. Review carefully before purchasing."
    elif final_score >= 30:
        recommendation = "CAUTION"
        risk_level = "HIGH"
        emoji = "⚠️"
        color = "warning"
        message = f"Low authenticity ({authentic_percentage:.1f}%) detected. Proceed with caution."
    else:
        recommendation = "AVOID"
        risk_level = "VERY HIGH"
        emoji = "🚨"
        color = "danger"
        message = f"Significant concerns with review authenticity ({authentic_percentage:.1f}%). Not recommended."
    
    # Generate insights focused on AI analysis
    insights = []
    
    # Authenticity insights (most important)
    if authentic_percentage < 30:
        insights.append(f"🚨 Critical: Only {authentic_percentage:.1f}% of analyzed reviews appear authentic")
    elif authentic_percentage < 45:
        insights.append(f"⚠️ Concern: {authentic_percentage:.1f}% authenticity rate is below expectations")
    elif authentic_percentage < 65:
        insights.append(f"⚠️ Moderate authenticity: {authentic_percentage:.1f}% of analyzed reviews")
    else:
        insights.append(f"✅ Strong authenticity: {authentic_percentage:.1f}% of analyzed reviews are genuine")
    
    # Relevance insights (relevance_score is 0-100 scale)
    if relevance_score < 20:
        insights.append(f"🚨 Reviews show very low relevance to product features")
    elif relevance_score < 40:
        insights.append(f"⚠️ Reviews may not focus on key product features")
    elif relevance_score >= 60:
        insights.append(f"✅ Reviews are highly relevant to product features")
    
    # Sample size context
    if total_reviews_scraped < 10:
        insights.append(f"⚠️ Analysis based on {total_reviews_scraped} reviews (small sample)")
    else:
        insights.append(f"✅ Analyzed {total_reviews_scraped} reviews from {total_reviews_on_amazon:,} total")
    
    # Product rating (lower priority)
    if product_rating >= 4.5:
        insights.append(f"✅ Excellent Amazon rating: {product_rating:.1f}★")
    elif product_rating >= 4.0:
        insights.append(f"✅ Good Amazon rating: {product_rating:.1f}★")
    elif product_rating < 3.5:
        insights.append(f"⚠️ Below average rating: {product_rating:.1f}★")
    
    # Volume credibility (lowest priority)
    if total_reviews_on_amazon >= 10000:
        insights.append(f"✅ High review volume ({total_reviews_on_amazon:,}) adds credibility")
    
    # Adjustments applied
    adjustments = []
    if confidence_multiplier < 1.0:
        adjustments.append(f"Applied {int(confidence_multiplier*100)}% confidence multiplier due to sample size of {total_reviews_scraped}")
    if volume_boost > 0:
        adjustments.append(f"Added +{volume_boost} points for review volume ({total_reviews_on_amazon:,} reviews)")
    # Add context about AI-first approach
    adjustments.append(f"Prioritized AI authenticity analysis (40%) and relevance scoring (30%)")
    
    return {
        "score": round(final_score, 2),
        "action": recommendation,
        "recommendation": recommendation,
        "risk_level": {
            "level": risk_level,
            "icon": emoji
        },
        "emoji": emoji,
        "color": color,
        "message": message,
        "overall_score": round(final_score, 2),
        "confidence": f"Confidence Level: {int(confidence_multiplier * 100)}% (based on {total_reviews_scraped} reviews)",
        "volume_credibility": "Very High" if total_reviews_on_amazon >= 10000 else
                            "High" if total_reviews_on_amazon >= 1000 else
                            "Medium" if total_reviews_on_amazon >= 100 else "Low",
        "insights": insights,
        "adjustments": adjustments,
        "breakdown": {
            "authenticity": round(authenticity_score, 2),
            "relevance": round(relevance_contribution, 2),
            "rating": round(rating_contribution, 2),
            "volume": round(volume_boost, 2),
             "max_points": {
            "authenticity": 40,
            "relevance": 30,
            "rating": 20,
            "volume": 10
        },
            "weights": {
                "authenticity": WEIGHT_AUTHENTICITY,
                "relevance": WEIGHT_RELEVANCE,
                "rating": WEIGHT_RATING,
                "volume": WEIGHT_VOLUME
            },
            "authenticity_contribution": round(authenticity_score, 2),
            "relevance_contribution": round(relevance_contribution, 2),
            "rating_contribution": round(rating_contribution, 2),
            "volume_boost": volume_boost,
            "confidence_multiplier": confidence_multiplier
        }
    }
