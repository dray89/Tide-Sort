import os
import shutil
from typing import Dict, List, Tuple, Optional
from pathlib import Path

DEFAULT = "Uncategorized"

def file_types() -> Dict[str, List[str]]:
    """Return mapping of folder names to file extensions.

    Returns:
        Dictionary mapping category names to lists of file extensions
    """
    return {
        'Images': ['.jpg', '.jpeg', '.png', '.gif', '.heic', '.bmp', '.svg', '.webp'],
        'PDF': ['.pdf'],
        'WordProcessing': ['.docx', '.doc', '.odt', '.pages'],
        'Presentations': ['.pptx', '.ppt', '.odp', '.key'],
        'Spreadsheets': ['.xlsx', '.xls', '.csv', '.ods', '.numbers'],
        'Text': ['.txt', '.md', '.rtf'],
        'Archives': ['.zip', '.rar', '.7z', '.tar.gz', '.tar', '.gz'],
        'Code': ['.py', '.js', '.css', '.java', '.json', '.xml', '.cpp', '.c', '.h'],
        'Web Pages': ['.html', '.htm'],
        'Videos': ['.mp4', '.avi', '.mov', '.mkv', '.flv', '.wmv', '.webm'],
        'Audio': ['.mp3', '.wav', '.flac', '.aac', '.ogg', '.m4a'],
        'Install': ['.exe', '.vsix', '.msi', '.whl', '.cat', '.inf', '.sys', '.dat', '.dmg', '.pkg'],
        'Calendar': ['.ics'],
        'Executable': ['.ps1', '.bat', '.sh', '.cmd'],
        'Fonts': ['.ttf', '.otf', '.woff', '.woff2']
    }

def check_path(path: str) -> Tuple[bool, str, Optional[str]]:
    """Validate and expand directory path.

    Args:
        path: Directory path to validate

    Returns:
        Tuple of (success: bool, absolute_path: str, error_message: Optional[str])
    """
    try:
        expanded_path = os.path.abspath(os.path.expanduser(path))

        if not os.path.exists(expanded_path):
            return False, expanded_path, f"Path does not exist: {expanded_path}"

        if not os.path.isdir(expanded_path):
            return False, expanded_path, f"Path is not a directory: {expanded_path}"

        # Check if we have read and write permissions
        if not os.access(expanded_path, os.R_OK | os.W_OK):
            return False, expanded_path, f"Insufficient permissions for: {expanded_path}"

        return True, expanded_path, None

    except Exception as e:
        return False, "", f"Error validating path: {str(e)}"

def preview_organization(directory: str) -> Dict[str, List[str]]:
    """Preview which files will be organized into which folders.

    Args:
        directory: Directory to preview

    Returns:
        Dictionary mapping folder names to lists of filenames
    """
    FILE_TYPES = file_types()
    preview = {}

    try:
        for filename in os.listdir(directory):
            file_path = os.path.join(directory, filename)

            # Skip directories
            if os.path.isdir(file_path):
                continue

            # Find matching category
            categorized = False
            for folder_name, extensions in FILE_TYPES.items():
                if any(filename.lower().endswith(ext) for ext in extensions):
                    if folder_name not in preview:
                        preview[folder_name] = []
                    preview[folder_name].append(filename)
                    categorized = True
                    break

            if not categorized:
                # Use extension without period as folder name
                ext = os.path.splitext(filename)[1]
                if ext:
                    # Remove the period and capitalize
                    folder_name = ext[1:].upper() if ext[1:] else DEFAULT
                else:
                    folder_name = DEFAULT

                if folder_name not in preview:
                    preview[folder_name] = []
                preview[folder_name].append(filename)

        return preview

    except Exception as e:
        return {'Error': [str(e)]}

def organize_directory(directory: str, ext_filter: Optional[str] = None,
                      target_folder: Optional[str] = None) -> Tuple[bool, Dict[str, any]]:
    """Organize files in directory into categorized folders.

    Args:
        directory: Directory to organize
        ext_filter: Optional file extension filter (e.g., '.pdf')
        target_folder: Optional target folder name (organizes into single folder)

    Returns:
        Tuple of (success: bool, results: Dict with stats and errors)
    """
    FILE_TYPES = file_types()
    results = {
        'files_moved': 0,
        'folders_created': [],
        'errors': [],
        'skipped': 0,
        'file_moves': []  # Track individual file moves
    }

    # Validate directory first
    valid, abs_path, error = check_path(directory)
    if not valid:
        return False, {'errors': [error], 'files_moved': 0, 'folders_created': [], 'skipped': 0, 'file_moves': []}

    directory = abs_path
    target_folder_path = None

    # Create target folder if specified
    if target_folder:
        target_folder_path = os.path.join(directory, target_folder)
        try:
            if not os.path.exists(target_folder_path):
                os.makedirs(target_folder_path)
                results['folders_created'].append(target_folder)
        except Exception as e:
            return False, {'errors': [f"Failed to create target folder: {str(e)}"],
                          'files_moved': 0, 'folders_created': [], 'skipped': 0, 'file_moves': []}

    # Organize files
    try:
        for filename in os.listdir(directory):
            file_path = os.path.join(directory, filename)

            # Skip directories
            if os.path.isdir(file_path):
                results['skipped'] += 1
                continue

            # Skip files that don't match extension filter
            if ext_filter and not filename.lower().endswith(ext_filter.lower()):
                results['skipped'] += 1
                continue

            # Find matching category and move file
            file_moved = False
            determined_folder = None

            # First check if file matches a predefined category
            for folder_name, extensions in FILE_TYPES.items():
                if any(filename.lower().endswith(ext) for ext in extensions):
                    determined_folder = folder_name
                    break

            # If no match, use extension as folder name
            if not determined_folder:
                ext = os.path.splitext(filename)[1]
                if ext:
                    # Remove the period and capitalize
                    determined_folder = ext[1:].upper() if ext[1:] else DEFAULT
                else:
                    determined_folder = DEFAULT

            # Move the file to determined folder
            try:
                # Determine target folder
                if target_folder:
                    dest_folder = target_folder_path
                else:
                    dest_folder = os.path.join(directory, determined_folder)

                # Create folder if needed
                if not os.path.exists(dest_folder):
                    os.makedirs(dest_folder)
                    if determined_folder not in results['folders_created']:
                        results['folders_created'].append(determined_folder)

                # Move file
                dest_path = os.path.join(dest_folder, filename)

                # Handle duplicate filenames
                if os.path.exists(dest_path):
                    base, ext = os.path.splitext(filename)
                    counter = 1
                    while os.path.exists(dest_path):
                        new_name = f"{base}_{counter}{ext}"
                        dest_path = os.path.join(dest_folder, new_name)
                        counter += 1

                shutil.move(file_path, dest_path)
                results['files_moved'] += 1
                file_moved = True

                # Track individual file move
                ext = os.path.splitext(filename)[1]
                results['file_moves'].append({
                    'filename': os.path.basename(dest_path),  # Use final filename (handles renames)
                    'origin_path': file_path,
                    'dest_path': dest_path,
                    'extension': ext if ext else DEFAULT
                })

            except Exception as e:
                results['errors'].append(f"Failed to move {filename}: {str(e)}")

        return True, results

    except Exception as e:
        results['errors'].append(f"Error during organization: {str(e)}")
        return False, results

