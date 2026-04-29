# HerCare+: Personalized PCOS Companion

HerCare+ is an AI-driven health management application designed for PCOS. It combines health tracking, AI-powered document analysis, and lifestyle recommendations.

**Project Status**: Under development (70% work completed).

## Key Features

- **AI Health Analysis**: Upload test results (ultrasounds, blood work) for AI-driven marker extraction and simplified explanations.
- **Exercise & Yoga Finder**: Library of PCOS-specific exercises and yoga poses with visual guides and instructions.
- **Secure Vault**: Secure medical document storage with Google Drive integration.
- **Smart Meal Planner**: PCOS-friendly recipe generation based on available ingredients.
- **Symptom Tracking**: Daily symptom logging via voice or text with health alerts.
- **AI Chatbot**: Personalized PCOS-related query handling using AI.

## Screenshots

<p align="center">
  <img src="image.png" width="45%" />
  <img src="image2.png" width="45%" />
</p>

## Setup and Installation

### Prerequisites
- Python 3.8+
- Node.js
- Google Cloud Console Project (for Drive API integration)

### Installation
1. Clone the repository:
   ```bash
   git clone https://github.com/SafwanShaikh10/HerCare-.git
   cd HerCare-
   ```

2. Install backend dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Configure the `.env` file based on `.env.example`.

4. Run the application:
   ```bash
   python app.py
   ```

## Technology Stack
- Backend: Python (Flask/FastAPI), Node.js (Express)
- Frontend: HTML5, CSS3, JavaScript
- AI/ML: Custom models for ultrasound and lab report analysis
- Integration: Google Drive API for secure storage
