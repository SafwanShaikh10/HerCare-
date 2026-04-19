<<<<<<< HEAD
# HerCare+: Advanced AI Health Platform for PCOS Management

HerCare+ is a modular microservice-based platform designed to assist in PCOS diagnosis and wellness management through state-of-the-art AI. The platform provides Ultrasound analysis, Lab report scanning, Exercise assistance, and Yoga guidance in a unified secure dashboard.

## 🏗️ Architecture

The system consists of 5 specialized services working together:

1.  **Gateway (Node.js/Express)**: Handles authentication, secure file vaulting (AES-256-GCM), and dashboard orchestration.
2.  **Exercise Engine (Flask)**: Serves a database of 800+ exercises with multi-frame image sequences.
3.  **Lab Scanner (Flask/OCR)**: Uses PaddleOCR to extract and interpret medical lab results.
4.  **Yoga AI (Flask)**: Provides specialized yoga guidance and pose estimation.
5.  **Ultrasound API (Flask/TensorFlow)**: Performs automated detection of polycystic patterns using MobileNetV2.

## 🚀 Quick Start (Local Development)

### Prerequisites
- Node.js v20+
- Python 3.11+
- [Optional] Docker Desktop

### Manual Launch
1.  Initialize all 5 services:
    ```bash
    # Terminal 1: Gateway
    cd exercises/PCOS && npm install && node server.js
    
    # Terminal 2: AI Engine
    cd exercises/Zmodel && python app.py
    # ...Repeat for lab_scanner, yoga, and Ultrasoundmodelfinal
    ```

## 🐳 Deployment (Docker)

Deploy the entire stack with a single command:
```bash
docker-compose up --build
```

## 🔐 Security & Secrets
1.  Copy `.env.example` to `.env`.
2.  Fill in your `GROQ_API_KEY` and Google OAuth credentials.
3.  **DO NOT** commit your `.env` file to GitHub (protected by master `.gitignore`).

## 📊 Monitoring
Experiment tracking and AI telemetry are handled by **MLflow**.
- Access the dashboard at the configured monitoring path.
- View confidence scores, response times, and prediction artifacts.

## 📄 License
This project is for academic/research purposes. 
=======
# HeCare-
>>>>>>> d7d1277a82243e1fd853b169211e67bddbaf7698
