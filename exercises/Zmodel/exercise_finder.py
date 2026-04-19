import os
import json
import difflib
import webbrowser
import tempfile

def load_exercises(root_dir):
    """
    Scans the directory for JSON files and loads exercise data.
    Returns a dictionary where keys are exercise names (from JSON) and values are the file paths.
    """
    exercises = {}
    print(f"Scanning {root_dir} for exercises...")
    # Walk through all directories to find JSONs
    for root, dirs, files in os.walk(root_dir):
        for filename in files:
            if filename.endswith(".json"):
                filepath = os.path.join(root, filename)
                try:
                    # Enforce UTF-8 encoding
                    with open(filepath, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        if 'name' in data:
                            exercises[data['name']] = filepath
                except Exception as e:
                    print(f"Error loading {filename}: {e}")
    return exercises

def normalize(s):
    return s.lower().replace("-", " ").replace("_", " ").replace("/", " ")

def find_exercise(user_input, exercises):
    """
    Finds the best match for the user input in the list of exercise names.
    Prioritizes case-insensitive substring matches, then fuzzy matches.
    """
    user_input_norm = normalize(user_input)
    exercise_names = list(exercises.keys())
    
    # 1. Exact match (case insensitive)
    # Check original names first
    for name in exercise_names:
        if name.lower() == user_input.lower():
            return name
            
    # 2. Substring match on normalized names
    matches = []
    for name in exercise_names:
        name_norm = normalize(name)
        if user_input_norm in name_norm:
            matches.append(name)
    
    if matches:
        # Return the shortest match to avoid matching longer strings too eagerly
        matches.sort(key=len)
        return matches[0]

    # 3. Fuzzy match
    # Try fuzzy match on normalized names first? No, difflib works okay usually.
    # checking on original names
    matches = difflib.get_close_matches(user_input, exercise_names, n=1, cutoff=0.4)
    if matches:
        return matches[0]
    return None

def display_exercise(exercise_name, filepath):
    """
    Reads the exercise details and displays them.
    Generates a temporary HTML file to show images and text.
    """
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        print(f"Error reading exercise file: {e}")
        return

    instructions = data.get('instructions', [])
    images = data.get('images', [])
    
    # Absolute path to the directory containing the images
    # The images in JSON are relative like "3_4_Sit-Up/0.jpg"
    # We need to make sure the HTML can find them. 
    # Since we are creating a temp file, we should use absolute paths for images.
    base_dir = os.path.dirname(filepath)
    
    html_content = f"""
    <html>
    <head>
        <title>{exercise_name}</title>
        <style>
            body {{ font-family: sans-serif; padding: 20px; }}
            h1 {{ color: #333; }}
            .images {{ display: flex; gap: 10px; flex-wrap: wrap; }}
            .images img {{ max-width: 400px; height: auto; border: 1px solid #ddd; }}
            .instructions {{ margin-top: 20px; }}
            ul {{ line-height: 1.6; }}
            .path {{ font-size: 0.8em; color: gray; }}
        </style>
    </head>
    <body>
        <h1>{exercise_name}</h1>
        <div class="images">
    """
    
    for img_rel_path in images:
        img_abs_path = os.path.join(base_dir, img_rel_path).replace("\\", "/")
        # For local files in browser, we might need file:/// protocol if not serving
        html_content += f'<img src="file:///{img_abs_path}" alt="{exercise_name}">'

    html_content += """
        </div>
        <div class="instructions">
            <h2>Instructions</h2>
            <ul>
    """
    
    for step in instructions:
        html_content += f"<li>{step}</li>"
        
    html_content += f"""
            </ul>
        </div>
        <p class="path">Source: {filepath}</p>
    </body>
    </html>
    """
    
    with tempfile.NamedTemporaryFile('w', delete=False, suffix='.html', encoding='utf-8') as tmp:
        tmp.write(html_content)
        temp_path = tmp.name
        
    print(f"Opening exercise details for: {exercise_name}")
    webbrowser.open('file://' + temp_path)

def main():
    root_dir = os.path.dirname(os.path.abspath(__file__))
    print("Loading exercises...")
    exercises = load_exercises(root_dir)
    print(f"Loaded {len(exercises)} exercises.")
    
    import sys
    if len(sys.argv) > 1:
        # Command line mode
        user_input = " ".join(sys.argv[1:])
        match = find_exercise(user_input, exercises)
        if match:
            print(f"Found match: {match}")
            display_exercise(match, exercises[match])
        else:
            print(f"No matching exercise found for '{user_input}'")
        return

    # Interactive mode
    print("Enter exercise name to search (or 'q' to quit):")
    while True:
        try:
            user_input = input("> ").strip()
        except EOFError:
            break
            
        if user_input.lower() == 'q':
            break
        
        if not user_input:
            continue
            
        match = find_exercise(user_input, exercises)
        
        if match:
            print(f"Found match: {match}")
            display_exercise(match, exercises[match])
        else:
            print("No matching exercise found. Try again.")

if __name__ == "__main__":
    main()
