from flask import Flask, request, jsonify
from flask_cors import CORS
import pandas as pd
import json
import os
import requests
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np

app = Flask(__name__)
CORS(app)

GROQ_API_KEY = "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"
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = os.path.join(BASE_DIR, 'symptom-disease-train-dataset.csv')
JSON_PATH = os.path.join(BASE_DIR, 'mapping.json')

# Global state
mapping = {}
id_to_disease = {}
vectorizer = None
tfidf_matrix = None
df = None

def initialize_engine():
    global mapping, id_to_disease, vectorizer, tfidf_matrix, df
    print("Initializing Engine (Learning Database)...")
    df = pd.read_csv(CSV_PATH)
    with open(JSON_PATH, 'r') as f:
        mapping = json.load(f)
    
    id_to_disease = {v: k for k, v in mapping.items()}
    
    vectorizer = TfidfVectorizer(stop_words='english')
    tfidf_matrix = vectorizer.fit_transform(df['text'].fillna(''))
    print(f"Engine initialized with {len(df)} records.")

initialize_engine()

def verify_with_ai(user_input, local_prediction):
    """Consult Groq Cloud to verify the prediction."""
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json"
    }
    
    prompt = f"""
    You are a professional medical diagnostic assistant.
    User Symptoms: "{user_input}"
    Local Database Suggestion: "{local_prediction}"
    
    Tasks:
    1. Determine the most likely disease based on the symptoms.
    2. If the symptoms are not medical (e.g., 'hey', 'hello', gibberish), set verified_disease to "Unknown Symptoms".
    3. Provide a confidence level between 0 and 100 based on how well the symptoms match the disease.
    4. Provide a brief (1-2 sentences) description of the disease.
    5. MUST return a disease name that is medically recognized.
    
    Return ONLY a JSON object:
    {{
        "verified_disease": "Disease Name",
        "confidence": 85,
        "is_medical": true/false,
        "description": "Brief description here"
    }}
    """

    data = {
        "model": "llama-3.3-70b-versatile",
        "messages": [{"role": "user", "content": prompt}],
        "response_format": {"type": "json_object"}
    }
    
    try:
        response = requests.post(url, headers=headers, json=data)
        response.raise_for_status()
        result = response.json()
        return json.loads(result['choices'][0]['message']['content'])
    except Exception as e:
        print(f"AI Verification failed: {e}")
        return None

def update_database(symptoms, verified_disease):
    """Append new verified data to the dataset and re-initialize."""
    global df
    
    # Check if disease exists in our mapping
    label = mapping.get(verified_disease)
    if label is None:
        # Try a case-insensitive search or simple fuzzy check
        for name, lid in mapping.items():
            if name.lower() == verified_disease.lower():
                label = lid
                verified_disease = name
                break
    
    if label is not None:
        print(f"Updating database with new learning: {verified_disease}")
        new_row = pd.DataFrame({'text': [symptoms], 'label': [label]})
        new_row.to_csv(CSV_PATH, mode='a', header=False, index=False)
        # Re-initialize to include new data in future searches
        initialize_engine()
        return True
    return False

@app.route('/predict', methods=['POST'])
def predict():
    try:
        data = request.json
        user_input = data.get('symptoms', '')
        
        if not user_input:
            return jsonify({'error': 'No symptoms provided'}), 400
            
        # 1. Local Search
        user_tfidf = vectorizer.transform([user_input])
        similarities = cosine_similarity(user_tfidf, tfidf_matrix).flatten()
        best_match_idx = np.argmax(similarities)
        max_similarity = similarities[best_match_idx]
        
        local_label = df.iloc[best_match_idx]['label']
        local_disease = id_to_disease.get(local_label, "Unknown")
        
        # 2. AI Verification & Learning
        # We verify with AI regardless of local confidence to ensure "learning"
        ai_result = verify_with_ai(user_input, local_disease)
        
        final_disease = local_disease
        confidence = float(max_similarity)
        learned = False

        if ai_result:
            verified_name = ai_result.get('verified_disease')
            ai_confidence = ai_result.get('confidence', 0)
            ai_description = ai_result.get('description', '')
            
            if verified_name and verified_name.lower() != "none" and verified_name != "Unknown Symptoms":
                final_disease = verified_name
                description = ai_description
                # Use AI confidence if medical, otherwise local similarity
                confidence = float(ai_confidence) / 100.0 if ai_result.get('is_medical') else float(max_similarity)
                
                # Update database for learning (if medical and not already high confidence)
                if ai_result.get('is_medical') and max_similarity < 0.9:
                    learned = update_database(user_input, verified_name)
            else:
                final_disease = "Unknown or Non-Medical Input"
                description = ""
                confidence = 0.0

        return jsonify({
            'disease': final_disease,
            'confidence': confidence,
            'description': description,
            'learned': learned,
            'local_match': local_disease
        })
    except Exception as e:
        print(f"Error in predict: {e}")
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)
