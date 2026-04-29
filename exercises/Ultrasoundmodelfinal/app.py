from flask import Flask, request, jsonify
from flask_cors import CORS
import os
import time
from prediction import PCOSPredictor
import mlflow
import mlflow.keras

# --- MLFLOW CONFIGURATION ---
import os
# Ensure we use an absolute path for the mlruns directory relative to this file
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
tracking_path = os.path.join(BASE_DIR, "mlruns")
formatted_path = tracking_path.replace('\\', '/')
mlflow.set_tracking_uri(f"file:///{formatted_path}")
mlflow.set_experiment("PCOS_Ultrasound_Diagnosis")
print(f"[MLFLOW] Tracking initialized at: {tracking_path}")

app = Flask(__name__)
# Enable CORS so the local frontend can communicate with this API
CORS(app)

# Load the model directly upon starting the application
model_path = "best_MobileNetV2.h5"
try:
    predictor = PCOSPredictor(model_path)
    print(f"Model {model_path} initialized successfully.")
except Exception as e:
    print(f"Error loading model from {model_path}: {e}")
    predictor = None

@app.route('/health')
def health_check():
    return jsonify({"status": "healthy", "service": "ultrasound_api"}), 200

@app.route('/predict', methods=['POST'])
def predict():
    print(f"[{time.strftime('%H:%M:%S')}] >>> REQUEST RECEIVED: Ultrasound Analysis Upload <<<")
    if predictor is None:
        return jsonify({"success": False, "error": "Model not loaded on server."}), 500
        
    if 'file' not in request.files:
        return jsonify({"success": False, "error": "No file uploaded."}), 400
        
    file = request.files['file']
    # Save file temporarily to disk to be loaded by the image preprocessing
    temp_path = "temp_ultrasound.jpg"
    file.save(temp_path)
    
    try:
        # Inference is now self-tracking via MLflow inside the predictor
        label, score = predictor.predict(temp_path)
        
        # Frame a friendly, conversational sentence based on the label and confidence
        confidence_str = f"{score*100:.1f}%"
        if label.lower() == "abnormal":
            message = (f"The ultrasound analysis detected polycystic-like patterns with a confidence of {confidence_str}. "
                       f"These patterns are often associated with PCOS. We recommend discussing these findings "
                       f"with your healthcare provider for a comprehensive clinical evaluation.")
        else:
            message = (f"Great news! The ultrasound appears to indicate normal ovarian morphology "
                       f"(Confidence: {confidence_str}). Our model did not detect typical cysts associated with PCOS, "
                       f"but always confirm with your doctor.")
            
        return jsonify({
            "success": True,
            "label": label,
            "confidence": score,
            "message": message
        })
    except Exception as e:
        print(f"API Error: {e}")
        return jsonify({"success": False, "error": str(e)}), 500
    finally:
        # Cleanup temporary uploaded images
        if os.path.exists(temp_path):
            os.remove(temp_path)

if __name__ == '__main__':
    # Running on port 5003 to not conflict with the existing port 5000 and 5001 services
    print("\n" + "="*50)
    print(" >>> HERCARE+ ULTRASOUND API: INITIALIZING... <<<")
    print("="*50)
    
    # Wait for predictor to load before starting the server
    if predictor:
        print("\n[SUCCESS] AI Model Loaded. Starting Server...")
        print("Listening on: http://localhost:5003")
        print("Ready for Ultrasound Uploads.")
        print("="*50 + "\n")
    
    app.run(host='0.0.0.0', port=5003, debug=False)
