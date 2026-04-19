import warnings, logging
warnings.filterwarnings('ignore')
logging.disable(logging.WARNING)

from extractor import extract_text, match_parameter, extract_value, preprocess_image

image_path = r"C:\Users\premm\OneDrive\Desktop\minpro\uploads\Screenshot_2026-03-17_140011.png"
image = preprocess_image(image_path)
lines = extract_text(image)

with open(r"C:\Users\premm\OneDrive\Desktop\minpro\lines_dump.txt", "w", encoding="utf-8") as f:
    for i, line in enumerate(lines):
        param = match_parameter(line)
        val = extract_value(line)
        f.write(f"[{i:03d}] param={str(param):15s} val={str(val):10s}  >> {line}\n")

print("Done. See lines_dump.txt")
