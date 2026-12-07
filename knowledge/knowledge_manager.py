"""
Knowledge Manager - Handles document loading, chunking, and storage.
"""
import json
import logging
from pathlib import Path
from typing import List, Dict

logger = logging.getLogger("gapgpt.knowledge")

class KnowledgeManager:
    def __init__(self, documents_dir: Path, data_dir: Path):
        self.documents_dir = documents_dir
        self.data_dir = data_dir
        self.knowledge_file = data_dir / "knowledge.json"
        self.documents: List[Dict] = []
        self.load_knowledge()
    
    def load_knowledge(self):
        """Load knowledge base from JSON file."""
        if self.knowledge_file.exists():
            try:
                data = json.loads(self.knowledge_file.read_text(encoding="utf-8"))
                self.documents = data if isinstance(data, list) else []
                logger.info(f"Loaded {len(self.documents)} documents from knowledge base.")
            except (json.JSONDecodeError, OSError) as e:
                logger.error(f"Error loading knowledge base: {e}")
                self.documents = []
        else:
            self.documents = []
    
    def save_knowledge(self):
        """Save knowledge base to JSON file."""
        try:
            self.knowledge_file.write_text(
                json.dumps(self.documents, ensure_ascii=False, indent=2),
                encoding="utf-8"
            )
            logger.info(f"Saved {len(self.documents)} documents to knowledge base.")
        except OSError as e:
            logger.error(f"Error saving knowledge base: {e}")
    
    def add_document(self, file_path: Path) -> Dict:
        """
        Add a document to the knowledge base.
        Returns document metadata.
        """
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        file_extension = file_path.suffix.lower()
        content = self._extract_text(file_path, file_extension)
        
        if not content.strip():
            raise ValueError(f"No text content extracted from: {file_path.name}")
        
        # Create chunks
        chunks = self._chunk_text(content, file_path.name)
        
        # Create document entry
        doc_entry = {
            "id": f"doc_{len(self.documents) + 1}",
            "filename": file_path.name,
            "filepath": str(file_path),
            "extension": file_extension,
            "chunks": chunks,
            "metadata": {
                "size": file_path.stat().st_size,
                "added_date": str(Path(file_path).stat().st_mtime)
            }
        }
        
        self.documents.append(doc_entry)
        self.save_knowledge()
        
        logger.info(f"Added document: {file_path.name} ({len(chunks)} chunks)")
        return doc_entry
    
    def _extract_text(self, file_path: Path, extension: str) -> str:
        """Extract text from various file formats."""
        try:
            if extension == ".txt":
                return file_path.read_text(encoding="utf-8")
            elif extension == ".pdf":
                return self._extract_pdf(file_path)
            elif extension in [".docx", ".doc"]:
                return self._extract_docx(file_path)
            elif extension in [".xlsx", ".xls"]:
                return self._extract_excel(file_path)
            else:
                raise ValueError(f"Unsupported file format: {extension}")
        except Exception as e:
            logger.error(f"Error extracting text from {file_path.name}: {e}")
            raise
    
    def _extract_pdf(self, file_path: Path) -> str:
        """Extract text from PDF file."""
        from PyPDF2 import PdfReader
        
        reader = PdfReader(file_path)
        text = ""
        for page_num, page in enumerate(reader.pages, 1):
            page_text = page.extract_text()
            if page_text:
                text += f"\n--- صفحه {page_num} ---\n{page_text}"
        return text
    
    def _extract_docx(self, file_path: Path) -> str:
        """Extract text from Word document."""
        from docx import Document
        
        doc = Document(file_path)
        text = ""
        for para in doc.paragraphs:
            if para.text.strip():
                text += para.text + "\n"
        return text
    
    def _extract_excel(self, file_path: Path) -> str:
        """Extract text from Excel file."""
        from openpyxl import load_workbook
        
        wb = load_workbook(file_path, data_only=True)
        text = ""
        for sheet_name in wb.sheetnames:
            sheet = wb[sheet_name]
            text += f"\n--- شیت: {sheet_name} ---\n"
            for row in sheet.iter_rows(values_only=True):
                row_text = " | ".join([str(cell) if cell is not None else "" for cell in row])
                if row_text.strip():
                    text += row_text + "\n"
        return text
    
    def _chunk_text(self, text: str, filename: str, chunk_size: int = 500, overlap: int = 100) -> List[Dict]:
        """Split text into overlapping chunks."""
        chunks = []
        
        # Split by paragraphs first
        paragraphs = text.split("\n\n")
        current_chunk = ""
        chunk_id = 0
        
        for para in paragraphs:
            if len(current_chunk) + len(para) > chunk_size and current_chunk:
                # Save current chunk
                chunks.append({
                    "id": f"{filename}_chunk_{chunk_id}",
                    "content": current_chunk.strip(),
                    "metadata": {
                        "filename": filename,
                        "chunk_index": chunk_id
                    }
                })
                chunk_id += 1
                
                # Keep overlap
                current_chunk = current_chunk[-overlap:] + para
            else:
                current_chunk += para + "\n\n"
        
        # Add remaining chunk
        if current_chunk.strip():
            chunks.append({
                "id": f"{filename}_chunk_{chunk_id}",
                "content": current_chunk.strip(),
                "metadata": {
                    "filename": filename,
                    "chunk_index": chunk_id
                }
            })
        
        return chunks
    
    def get_all_chunks(self) -> List[Dict]:
        """Get all chunks from all documents."""
        all_chunks = []
        for doc in self.documents:
            all_chunks.extend(doc.get("chunks", []))
        return all_chunks
    
    def remove_document(self, doc_id: str) -> bool:
        """Remove a document by ID."""
        for i, doc in enumerate(self.documents):
            if doc["id"] == doc_id:
                removed = self.documents.pop(i)
                self.save_knowledge()
                logger.info(f"Removed document: {removed['filename']}")
                return True
        return False
    
    def get_document_list(self) -> List[Dict]:
        """Get list of all documents with metadata."""
        return [
            {
                "id": doc["id"],
                "filename": doc["filename"],
                "extension": doc["extension"],
                "chunks_count": len(doc.get("chunks", [])),
                "size": doc["metadata"].get("size", 0)
            }
            for doc in self.documents
        ]