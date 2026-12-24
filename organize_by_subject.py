import spacy
import math
from collections import Counter
from docx import Document
import PyPDF2
import pdfplumber
from pathlib import Path
from clean_dir import file_types, check_path
# possibly split this module into multiple classes and more specifically have organize_by_subject and organize_by_ext share certain functions like file types and check paths. 
# perhaps even have an abstract class for organize_by_subject and organize_by_ext or pull helper functions out 
import os 
from pptx import Presentation
import re 
import openpyxl
import shutil
import keyword
from collections import defaultdict

# Reference: https://spacy.io/api/doc

FILE_TYPES = ['WordProcessing', 'Presentations', 'Spreadsheets', 'Text', 'PDF']

def is_valid_key(key: str) -> bool:
  # Must be a string, follow identifier rules (a-z, A-Z, 0-9, _),
  # not start with a number, and not be a reserved Python keyword (like 'class' or 'def')
  return isinstance(key, str) and key.isidentifier() and not keyword.iskeyword(key)

class organizeDocuments:
    def __init__(self, final_groups, folder_path):
        self.folder_path = folder_path
        self.final_groups = final_groups
        self.file_types = file_types()
        self.results = {
            'files_moved': 0,
            'folders_created': [],
            'errors': [],
            'skipped': 0,
            'file_moves': []  # Track individual file moves
        }
        result = self.organize_files()
        print("*************************DEBUG*********************\n", result)
        print("*************************DEBUG*********************\n", self.results)

    def define_folder_names(self):
        folder_names = list(self.final_groups.keys())
        return folder_names

    def organize_files(self):
        counter = 0
        valid, abs_path, error = check_path(self.folder_path)
        if not valid:
            return False, {'errors': [error], 'files_moved': 0, 'folders_created': [], 'skipped': 0, 'file_moves': []}
        
        directory = abs_path
        folder_names = self.define_folder_names()

        # Create target folder
        try:
            for folder in folder_names:
                original_file = folder
                folder_name = Path(folder).stem + "_grouped"

                dest_folder = os.path.join(directory, folder_name)
                if not os.path.exists(dest_folder):
                    os.makedirs(dest_folder)
                    print("CREATED FOLDER: ", dest_folder)

                    if folder_name not in self.results['folders_created']:
                        self.results['folders_created'].append(folder_name)
                        print("ADDED FOLDER TO RESULTS: ", folder_name)

                original_file_path = os.path.join(directory, original_file)

                if os.path.exists(original_file_path):
                    try:
                        shutil.move(original_file_path, dest_folder)
                        self.results['files_moved'] += 1
                    except Exception as e:
                        self.results['errors'].append(f"Failed to move {original_file}: {str(e)}")
                        print(f"Failed to move {original_file}: {str(e)}")
                else:
                    self.results['errors'].append(f"File not found: {original_file}")
                    print(f"File not found: {original_file}")

                for filename in self.final_groups[folder]:

                    file_path = os.path.join(directory, filename)
                
                    print(f"Processing Filename: {filename}")

                    if not os.path.exists(file_path):
                        self.results['errors'].append(f"File not found: {filename}")
                        print(f"File not found: {filename}")
                        continue

                    dest_path = os.path.join(dest_folder, filename)
                    print("DESTINATION PATH: ", dest_path)
                    # Track individual file move
                    ext = os.path.splitext(filename)[1]
                
                    # Move the file to determined folder
                    try:

                        # Handle duplicate filenames
                        if os.path.exists(dest_path):
                            base, ext = os.path.splitext(filename)
                            counter = 1
                            while os.path.exists(dest_path):
                                new_name = f"{base}_{counter}{ext}"
                                dest_path = os.path.join(dest_folder, new_name)
                                counter += 1
                            print("&&&&&&&&&&&&&&&&& DEBUG &&&&&&&&&&&&&&&&&& /n Found Duplicates:", counter)
                        
                        shutil.move(file_path, dest_path)
                        self.results['file_moves'].append({
                        'filename': os.path.basename(dest_path),  # Use final filename (handles renames)
                        'origin_path': file_path,
                        'dest_path': dest_path,
                        'extension': ext if ext else "Unknown"
                    })
                        print("Moved file", filename)
                        self.results['files_moved'] += 1
                        print(self.results['files_moved'])

                    except Exception as e:
                        self.results['errors'].append(f"Failed to move {filename}: {str(e)}")
                        print(f"Failed to move {filename}: {str(e)}")

                
                
            return True, self.results

        except Exception as e:
            self.results['errors'].append(f"Error during organization: {str(e)}")
            print(f"Error during organization: {str(e)}")
            return False, self.results


class compareSubjects:
    def __init__(self, list_of_dicts_of_lists):
        self.lists = list_of_dicts_of_lists
        self.similarity_scores = {}
        self.groups = {}

        self.get_similarity_scores()
        self.similar = self.group_items()
        self.final_groups = self.condense_groups(self.similar)

    def get_similarity_scores(self):

        for i in range(len(self.lists)):
            for j in range(i + 1, len(self.lists)):
                
                dict_a = self.lists[i]
                dict_b = self.lists[j]

                key1, key2 = list(self.lists[i].keys())[0] , list(self.lists[j].keys())[0]
                
                # Calculate similarity
                c1, c2 = Counter(dict_a[key1]), Counter(dict_b[key2])
                
                intersection = sum((c1 & c2).values())

                union = sum((c1 | c2).values())
   
                similarity = (intersection / union) * 100
                
                if key1 not in self.similarity_scores:
                    self.similarity_scores[key1] = {key2: similarity}
                else: 
                    self.similarity_scores[key1][key2] = similarity

    def group_items(self):
        similar = {}
        for keys in self.similarity_scores:
            for keys2 in self.similarity_scores[keys]:
                if self.similarity_scores[keys][keys2] > 25:
                    if keys not in similar:
                        similar[keys] = []
                    similar[keys].append(keys2)
        return similar

    def condense_groups(self, similar):
        # for keyi, keyi + j until range of list of dicts finished, if keyi + j in keyi then move values of keyi + j into keyi and so forth until groups are condensed  

        if not similar:
            similar = {}
        
        for _ in range(len(similar)):
            keys_list = list(similar.keys())

            for i in range(len(keys_list)):
                for j in range(i+1, len(keys_list)):
                    keyi = keys_list[i]
                    keyj = keys_list[j]

                    if keyi not in similar or keyj not in similar:
                        continue

                    #if keyj appears in keyi's list, merge them without duplication
                    if keyj in similar[keyi]:
                        similar[keyi] = list(set(similar[keyi]) | set(similar[keyj]))
                        del similar[keyj]

        print("Condensed groups:", similar)
        return similar

class detectSubjects:
    def __init__(self, text):
        self.text = text
        self.subjects = []

        if self.text is None or self.text.strip() == "":
            self.doc = None
        else:
            self.doc = self.load_text()
            self.subjects = self.get_subjects()

    def get_subjects(self):
        named_entities = {ent.text.lower() for ent in self.doc.ents if ent.label_ in ("PERSON", "ORG", "GPE", "LOC")}

        common_nouns = {chunk.root.lemma_.lower() for chunk in self.doc.noun_chunks if chunk.root.pos_ == "NOUN" and not chunk.root.is_stop
                        and len(chunk.root.text) > 4  # Only meaningful-length nouns
                        and chunk.root.lemma_.isupper() == False}  # Exclude all-caps abbreviations

        subjects = named_entities | common_nouns
        return subjects


    def get_most_common_topics(self, num):
        return Counter(self.subjects).most_common(num)

    def load_text(self):
        nlp = spacy.load("en_core_web_md")
        doc = nlp(self.text)
        return doc


class openDocuments:
    def __init__(self, document_path):
        self.document_path = document_path 

    def open_document(self):
        file_type = detectDocumentType(Path(self.document_path).name).file_type
        if file_type == FILE_TYPES[0]:
            return self.open_word()
        elif file_type == FILE_TYPES[1]:
            return self.open_pptx()
        elif file_type == FILE_TYPES[4]:
            return self.open_pdf()
        elif file_type == FILE_TYPES[3]:
            return self.open_txt()
        elif file_type == FILE_TYPES[2]:
            return self.open_xlsx()
        else:
            pass

    def open_word(self):
        doc = Document(self.document_path)
        full_text = "\n".join([para.text for para in doc.paragraphs])
        return full_text

    def open_pdf(self):
        """Extract text from PDF with better word spacing."""
        
        full_text = []
        try:
            with open(self.document_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                for page_num, page in enumerate(pdf_reader.pages):
                    text = page.extract_text()
                    if text:
                        full_text.append(text)
        except Exception as e:
            # Fallback to pdfplumber if PyPDF2 fails
            with pdfplumber.open(self.document_path) as pdf:
                for page in pdf.pages:
                    text = page.extract_text()
                    if text:
                        full_text.append(text)
        
        return "\n".join(full_text)

    def open_txt(self):
        content = Path(self.document_path).read_text(encoding="utf-8")
        return content 
  
    def open_pptx(self):
        prs = Presentation(self.document_path)
        text_runs = []

        for slide_num, slide in enumerate(prs.slides, start=1):
            text_runs.append(f"--- Slide {slide_num} ---")
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text.strip():
                    text_runs.append(shape.text.strip())
                
        return "\n".join(text_runs)

    def open_xlsx(self):
      # Load workbook (data_only=True reads evaluated values instead of formulas)
      wb = openpyxl.load_workbook(self.document_path, data_only=True)
      words = []

      for sheet in wb.worksheets:
        for row in sheet.iter_rows(values_only=True):
          for cell in row:
            if cell is not None:
              # Convert cell to string and extract sequences of letters only
              cell_words = re.findall(r"[a-zA-Z]+", str(cell))
              words.extend(cell_words)

      return " ".join(words) + " " + Path(self.document_path).stem 


class detectDocumentType:
    def __init__(self, document_name):
        self.document_name = document_name
        self.file_types_ = file_types()
        self.detect_type()
        
    def detect_type(self):
        for file_name, extension in self.file_types_.items():
            if any(self.document_name.lower().endswith(ext) for ext in extension):
                file_type = file_name
                break
            else:
                file_type = "Unsupported"
        self.file_type = file_type

class openFolders:
    def __init__(self, folder_path):
        self.folder_path = folder_path
        check_path(self.folder_path)
        self.files = self.open_folder()
        self.remove_files()

    def open_folder(self):
        try:
            files = os.listdir(self.folder_path)
            files = [f for f in files if os.path.isfile(os.path.join(self.folder_path, f))]
            return files
        except Exception as e:
            return [f"Error opening folder: {str(e)}"]

    def remove_files(self):
        unsupported_files = []
        corrupted_files = []

        for each in self.files:
            
            if each == "Error opening folder":
                continue #Need to properly handle this case, maybe raise an exception or log it.

            self.detection_tool = detectDocumentType(each)

            if self.detection_tool.file_type not in FILE_TYPES:
                unsupported_files.append(each)
            else:
                file_path = os.path.join(self.folder_path, each)
                if not self._is_file_valid(file_path, self.detection_tool.file_type):
                    corrupted_files.append(each)

        self.files = [f for f in self.files if f not in unsupported_files and f not in corrupted_files]

    def _is_file_valid(self, file_path, file_type):
        """Validate that a file can be opened without errors."""
        try:
            if file_type == FILE_TYPES[0]:  # WordProcessing
                Document(file_path)
            elif file_type == FILE_TYPES[1]:  # Presentations
                Presentation(file_path)
            elif file_type == FILE_TYPES[4]:  # PDF
                with pdfplumber.open(file_path) as pdf:
                    pass
            elif file_type == FILE_TYPES[3]:  # Text
                Path(file_path).read_text(encoding="utf-8")
            elif file_type == FILE_TYPES[2]:  # Spreadsheets
                openpyxl.load_workbook(file_path, data_only=True)
            return True
        except Exception as e:
            print(f"File validation failed for {file_path}: {str(e)}")
            return False

class organizeDocumentNames:
    def __init__(self, files):
        self.files = files

    def normalize_names(self):
        """Group files that share the same normalized name"""
        groups = defaultdict(list)
        for f in self.files:
            groups[self.normalize_name(f)].append(f)
        return {name: files for name, files in groups.items() if len(files)>1}

    def find_similar_names(self):
        """Find similar document names based on a similarity threshold."""
        similar_names = {}
        
        for i in range(len(self.files)):
            for j in range(i + 1, len(self.files)):

                name1 = self.normalize_name(self.files[i])
                name2 = self.normalize_name(self.files[j])

                similarity = self.calculate_similarity(name1, name2)

                if similarity > 0.25:  # Threshold for similarity
                    print(f"DEBUG ************************ \n Similarity between '{name1}' and '{name2}': {similarity:.2f}")

                    if is_valid_key(name1):
                        print(f"DEBUG ************************ \n '{name1}' is a valid key.")
                        file_name = name1
                    else:
                        print(f"DEBUG ************************ \n '{name1}' is NOT a valid key. Skipping.")
                        intersection = self.get_intersection(name1, name2)
                        file_name = max(intersection, key=len) if intersection else name1.split()[0] # Fallback to first word if no intersection
                        if not is_valid_key(file_name):
                            print(f"DEBUG ************************ \n '{file_name}' derived from intersection is NOT a valid key.")
                            for each in set(file_name):
                                if is_valid_key(each):
                                    file_name = each
                                    print(f"DEBUG ************************ \n Using '{file_name}' as a valid key from intersection.")
                                    break
                    
                    if file_name not in similar_names and is_valid_key(file_name):
                        print(f"DEBUG ************************ \n Adding '{file_name}' to similar_names dictionary.")
                        similar_names[file_name] = []
                        print(f"Confirming file_name in similar_names: {similar_names.get(file_name)}")
                    similar_names[file_name].append(self.files[i])
                    similar_names[file_name].append(self.files[j])
                    print(f"DEBUG ************************ \n Added '{self.files[j]}' and '{self.files[i]}' to similar_names under '{file_name}'. Current list: {similar_names[file_name]}")

        similar_names = {k: list(set(v)) for k, v in similar_names.items()}
        return similar_names

    def calculate_similarity(self, name1, name2):
        """Calculate similarity between two names using a simple ratio."""
        set1 = set(name1.split())
        print("SET1:", set1)
        set2 = set(name2.split())
        print("SET2:", set2)
        intersection = len(set1.intersection(set2))
        print("INTERSECTION:", intersection)
        union = len(set1.union(set2))
        print("UNION:", union)
        print("SIMILARITY:", intersection / union if union > 0 else "Union < 0")

        return intersection / union if union > 0 else 0

    def get_intersection(self, name1, name2):
        """Get the intersection of two names."""
        set1 = set(name1.split())
        set2 = set(name2.split())
        return set1.intersection(set2)

    def normalize_name(self, filename):
        """Reduce a filename to its base name by stripping copy/version noise."""
        stem = Path(filename).stem.lower().strip()

        # strip trailing " - copy", " copy", " (2)"; loop because they stack
        previous = None
        while previous != stem:
            previous = stem
            stem = re.sub(r'\s*-\s*copy$', '', stem)
            stem = re.sub(r'\s+copy$', '', stem)
            stem = re.sub(r'\s*\(\d+\)$', '', stem)

        # strip a leading "(1) ", "1 ", "1_", "1-" (1-2 digits so "2027_budget" survives)
        stem = re.sub(r'^\(?\d{1,2}\)?[\s_\-]+', '', stem)
        return stem.strip()

class newSimilarityCalculation:

    def __init__(self, files):
        self.files = files
        self.idf_scores = self.calculate_idf()

        print("\n******** IDF SCORES ********")

        for word, score in sorted(
            self.idf_scores.items(),
            key=lambda x: x[1]
        ):
            print(f"{word}: {score:.3f}")

    def normalize_name(self, filename):
        """Standardize filename tokens without changing their meaning."""

        stem = Path(filename).stem.lower()
        stem = re.sub(r'[^a-z0-9\s]', ' ', stem)

        return stem

    def calculate_idf(self):
        """Calculate inverse document frequency for filename tokens."""

        document_frequency = Counter()

        for filename in self.files:
            normalized = self.normalize_name(filename)
            tokens = set(normalized.split())

            document_frequency.update(tokens)

        total_documents = len(self.files)

        idf_scores = {}

        for word, frequency in document_frequency.items():
            idf_scores[word] = (
                math.log(
                    (total_documents + 1) / (frequency + 1)
                ) + 1
            )

        return idf_scores

if __name__ == "__main__":
    folder_path = 'C:\\Users\\debra\\Downloads\\'
    folder_opener = openFolders(folder_path)
    files = folder_opener.files
    print("Files in folder:", files)

    list_of_subjects_dict = []

    detect_version_names = False
    compare_content = False
    new_similarity_scores = True


    if new_similarity_scores:
        print("\n******** TESTING NEW SIMILARITY CALCULATION ********")
        similarity_calculator = newSimilarityCalculation(files)
        final_groups = None

    if detect_version_names:
        print("DEBUG ************************ \n Initial Files are:", files)
        name_reader = organizeDocumentNames(files)
        print("DEBUG ************************ \n name_reader is: ", name_reader)
        
        similar_dictionary = name_reader.find_similar_names()
        print("DEBUG ************************ \n similar_dictionary:", similar_dictionary)
        final_groups = similar_dictionary

    if compare_content:
        for file_name in files:
            file_path = os.path.join(folder_path, file_name)
            print(f"Processing file: {file_path}")
    
            if os.path.isdir(file_path):
                continue  
            try:
            
                if compare_content:
                    document_opener = openDocuments(file_path)
                    text_content = document_opener.open_document()

                if not text_content:
                    files.remove(file_name)
                    continue

                subject_detector = detectSubjects(text_content)
        
                subjects_dict = {file_name: subject_detector.subjects}

                list_of_subjects_dict.append(subjects_dict)
            except Exception as e:
                print(f" Error processing {file_name}: {str(e)}")
                print("Skipping this file")
                continue 
    
        if list_of_subjects_dict:
            compare_subjects = compareSubjects(list_of_subjects_dict)

            final_groups = compare_subjects.final_groups
        else: 
            print("No files were successfully processed")

    if final_groups:
        print("Final Groups", final_groups)
        organizeDocuments(final_groups, folder_path)







