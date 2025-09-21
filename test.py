import os
import sys
import PyPDF2
from pdfminer.high_level import extract_text
import re
import nltk
from nltk.corpus import stopwords
from nltk.tokenize import word_tokenize
import numpy as np
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
import pickle
import json

# Download required NLTK data
try:
    nltk.data.find('tokenizers/punkt_tab')
    nltk.data.find('corpora/stopwords')
except LookupError:
    nltk.download('punkt_tab', quiet=True)
    nltk.download('stopwords', quiet=True)

class ResumeProcessor:
    def __init__(self, model_name='all-MiniLM-L6-v2'):
        """Initialize the resume processor with an embedding model."""
        print("Loading sentence transformer model...")
        self.embedder = SentenceTransformer(model_name)
        self.user_embeddings = {}  # In-memory storage for embeddings
        print("Model loaded successfully.")
    
    def parse_resume_from_pdf(self, pdf_path):
        """Extract text from PDF resume."""
        try:
            # Try with pdfminer first (better for complex layouts)
            text = extract_text(pdf_path)
            
            # If text extraction failed or returned very little text, try PyPDF2
            if not text or len(text) < 100:
                text = ""
                with open(pdf_path, "rb") as file:
                    reader = PyPDF2.PdfReader(file)
                    for page in reader.pages:
                        text += page.extract_text() or ""
            
            return text
        except Exception as e:
            print(f"Error parsing PDF {pdf_path}: {e}")
            return ""
    
    def extract_name(self, text):
        """Extract the person's name from resume text."""
        # Common patterns where names appear in resumes
        name_patterns = [
            # Name at the beginning of the document (most common)
            r'^([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)',
            # After "Name:" label
            r'(?:name|full\s+name)[:\s]+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)',
            # After contact info patterns
            r'(?:email|phone|mobile)[:\s]+[^\n]+\n\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)',
            # Before contact info
            r'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\s*(?:email|phone|mobile|address)',
            # Capitalized words at start (2-4 words, common name pattern)
            r'^.*?([A-Z][a-z]+\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?(?:\s+[A-Z][a-z]+)?)\s*\n',
        ]
        
        # Try each pattern
        for pattern in name_patterns:
            match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
            if match:
                name = match.group(1).strip()
                # Validate the extracted name
                if self._is_valid_name(name):
                    return name
        
        # If no name found, try to extract from first few lines
        lines = text.split('\n')[:5]  # Check first 5 lines
        for line in lines:
            line = line.strip()
            # Look for lines with 2-4 capitalized words
            words = line.split()
            if 2 <= len(words) <= 4 and all(word[0].isupper() and word[1:].islower() for word in words if word.isalpha()):
                name = ' '.join(words)
                if self._is_valid_name(name):
                    return name
        
        # Default fallback
        return "Unknown User"
    
    def _is_valid_name(self, name):
        """Validate if the extracted text looks like a real name."""
        if not name or len(name) < 3:
            return False
        
        # Split into words
        words = name.split()
        
        # Should have 2-4 words for a typical name
        if not (2 <= len(words) <= 4):
            return False
        
        # Each word should be alphabetic and properly capitalized
        for word in words:
            if not word.isalpha() or not (word[0].isupper() and word[1:].islower()):
                return False
        
        # Check against common non-name words that might be capitalized
        non_name_words = {
            'Resume', 'Curriculum', 'Vitae', 'Profile', 'Summary', 'Objective',
            'Skills', 'Experience', 'Education', 'Projects', 'Contact', 'Address',
            'Email', 'Phone', 'Mobile', 'LinkedIn', 'Github', 'Portfolio'
        }
        
        for word in words:
            if word in non_name_words:
                return False
        
        return True
    
    def clean_text(self, text):
        """Clean the extracted text."""
        # Convert to lowercase
        text = text.lower()
        # Remove special characters and extra spaces
        text = re.sub(r'\s+', ' ', re.sub(r'[^\w\s]', ' ', text)).strip()
        return text
    
    def extract_resume_sections(self, text):
        """Extract relevant sections from resume text."""
        # This is a simplified version - a production system would need more robust parsing
        sections = {
            'skills': [],
            'experience': [],
            'education': [],
            'projects': []
        }
        
        # Identify potential section headers
        skill_patterns = [r'skills?', r'technical\s+skills', r'technologies', r'competencies']
        exp_patterns = [r'experience', r'work\s+experience', r'employment', r'work\s+history']
        edu_patterns = [r'education', r'academic', r'qualifications', r'degrees?']
        proj_patterns = [r'projects?', r'portfolio', r'works']
        
        # Function to extract text between section headers
        def extract_section(start_patterns, end_patterns, text):
            section_text = ""
            
            # Create regex pattern for section start
            start_pattern = '|'.join(start_patterns)
            pattern = re.compile(fr"({start_pattern})[:  \s]", re.IGNORECASE)
            start_match = pattern.search(text)
            
            if not start_match:
                return ""
            
            start_pos = start_match.end()
            
            # Find the next section header
            end_pattern = '|'.join(end_patterns)
            pattern = re.compile(fr"({end_pattern})[:  \s]", re.IGNORECASE)
            end_match = pattern.search(text, start_pos)
            
            # Extract text between headers
            if end_match:
                section_text = text[start_pos:end_match.start()]
            else:
                section_text = text[start_pos:]
                
            return section_text.strip()
        
        # Extract sections
        all_patterns = skill_patterns + exp_patterns + edu_patterns + proj_patterns
        
        # Skills
        skills_text = extract_section(skill_patterns, 
                                    [p for p in all_patterns if p not in skill_patterns], 
                                    text)
        # Extract keywords (simplified)
        if skills_text:
            tokens = word_tokenize(skills_text)
            stop_words = set(stopwords.words('english'))
            sections['skills'] = [w for w in tokens if w.isalpha() and w not in stop_words 
                               and len(w) > 2]
        
        # Experience
        exp_text = extract_section(exp_patterns, 
                                [p for p in all_patterns if p not in exp_patterns], 
                                text)
        if exp_text:
            sections['experience'] = [exp_text]
        
        # Education
        edu_text = extract_section(edu_patterns, 
                                [p for p in all_patterns if p not in edu_patterns], 
                                text)
        if edu_text:
            sections['education'] = [edu_text]
        
        # Projects
        proj_text = extract_section(proj_patterns, 
                                 [p for p in all_patterns if p not in proj_patterns], 
                                 text)
        if proj_text:
            sections['projects'] = [proj_text]
        
        return sections
    
    def generate_embeddings(self, resume_sections):
        """Generate embeddings for each section and combine them."""
        embeddings = {}
        
        # Function to safely encode text
        def safe_encode(text):
            if not text:
                return np.zeros((self.embedder.get_sentence_embedding_dimension(),))
            return self.embedder.encode(text)
        
        # Generate embeddings for skills
        if resume_sections['skills']:
            skills_text = ' '.join(resume_sections['skills'])
            embeddings['skills'] = safe_encode(skills_text)
        else:
            embeddings['skills'] = safe_encode("")
        
        # Generate embeddings for experience
        if resume_sections['experience']:
            exp_text = ' '.join(resume_sections['experience'])
            embeddings['experience'] = safe_encode(exp_text)
        else:
            embeddings['experience'] = safe_encode("")
        
        # Generate embeddings for education
        if resume_sections['education']:
            edu_text = ' '.join(resume_sections['education'])
            embeddings['education'] = safe_encode(edu_text)
        else:
            embeddings['education'] = safe_encode("")
        
        # Generate embeddings for projects
        if resume_sections['projects']:
            proj_text = ' '.join(resume_sections['projects'])
            embeddings['projects'] = safe_encode(proj_text)
        else:
            embeddings['projects'] = safe_encode("")
        
        # Generate combined embedding (weighted average of all sections)
        # Higher weight for skills and experience
        weights = {
            'skills': 0.35,
            'experience': 0.35,
            'education': 0.15,
            'projects': 0.15
        }
        
        combined = np.zeros((self.embedder.get_sentence_embedding_dimension(),))
        for section, weight in weights.items():
            if section in embeddings:
                combined += embeddings[section] * weight
                
        # Normalize the vector
        norm = np.linalg.norm(combined)
        if norm > 0:
            combined = combined / norm
            
        embeddings['combined'] = combined
        
        return embeddings
    
    def process_resume(self, user_id, pdf_path):
        """Process a resume PDF and generate embeddings."""
        print(f"Processing resume from {pdf_path}")
        
        # Extract text from PDF
        raw_text = self.parse_resume_from_pdf(pdf_path)
        if not raw_text:
            print(f"Failed to extract text from {pdf_path}")
            return None
        
        print(f"Extracted {len(raw_text)} characters from PDF")
        
        # Extract name from the original text (before cleaning)
        extracted_name = self.extract_name(raw_text)
        
        # If no name could be extracted, use filename as fallback
        if extracted_name == "Unknown User":
            filename = os.path.splitext(os.path.basename(pdf_path))[0]
            extracted_name = filename.replace('_', ' ').replace('-', ' ').title()
        
        print(f"Extracted name: {extracted_name}")
        
        # Use extracted name as user_id, but handle duplicates
        if extracted_name in self.user_embeddings:
            # Add a suffix for duplicate names
            counter = 2
            base_name = extracted_name
            while extracted_name in self.user_embeddings:
                extracted_name = f"{base_name} ({counter})"
                counter += 1
        
        user_id = extracted_name
        
        # Clean text
        cleaned_text = self.clean_text(raw_text)
        
        # Extract sections
        resume_sections = self.extract_resume_sections(cleaned_text)
        
        # Generate embeddings
        embeddings = self.generate_embeddings(resume_sections)
        
        # Store embeddings in memory
        self.user_embeddings[user_id] = {
            'embeddings': embeddings,
            'resume_data': {
                'sections': resume_sections
            }
        }
        
        print(f"Successfully processed resume for user {user_id}")
        
        return self.user_embeddings[user_id]
    
    def find_similar_users(self, user_id, limit=5):
        """Find users with similar resumes."""
        if user_id not in self.user_embeddings:
            print(f"No embedding found for user {user_id}")
            return []
        
        query_embedding = self.user_embeddings[user_id]['embeddings']['combined']
        similarities = []
        
        # Compare with all other users
        for other_id, other_data in self.user_embeddings.items():
            if other_id != user_id:
                other_embedding = other_data['embeddings']['combined']
                
                # Calculate cosine similarity
                similarity = cosine_similarity([query_embedding], [other_embedding])[0][0]
                similarities.append((other_id, similarity))
        
        # Sort by similarity (descending)
        similarities.sort(key=lambda x: x[1], reverse=True)
        
        # Return top matches
        return similarities[:limit]
    
    def save_embeddings(self, file_path):
        """Save embeddings to a file for later use."""
        with open(file_path, 'wb') as f:
            pickle.dump(self.user_embeddings, f)
        print(f"Saved embeddings to {file_path}")
    
    def load_embeddings(self, file_path):
        """Load embeddings from a file."""
        with open(file_path, 'rb') as f:
            self.user_embeddings = pickle.load(f)
        print(f"Loaded embeddings from {file_path}")
        return self.user_embeddings
    
    def export_resume_data(self, user_id, file_path):
        """Export resume data as JSON."""
        if user_id not in self.user_embeddings:
            print(f"No data found for user {user_id}")
            return False
        
        # Extract data without embeddings (which aren't JSON serializable)
        data = {
            'user_id': user_id,
            'resume_data': self.user_embeddings[user_id]['resume_data']
        }
        
        with open(file_path, 'w') as f:
            json.dump(data, f, indent=2)
        
        print(f"Exported resume data to {file_path}")
        return True


def main():
    """Example usage of the ResumeProcessor class."""
    # Initialize processor
    processor = ResumeProcessor()
    
    # Check if PDF directory was provided
    if len(sys.argv) < 2:
        print("Usage: python resume_similarity.py <pdf_directory>")
        sys.exit(1)
    
    pdf_dir = sys.argv[1]
    if not os.path.isdir(pdf_dir):
        print(f"Error: {pdf_dir} is not a valid directory")
        sys.exit(1)
    
    # Process all PDFs in the directory
    pdf_files = [f for f in os.listdir(pdf_dir) if f.lower().endswith('.pdf')]
    
    if not pdf_files:
        print(f"No PDF files found in {pdf_dir}")
        sys.exit(1)
    
    print(f"Found {len(pdf_files)} PDF files")
    
    # Process each PDF
    for pdf_file in pdf_files:
        pdf_path = os.path.join(pdf_dir, pdf_file)
        # Pass None as user_id since it will be extracted from the resume
        processor.process_resume(None, pdf_path)
    
    # Find similar users for each user
    print("\n--- Similar Users ---")
    for user_name in processor.user_embeddings.keys():
        similar_users = processor.find_similar_users(user_name, limit=2)
        print(f"\n{user_name} is similar to:")
        for similar_name, similarity_score in similar_users:
            print(f"  - {similar_name} (similarity: {similarity_score:.4f})")
    
    # Save embeddings for future use
    processor.save_embeddings("resume_embeddings.pkl")
    
    print("\nDone!")


if __name__ == "__main__":
    main()