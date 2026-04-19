# HerCare+ Manual Deployment Guide

This guide provides a step-by-step checklist to taking your project from this local folder to a live GitHub repository and a production server.

## Phase 1: GitHub Upload
1.  **Initialize Git** (if not already):
    ```bash
    git init
    ```
2.  **Verify .gitignore**:
    Ensure `users.json` and `.env` are NOT tracked.
    ```bash
    git status
    ```
3.  **Add & Commit**:
    ```bash
    git add .
    git commit -m "feat: professional microservice architecture and deployment manifests"
    ```
4.  **Push to GitHub**:
    Create a private repo on GitHub and follow the instructions to `git push`.

## Phase 2: Production Server Setup
1.  **Connect to your VPS** (SSH).
2.  **Install Docker & Docker Compose**.
3.  **Clone your repo**:
    ```bash
    git clone <your-repo-url>
    cd HerCarePlus
    ```

## Phase 3: Configuration
1.  **Create Production .env**:
    ```bash
    cp .env.example .env
    ```
2.  **Edit .env**:
    Fill in your production Groq Keys, SMTP credentials, and Google OAuth IDs.

## Phase 4: Launch
1.  **Start the whole system**:
    ```bash
    docker-compose up -d --build
    ```
2.  **Verify**:
    Open `http://your-server-ip:3000` in your browser.

## Phase 5: Monitoring
- To view logs: `docker-compose logs -f`
- To track AI metrics: Check the `mlflow` dashboard configured in the `/monitoring` volume.

> [!CAUTION]
> **Production Security**: Before going live, ensure your VPS firewall (UFW) only allows traffic on Port 3000 (HTTPS recommended via Nginx reverse proxy).
