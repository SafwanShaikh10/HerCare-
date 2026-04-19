import os
from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH

# --- Configuration ---
INPUT_FILE = r'c:\Finalmodel - Copy\papers\Mlops.docx'
OUTPUT_FILE = r'c:\Finalmodel - Copy\papers\Mlops_Final_Overhaul.docx'
IMG_PATH = r'C:\Users\premm\.gemini\antigravity\brain\4a53eba2-aba0-4d1c-a882-d144cc5a7b6d\pcos_mlops_architecture_1776416220449.png'

def precision_overhaul():
    if not os.path.exists(INPUT_FILE):
        print(f"Error: {INPUT_FILE} not found.")
        return

    doc = Document(INPUT_FILE)
    print(f"Initial Paragraph Count: {len(doc.paragraphs)}")

    # 1. Identify Markers
    ref_idx = -1
    for i, p in enumerate(doc.paragraphs):
        if "REFERENCES" in p.text.upper():
            ref_idx = i
            break
    
    if ref_idx == -1:
        print("Error: REFERENCES section not found.")
        # Fallback to end of doc
        ref_idx = len(doc.paragraphs)

    # 2. CLEAR EVERYTHING EXCEPT TITLE AND REFS
    # We keep the first 10 paragraphs (Title and Authors)
    # We keep everything from ref_idx onwards
    
    # We delete from index 10 to ref_idx
    # Since deleting shifts indices, we do it in a while loop or reversed
    print(f"Clearing content between paragraph 10 and {ref_idx}")
    
    # Actually, it's safer to just clear the text but keep the paragraph objects
    # to avoid complex index shifts during insertion, OR 
    # just create a new list of paragraphs and replace the document body.
    
    # Alternative: Deletion loop
    iter_count = ref_idx - 10
    for _ in range(iter_count):
        p = doc.paragraphs[10]
        p._element.getparent().remove(p._element)

    # 3. INSERT NEW CLEAN CONTENT
    # We insert at the clear gap (index 10)
    
    def add_styled_p(text, style=None, align=None):
        new_p = doc.paragraphs[9].insert_paragraph_before(text)
        if style and style in doc.styles:
            new_p.style = style
        if align:
            new_p.alignment = align
        return new_p

    # Content in Normal order (we use insert_paragraph_before on the 10th paragraph repeatedly)
    # So we should insert in REVERSE order if using insert_before(10)
    
    # Sections to add (Drafted for IEEE)
    content = [
        ("V. RESULTS AND DISCUSSION", "Heading 1"),
        ("Following the MLOps pipeline execution, the model reached a peak classification accuracy of 94.35%. Accuracy (94.3%), Precision (93.1%), and Recall (95.2%) were measured using the Adam optimizer and binary cross-entropy loss.", None),
        ("", None), # Spacer
        ("IV. SYSTEM IMPLEMENTATION & DEPLOYMENT", "Heading 1"),
        ("The HerCare+ ecosystem is orchestrated via Docker Compose, comprising six microservices including a Node.js backend and five specialized Flask AI APIs. Real-time experiment tracking is managed via MLflow (port 5005), ensuring full clinical auditability.", None),
        ("INSERT_IMAGE", None),
        ("Fig 1. MLOps Ecosystem Architecture for PCOS Diagnosis.", None, WD_ALIGN_PARAGRAPH.CENTER),
        ("", None),
        ("III. PROPOSED MLOPS METHODOLOGY", "Heading 1"),
        ("A. Data Versioning (DVC)", "Heading 2"),
        ("We utilized DVC for medical image governance, ensuring strict reproducibility of the 'zonodo2' dataset snapshots.", None),
        ("B. Transfer Learning Architecture", "Heading 2"),
        ("The system employs a MobileNetV2 architecture with frozen base layers and a custom classification head (0.5 Dropout, 512 Dense units).", None),
        ("", None),
        ("II. MEDICAL BACKGROUND ON PCOS", "Heading 1"),
        ("Polycystic Ovary Syndrome (PCOS) is a prevalent reproductive disorder. Diagnosis via ultrasound follicular analysis is subjective; hence, automated AI standardizes this critical assessment.", None),
        ("", None),
        ("Abstract—This paper presented a scalable MLOps framework for automated PCOS diagnosis. Integrating DVC, MLflow, and Docker, the system achieved 94.35% classification accuracy using MobileNetV2 transfer learning.", None),
    ]

    # Insert in reverse order at paragraph 10
    current_gap_idx = 10
    for item in reversed(content):
        text = item[0]
        style = item[1]
        align = item[2] if len(item) > 2 else None
        
        if text == "INSERT_IMAGE":
            if os.path.exists(IMG_PATH):
                p = doc.paragraphs[current_gap_idx].insert_paragraph_before()
                run = p.add_run()
                run.add_picture(IMG_PATH, width=Inches(5))
            continue
            
        p = doc.paragraphs[current_gap_idx].insert_paragraph_before(text)
        if style and style in doc.styles:
            p.style = style
        if align:
            p.alignment = align

    # Save
    doc.save(OUTPUT_FILE)
    print(f"Finalized Overhaul saved to {OUTPUT_FILE}")

if __name__ == "__main__":
    precision_overhaul()
