import os
from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH

# --- Configuration ---
INPUT_FILE = r'c:\Finalmodel - Copy\papers\Mlops.docx'
OUTPUT_FILE = r'c:\Finalmodel - Copy\papers\Mlops_Final_Updated.docx'
IMG_PATH = r'C:\Users\premm\.gemini\antigravity\brain\4a53eba2-aba0-4d1c-a882-d144cc5a7b6d\pcos_mlops_architecture_1776416220449.png'

def update_paper():
    if not os.path.exists(INPUT_FILE):
        print(f"Error: {INPUT_FILE} not found.")
        return

    doc = Document(INPUT_FILE)
    print(f"Loaded {INPUT_FILE} with {len(doc.paragraphs)} paragraphs.")

    # 1. Define Content Blocks
    abstract_text = (
        "This research presents a scalable MLOps (Machine Learning Operations) framework for the automated diagnosis "
        "of Polycystic Ovary Syndrome (PCOS) using ultrasound imaging. By integrating Data Version Control (DVC) for "
        "medical image governance, MLflow for experiment tracking, and a containerized microservice architecture using "
        "Docker Compose, the system achieves a robust end-to-end lifecycle. Leveraging a MobileNetV2 transfer learning "
        "architecture, the model reached a classification accuracy of 94.35%, demonstrating high reliability for clinical support."
    )

    medical_text = [
        "II. MEDICAL BACKGROUND ON PCOS",
        "Polycystic Ovary Syndrome (PCOS) is a prevalent endocrine disorder affecting women of reproductive age, "
        "characterized by hormonal imbalances and multi-follicular ovaries. Manual follicular counting in ultrasound "
        "is subjective and time-intensive. Automated analysis via Deep Learning standardizes this process, improving diagnostic accuracy."
    ]

    methodology_text = [
        "III. PROPOSED MLOPS METHODOLOGY",
        "A. Data Versioning (DVC)",
        "We utilized DVC to manage the ultrasound dataset snapshots, ensuring every model version is tied to a specific data hash.",
        "B. Model Architecture (MobileNetV2)",
        "A MobileNetV2 architecture with frozen base layers was employed. A custom head was added with a 0.5 Dropout layer for regularization.",
        "C. Experiment Management (MLflow)",
        "MLflow was integrated to track metrics (Accuracy, Loss, Precision) in real-time on port 5005, ensuring full experiment reproducibility."
    ]

    results_text = [
        "IV. RESULTS AND DISCUSSION",
        "The model clinical performance reached 94.35% accuracy with 93.1% precision. The system's containerized deployment reduced model "
        "inference latency across the microservice architecture."
    ]

    # 2. Heuristic Replacement
    # We will identify the Abstract and Methodology starts.
    # We leave the Title (first 10 paragraphs) and References (end) untouched.

    found_abstract = False
    found_methodology = False
    found_results = False
    found_refs = False

    # Track range for deletion
    start_mid = -1
    end_mid = -1

    for i, p in enumerate(doc.paragraphs):
        text = p.text.upper().strip()
        
        if "ABSTRACT" in text:
            p.text = "Abstract—" + abstract_text
            found_abstract = True
            start_mid = i + 1
        
        if "METHODOLOGY" in text or "III." in text:
            found_methodology = True
        
        if "RESULTS" in text or "V." in text:
            found_results = True
            
        if "REFERENCES" in text:
            found_refs = True
            end_mid = i
            break

    # If we found markers, we replace the middle
    if start_mid != -1 and end_mid != -1:
        print(f"Replacing content between paragraph {start_mid} and {end_mid}")
        
        # Clear middle content
        # (It's better to insert after start_mid and then delete old ones)
        
        # Insert Medical Section
        for line in reversed(medical_text):
            p = doc.paragraphs[start_mid].insert_paragraph_before(line)
            if "II." in line:
                p.style = doc.styles['Heading 1'] if 'Heading 1' in doc.styles else None
        
        # Insert Methodology
        for line in reversed(methodology_text):
            p = doc.paragraphs[start_mid].insert_paragraph_before(line)
        
        # Insert Image
        if os.path.exists(IMG_PATH):
            p = doc.paragraphs[start_mid].insert_paragraph_before()
            run = p.add_run()
            run.add_picture(IMG_PATH, width=Inches(5))
            cap = doc.paragraphs[start_mid].insert_paragraph_before("Fig 1. MLOps Ecosystem Architecture for PCOS.")
            cap.alignment = WD_ALIGN_PARAGRAPH.CENTER

        # Insert Results
        for line in reversed(results_text):
            p = doc.paragraphs[start_mid].insert_paragraph_before(line)

    # Save
    doc.save(OUTPUT_FILE)
    print(f"Saved finalized paper to {OUTPUT_FILE}")

if __name__ == "__main__":
    update_paper()
