import tensorflow as tf
import numpy as np
from tensorflow.keras.preprocessing import image
import os
import mlflow
import mlflow.keras
import time
import matplotlib.pyplot as plt
from PIL import Image

# --- MODEL CONSTANTS ---
IMG_SIZE = (224, 224)
CLASS_NAMES = ["Abnormal", "Normal"]

def build_clean_model():
    base_model = tf.keras.applications.MobileNetV2(
        input_shape=(IMG_SIZE[0], IMG_SIZE[1], 3),
        include_top=False,
        weights=None
    )

    inputs = tf.keras.Input(shape=(IMG_SIZE[0], IMG_SIZE[1], 3))
    x = base_model(inputs, training=False)
    x = tf.keras.layers.GlobalAveragePooling2D()(x)
    x = tf.keras.layers.Dropout(0.4)(x)
    outputs = tf.keras.layers.Dense(1, activation='sigmoid')(x)

    model = tf.keras.Model(inputs, outputs)
    return model


class PCOSPredictor:
    def __init__(self, weights_path="best_MobileNetV2.h5"):
        self.model = build_clean_model()
        if os.path.exists(weights_path):
            self.model.load_weights(weights_path)
            print(f"Model weights loaded successfully from {weights_path}")
        else:
            print(f"ERROR: Weights file {weights_path} not found.")

    def predict(self, img_path):

        with mlflow.start_run(run_name=f"Inference_{int(time.time())}", nested=True):

            mlflow.set_tag("model_type", "MobileNetV2")
            mlflow.set_tag("stage", "inference")
            mlflow.set_tag("project", "HerCare+")
            mlflow.set_tag("error", "false")

            if not os.path.exists(img_path):
                mlflow.set_tag("error", "true")
                mlflow.log_param("error_type", "FileNotFound")
                return "File not found", 0.0

            try:
                # Load image
                img = image.load_img(img_path, target_size=IMG_SIZE)
                img_array = image.img_to_array(img)
                img_array = np.expand_dims(img_array, axis=0)
                img_array = tf.keras.applications.mobilenet_v2.preprocess_input(img_array)

                # Timing
                start_time = time.time()
                prediction_val = float(self.model.predict(img_array, verbose=0)[0][0])
                response_time = time.time() - start_time

                # Probabilities
                prob_normal = prediction_val
                prob_abnormal = 1.0 - prediction_val

                label_idx = 1 if prediction_val > 0.5 else 0
                label = CLASS_NAMES[label_idx]
                confidence = prob_normal if label_idx == 1 else prob_abnormal

                # --- MLFLOW LOGGING ---

                # Metrics
                mlflow.log_metric("confidence", float(confidence))
                mlflow.log_metric("response_time", float(response_time))
                mlflow.log_metric("prediction_label", 1 if label == "Abnormal" else 0)

                # Params
                mlflow.log_param("prediction", label)
                mlflow.log_param("file_name", os.path.basename(img_path))
                mlflow.log_param("model_name", "MobileNetV2")

                # Image size
                img_check = Image.open(img_path)
                width, height = img_check.size
                mlflow.log_param("image_width", width)
                mlflow.log_param("image_height", height)

                # 🔥 MODEL LOGGING (ONLY ADDITION)
                mlflow.keras.log_model(self.model, "model")

                # Visualization
                plt.figure(figsize=(6, 4))
                classes = ['Abnormal', 'Normal']
                probabilities = [prob_abnormal, prob_normal]

                plt.bar(classes, probabilities, color=['lightcoral', 'lightgreen'])
                plt.ylim(0, 1.0)
                plt.ylabel('Probability')
                plt.title(f'Diagnosis: {label} ({confidence*100:.1f}%)')

                plot_path = "prediction_plot.png"
                plt.savefig(plot_path)
                mlflow.log_artifact(plot_path)
                plt.close()

                return label, float(confidence)

            except Exception as e:
                mlflow.set_tag("error", "true")
                mlflow.log_param("error_msg", str(e))
                print(f"Prediction Error: {e}")
                return "Error", 0.0


# --- TEST BLOCK ---
if __name__ == "__main__":
    predictor = PCOSPredictor("best_MobileNetV2.h5")

    test_image_path = "test_image.jpg"

    if os.path.exists(test_image_path):
        label, score = predictor.predict(test_image_path)
        print(f"--- TEST RESULT ---")
        print(f"Prediction: {label}")
        print(f"Confidence: {score*100:.2f}%")
        print("Check MLflow UI for graphs and metrics.")
    else:
        print("\nUsage: Place an image named 'test_image.jpg' in this folder and run again to verify.") 