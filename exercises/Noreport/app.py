from flask import Flask, request, jsonify
from flask_cors import CORS
import joblib
import pandas as pd
import os

app = Flask(__name__)
CORS(app)

# Load the model
MODEL_PATH = os.path.join(os.path.dirname(__file__), "pcos_rf_model.pkl")
model = joblib.load(MODEL_PATH)

FEATURE_COLS = [
    "PeriodFrequency", "WeightGain", "ExcessHair", "SkinDarkening",
    "HairLoss", "Acne", "FastFood", "Exercise",
    "MoodSwings", "RegularPeriods", "PeriodDuration"
]

@app.route('/health', methods=['GET'])
def health():
    return jsonify({"status": "healthy", "service": "noreport-api"})

@app.route('/predict', methods=['POST'])
def predict():
    try:
        data = request.json
        # Map inputs to the feature column order
        # Expected mapping: Yes -> 1, No -> 0 for yesno types
        
        row_data = []
        for feat in FEATURE_COLS:
            val = data.get(feat)
            if val is None:
                return jsonify({"error": f"Missing feature: {feat}"}), 400
            row_data.append(float(val))
            
        row = [row_data]
        prob = float(model.predict_proba(row)[0][1])
        prediction = int(model.predict(row)[0])
        
        # Build the formatted message as requested
        assessment = "[!] Higher PCOS Risk" if prediction == 1 else "[OK] Lower PCOS Risk"
        advice = "Please consult a gynecologist or endocrinologist for a proper clinical evaluation." if prediction == 1 else "If symptoms persist, consult a healthcare provider."
        
        # Construct ASCII-style response
        border = "=" * 50
        result_text = f"""
{border}
RESULT
{border}
  PCOS Risk Probability : {prob * 100:.1f}%
  Assessment            : {assessment}

  {advice}

  This tool is for informational purposes only.
  It does not constitute medical advice.
{border}
"""
        
        return jsonify({
            "probability": prob,
            "prediction": prediction,
            "formatted_result": result_text.strip()
        })
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5004)
