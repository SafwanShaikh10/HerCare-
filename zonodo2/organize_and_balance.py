import pandas as pd
import os
import shutil
import random

# Configuration
csv_file_path = 'class label.csv'
source_images_dir = 'images'
base_dir = '.'  # Current directory

# Class names mapping from CSV content
# Columns: imagePath, Class label (normal/abnormal), Class label (PCOS visible/not)
# Use the second column for classification: 'Appears normal ' vs 'Appears abnormal '
# Note: The CSV has trailing spaces in labels based on view_file output.

class_mapping = {
    'Appears normal ': 'Appears_normal',
    'Appears abnormal ': 'Appears_abnormal'
}

def organize_and_balance():
    print("Reading CSV file...")
    try:
        df = pd.read_csv(csv_file_path)
    except FileNotFoundError:
        print(f"Error: CSV file '{csv_file_path}' not found.")
        return

    # Clean column names and values just in case, though we observed trailing spaces
    # The first column is imagePath, second is the label we want
    label_col_index = 1
    image_col_index = 0
    
    # Create directories
    for folder_name in class_mapping.values():
        dir_path = os.path.join(base_dir, folder_name)
        if not os.path.exists(dir_path):
            os.makedirs(dir_path)
            print(f"Created directory: {dir_path}")

    # Move images
    print("Moving images to labeled folders...")
    moved_count = 0
    missing_count = 0
    
    # We need to track which files are in which class for balancing later
    images_by_class = {name: [] for name in class_mapping.values()}

    for index, row in df.iterrows():
        image_name = row.iloc[image_col_index]
        original_label = row.iloc[label_col_index]
        
        # Handle potential whitespace issues strictly as observed or loosely?
        # Observed: "Appears normal ", "Appears abnormal "
        # Let's strip to be safe for matching keys, assuming calling code handles it?
        # Actually, let's just use the key directly or strip.
        # The keys in class_mapping have the space.
        
        target_folder = class_mapping.get(original_label)
        
        if not target_folder:
            # Try stripping
            target_folder = class_mapping.get(original_label.strip() + ' ') # Restore space?
            # Or just check if 'normal' in label
            if 'normal' in original_label.lower() and 'abnormal' not in original_label.lower():
                 target_folder = 'Appears_normal'
            elif 'abnormal' in original_label.lower():
                 target_folder = 'Appears_abnormal'
            else:
                print(f"Warning: Unknown label '{original_label}' for image {image_name}")
                continue

        source_path = os.path.join(source_images_dir, image_name)
        destination_path = os.path.join(base_dir, target_folder, image_name)

        if os.path.exists(source_path):
            shutil.move(source_path, destination_path)
            images_by_class[target_folder].append(destination_path)
            moved_count += 1
        else:
            # Check if already moved?
            if os.path.exists(destination_path):
                images_by_class[target_folder].append(destination_path)
                # print(f"Image {image_name} already in {target_folder}")
            else:
                # print(f"Warning: Image {source_path} not found.")
                missing_count += 1

    print(f"Moved {moved_count} images. Missing/Already Moved: {missing_count}")

    # Balance Dataset
    print("\nChecking for class balance...")
    counts = {k: len(v) for k, v in images_by_class.items()}
    print(f"Current counts: {counts}")

    if not counts:
        print("No images found/moved. Exiting.")
        return

    min_class = min(counts, key=counts.get)
    max_class = max(counts, key=counts.get)
    min_count = counts[min_class]
    max_count = counts[max_class]

    if min_count == max_count:
        print("Dataset is already balanced.")
        return

    print(f"Balancing dataset: Undersampling '{max_class}' to match '{min_class}' ({min_count} images)...")
    
    # Randomly select images to delete from the majority class
    images_to_delete_count = max_count - min_count
    images_in_max_class = images_by_class[max_class]
    
    # Shuffle and pick the ones to remove
    random.shuffle(images_in_max_class)
    files_to_remove = images_in_max_class[:images_to_delete_count]

    removed_count = 0
    for file_path in files_to_remove:
        try:
            os.remove(file_path)
            removed_count += 1
        except OSError as e:
            print(f"Error removing {file_path}: {e}")

    print(f"Removed {removed_count} images from '{max_class}'.")
    print(f"Final counts: {{'{min_class}': {min_count}, '{max_class}': {len(images_in_max_class) - removed_count}}}")
    
    # Cleanup source directory if empty
    if not os.listdir(source_images_dir):
        os.rmdir(source_images_dir)
        print(f"Removed empty source directory: {source_images_dir}")
    else:
         print(f"Source directory '{source_images_dir}' is not empty.")


if __name__ == "__main__":
    organize_and_balance()
