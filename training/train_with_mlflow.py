import tensorflow as tf
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.metrics import confusion_matrix, classification_report
import mlflow
import mlflow.keras
import os
import time

# --- MLFLOW CONFIGURATION ---
mlflow.set_tracking_uri("sqlite:///mlflow.db")
mlflow.set_experiment("PCOS_Ultrasound_Training")
mlflow.tensorflow.autolog() # Automatically logs loss, accuracy, and model params

# --- CONSTANTS ---
IMG_SIZE = (224, 224)
BATCH_SIZE = 32
EPOCHS = 5 # Reduced for demonstration, adjust as needed
DATA_DIR = "zonodo2"

def load_data():
    """Loads and splits the dataset."""
    train_ds = tf.keras.utils.image_dataset_from_directory(
        DATA_DIR,
        validation_split=0.2,
        subset="training",
        seed=123,
        image_size=IMG_SIZE,
        batch_size=BATCH_SIZE
    )

    val_ds = tf.keras.utils.image_dataset_from_directory(
        DATA_DIR,
        validation_split=0.2,
        subset="validation",
        seed=123,
        image_size=IMG_SIZE,
        batch_size=BATCH_SIZE
    )
    
    # Configure for performance
    AUTOTUNE = tf.data.AUTOTUNE
    train_ds = train_ds.cache().prefetch(buffer_size=AUTOTUNE)
    val_ds = val_ds.cache().prefetch(buffer_size=AUTOTUNE)
    
    return train_ds, val_ds

def build_model():
    """Builds the MobileNetV2 architecture with custom top layers."""
    base_model = tf.keras.applications.MobileNetV2(
        input_shape=(IMG_SIZE[0], IMG_SIZE[1], 3),
        include_top=False,
        weights='imagenet'
    )
    base_model.trainable = False  # Feature extraction initial phase
    
    model = tf.keras.Sequential([
        # Preprocessing: Scale inputs to [-1, 1] for MobileNetV2
        tf.keras.layers.Rescaling(1./127.5, offset=-1),
        base_model,
        tf.keras.layers.GlobalAveragePooling2D(),
        tf.keras.layers.Dropout(0.2),
        tf.keras.layers.Dense(1, activation='sigmoid')
    ])
    
    model.compile(
        optimizer='adam',
        loss='binary_crossentropy',
        metrics=['accuracy', tf.keras.metrics.Precision(name='precision'), tf.keras.metrics.Recall(name='recall')]
    )
    return model

def plot_and_log_artifacts(history, model, val_ds):
    """Generates plots and logs them as artifacts to MLflow."""
    # 1. Plot Accuracy/Loss Curves
    plt.figure(figsize=(12, 4))
    
    plt.subplot(1, 2, 1)
    plt.plot(history.history['accuracy'], label='train_acc')
    plt.plot(history.history['val_accuracy'], label='val_acc')
    plt.title('Accuracy Curve')
    plt.legend()
    
    plt.subplot(1, 2, 2)
    plt.plot(history.history['loss'], label='train_loss')
    plt.plot(history.history['val_loss'], label='val_loss')
    plt.title('Loss Curve')
    plt.legend()
    
    plt.savefig("learning_curves.png")
    mlflow.log_artifact("learning_curves.png")
    plt.close()

    # 2. Confusion Matrix
    y_true = []
    y_pred = []
    for x, y in val_ds:
        preds = model.predict(x, verbose=0)
        y_true.extend(y.numpy())
        y_pred.extend((preds > 0.5).astype(int).flatten())
        
    cm = confusion_matrix(y_true, y_pred)
    plt.figure(figsize=(6, 5))
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', xticklabels=['Abnormal', 'Normal'], yticklabels=['Abnormal', 'Normal'])
    plt.ylabel('Actual')
    plt.xlabel('Predicted')
    plt.title('Confusion Matrix')
    plt.savefig("confusion_matrix.png")
    mlflow.log_artifact("confusion_matrix.png")
    plt.close()
    
    print("Artifacts logged to MLflow successfully.")

def train():
    """Main training loop."""
    print("Starting Training Pipeline with MLflow...")
    
    train_ds, val_ds = load_data()
    model = build_model()
    
    with mlflow.start_run(run_name=f"Training_{int(time.time())}"):
        # Train the model
        history = model.fit(
            train_ds,
            validation_data=val_ds,
            epochs=EPOCHS
        )
        
        # Log final high-level metrics
        final_val_acc = history.history['val_accuracy'][-1]
        mlflow.log_param("epochs", EPOCHS)
        mlflow.log_param("batch_size", BATCH_SIZE)
        
        # Generate and log visual artifacts
        plot_and_log_artifacts(history, model, val_ds)
        
        # Save and log the model file
        model.save("pcos_ultrasound_v2.h5")
        mlflow.keras.log_model(model, "final_model")
        print("Training complete and logged.")

if __name__ == "__main__":
    train()
