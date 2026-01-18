import os
import re
import pdfplumber
from flask import Flask, render_template, request, jsonify

app = Flask(__name__)

UPLOAD_FOLDER = 'uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

def extract_text_from_pdf(pdf_path):
    """
    Extracts text from a digital PDF using pdfplumber.
    """
    text_content = ""
    try:
        with pdfplumber.open(pdf_path) as pdf:
            if not pdf.pages:
                return ""
            
            for page in pdf.pages:
                extracted = page.extract_text(layout=True)
                if extracted:
                    text_content += extracted + "\n"
    except Exception as e:
        print(f"Error reading PDF: {e}")
        return ""
        
    return text_content

def parse_syllabus_regex(text):
    """
    Parses the raw text using Regex to find Modules/Units.
    """
    modules = []
    
    print("--- TEXT EXTRACTED ---")
    print(text[:300]) 
    print("----------------------")

    header_pattern = re.compile(r"(Module|Unit|Chapter|Week|Topic|Section)\s*[-:]?\s*(\d+|[IVX]+|[A-Z])[:.-]?\s*(.*)", re.IGNORECASE)

    lines = text.split('\n')
    current_module = None
    
    for line in lines:
        line = line.strip()
        if not line: continue

        match = header_pattern.match(line)
        if match:
            if current_module:
                modules.append(current_module)
            
            
            current_module = {
                "module_number": match.group(2),
                "title": match.group(3).strip(),
                "raw_topics": "" 
            }
        
        elif current_module:
            current_module["raw_topics"] += " " + line

    if current_module:
        modules.append(current_module)

    if not modules:
        modules.append({
            "module_number": "1",
            "title": "General Syllabus",
            "raw_topics": text
        })

    final_modules = []
    for m in modules:
        topic_list = re.split(r'[,;•\n]', m["raw_topics"])
        clean_topics = [t.strip() for t in topic_list if len(t.strip()) > 3]
        
        final_modules.append({
            "module_number": m["module_number"],
            "title": m["title"] if m["title"] else "Topics",
            "topics": clean_topics[:20]
        })

    return {
        "course_title": "Extracted Syllabus", 
        "modules": final_modules
    }

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({"error": "No file part"}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400

    if file:
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
        file.save(file_path)

        try:
            raw_text = extract_text_from_pdf(file_path)
            if not raw_text.strip():
                return jsonify({
                    "course_title": "Error: Unreadable PDF",
                    "modules": [{
                        "module_number": "!", 
                        "title": "Text Selection Failed", 
                        "topics": ["This PDF appears to be an image scan.", "Please upload a digital PDF with selectable text."]
                    }]
                })

            # 3. Parse
            parsed_data = parse_syllabus_regex(raw_text)
            return jsonify(parsed_data)
            
        except Exception as e:
            return jsonify({"error": str(e)}), 500
        finally:
            if os.path.exists(file_path):
                os.remove(file_path)

if __name__ == '__main__':
    app.run(debug=True)