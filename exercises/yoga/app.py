from flask import Flask, render_template, request, send_from_directory, abort
from flask_cors import CORS
import os
import threading
from exercise_finder import load_exercises, find_exercise

app = Flask(__name__)
CORS(app)

# Configuration
EXERCISES_DIR = os.path.dirname(os.path.abspath(__file__))
exercises = {}
loading_complete = False

def background_load():
    global exercises, loading_complete
    try:
        print(f"Background loading yoga exercises from {EXERCISES_DIR}...")
        exercises = load_exercises(EXERCISES_DIR)
        print(f"Loaded {len(exercises)} yoga exercises.")
        loading_complete = True
    except Exception as e:
        print(f"Error in yoga background load: {e}")

# Start background loading
threading.Thread(target=background_load, daemon=True).start()

@app.route('/health')
def health_check():
    return {
        "status": "healthy" if loading_complete else "loading",
        "service": "yoga_ai",
        "count": len(exercises)
    }, 200

@app.route('/', methods=['GET', 'POST'])
def index():
    match = None
    exercise_data = None
    search_query = ""
    error = None

    if request.method == 'POST':
        search_query = request.form.get('exercise_name', '').strip()
        if search_query:
            match_name = find_exercise(search_query, exercises)
            if match_name:
                match = match_name
                try:
                    import json
                    files_path = exercises[match_name]
                    with open(files_path, 'r', encoding='utf-8') as f:
                        exercise_data = json.load(f)
                    
                    # Add directory path to images so we can serve them
                    # The images in JSON are relative like "3_4_Sit-Up/0.jpg"
                    # We will serve them via a specific route
                except Exception as e:
                    error = f"Error loading exercise data: {e}"
            else:
                error = f"No matching exercise found for '{search_query}'"

    return render_template('index.html', match=match, exercise=exercise_data, query=search_query, error=error)

@app.route('/images/<path:filename>')
def serve_image(filename):
    # Security check: prevent directory traversal
    if '..' in filename or filename.startswith('/'):
        abort(404)
    return send_from_directory(EXERCISES_DIR, filename)

@app.route('/api/exercise', methods=['GET'])
def api_get_exercise():
    search_query = request.args.get('name', '').strip()
    if not search_query:
        return {"error": "No exercise name provided"}, 400
    
    match_name = find_exercise(search_query, exercises)
    if not match_name:
        return {"error": f"No matching exercise found for '{search_query}'"}, 404

    try:
        import json
        import os
        import random
        import urllib.parse
        
        files_path = exercises[match_name]
        with open(files_path, 'r', encoding='utf-8') as f:
            exercise_data = json.load(f)
        
        base_url = request.host_url
        image_urls = []
        
        exercise_name = exercise_data.get('name', match_name)
        folder_path = os.path.join(EXERCISES_DIR, exercise_name)
        
        if os.path.isdir(folder_path):
            valid_exts = {'.png', '.jpg', '.jpeg', '.gif', '.webp'}
            all_images = [f for f in os.listdir(folder_path) if os.path.splitext(f)[1].lower() in valid_exts]
            
            if all_images:
                num_to_pick = min(2, len(all_images))
                selected_images = random.sample(all_images, num_to_pick)
                
                for img in selected_images:
                    encoded_path = urllib.parse.quote(f"{exercise_name}/{img}")
                    full_url = f"{base_url}images/{encoded_path}"
                    image_urls.append(full_url)
            
        response = {
            "name": exercise_name,
            "instructions": exercise_data.get('instructions', []),
            "images": image_urls,
            "category": exercise_data.get('category', 'unknown'),
            "level": exercise_data.get('level', 'unknown'),
            "primaryMuscles": exercise_data.get('primaryMuscles', [])
        }
        return response
        
    except Exception as e:
        return {"error": f"Error loading exercise data: {str(e)}"}, 500

@app.route('/api/exercises/list', methods=['GET'])
def api_list_exercises():
    try:
        # Return sorted list of exercise names
        exercise_names = sorted(exercises.keys())
        return {"exercises": exercise_names}
    except Exception as e:
        return {"error": f"Error listing exercises: {str(e)}"}, 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5002, debug=False)
