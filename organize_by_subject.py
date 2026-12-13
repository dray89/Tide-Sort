import spacy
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
# Reference: https://spacy.io/api/doc

FILE_TYPES = ['WordProcessing', 'Presentations', 'Spreadsheets', 'Text', 'PDF']

class compareSubjects:
    def __init__(self, list_of_dicts_of_lists):
        self.lists = list_of_dicts_of_lists
        self.similarity_scores = {}
        self.groups = {}

        self.get_similarity_scores()
        
        self.final_groups = self.condense_groups()

    def get_similarity_scores(self):
        print("+++++++++++++++++++ DEBUG: ++++++++++++++++ \n", self.lists)
        for i in range(len(self.lists)):
            print("++++++++++++++ DEBUG +++++++++++++++++++ \n", i)
            for j in range(i + 1, len(self.lists)):
                
                dict_a = self.lists[i]
                dict_b = self.lists[j]

                key1, key2 = list(self.lists[i].keys())[0] , list(self.lists[j].keys())[0]

                print("################### DEBUG ############################### \n" , key1)
                print("###################### DEBUG ############################# \n", dict_a[key1])
                print("###################### DEBUG ############################# \n", key2)
                print("###################### DEBUG ############################# \n", dict_b[key2])
                
                # Calculate similarity
                c1, c2 = Counter(dict_a[key1]), Counter(dict_b[key2])
                print("###################### DEBUG ############################# \n", c1)
                print("###################### DEBUG ############################# \n", c2)
                
                intersection = sum((c1 & c2).values())
                print("###################### DEBUG ############################# \n", intersection)
                union = sum((c1 | c2).values())
                print("###################### DEBUG ############################# \n", union)

                similarity = (intersection / union) * 100
                print(f"Similarity between {key1} and {key2}: {similarity:.2f}%")
                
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
        print("Similar items grouped together:", similar)
        return similar

    def condense_groups(self):
        # for keyi, keyi + j until range of list of dicts finished, if keyi + j in keyi then move values of keyi + j into keyi and so forth until groups are condensed  
        similar = self.group_items()
        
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
        
if __name__ == "__main__":
    folder_path = 'C:\\Users\\debra\\Downloads\\'
    folder_opener = openFolders(folder_path)
    files = folder_opener.files
    print("Files in folder:", files)

    list_of_subjects_dict = []

    for file_name in files:
        file_path = os.path.join(folder_path, file_name)
        print(f"Processing file: {file_path}")
    
        if os.path.isdir(file_path):
            continue  

        document_opener = openDocuments(file_path)
        print(f"Opening document: {file_path}")
        print(f"Detected file type: {detectDocumentType(file_name).file_type}")
        print(f"Detected file name: {file_name}")
        
        text_content = document_opener.open_document()
        
        print(f"Extracted text content from {file_name}: {text_content}")

        if not text_content:
            print(f"No text content extracted from {file_name}. Skipping subject detection.")
            files.remove(file_name)
            continue

        subject_detector = detectSubjects(text_content)
        print(f"Detected subjects in {file_name}: \n {subject_detector.subjects}")    
        

        subjects_dict = {file_name: subject_detector.subjects}
        print(f"Subjects detected in {file_name}: {subjects_dict}")

        print(f"Document: {file_name}, Subjects: {subjects_dict}")

        list_of_subjects_dict.append(subjects_dict)

    compare_subjects = compareSubjects(list_of_subjects_dict)

    print(f"Similarity Scores: {compare_subjects.similarity_scores}")

    final_groups = self.compare_subjects.final_groups









