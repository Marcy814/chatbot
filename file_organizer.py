import os
import shutil
from pathlib import Path
from typing import Dict
import mimetypes


class FileOrganizer:
    def __init__(self, base_dir: str = "./organized_files"):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(exist_ok=True)

    def organize_file(self, user_id: str, file_path: str, category: str) -> Dict:
        """
        Organize a file into personal or professional category

        Args:
            user_id: User identifier
            file_path: Path to the file to organize
            category: "personal" or "professional"

        Returns:
            Dictionary with organization details
        """
        if category not in ["personal", "professional"]:
            raise ValueError("Category must be 'personal' or 'professional'")

        # Create user directory structure
        user_dir = self.base_dir / user_id
        category_dir = user_dir / category
        category_dir.mkdir(parents=True, exist_ok=True)

        # Get file information
        source_path = Path(file_path)
        if not source_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        file_type = self._get_file_type(source_path)

        # Create type-specific subdirectory
        type_dir = category_dir / file_type
        type_dir.mkdir(exist_ok=True)

        # Copy file to organized location
        destination = type_dir / source_path.name

        # Handle duplicate filenames
        counter = 1
        while destination.exists():
            stem = source_path.stem
            suffix = source_path.suffix
            destination = type_dir / f"{stem}_{counter}{suffix}"
            counter += 1

        shutil.copy2(source_path, destination)

        return {
            "success": True,
            "new_path": str(destination),
            "file_type": file_type,
            "category": category
        }

    def _get_file_type(self, file_path: Path) -> str:
        """Determine file type category"""
        mime_type, _ = mimetypes.guess_type(str(file_path))
        extension = file_path.suffix.lower()

        # Document types
        if extension in ['.pdf', '.doc', '.docx', '.txt', '.odt', '.rtf']:
            return "documents"

        # Spreadsheets
        elif extension in ['.xls', '.xlsx', '.csv', '.ods']:
            return "spreadsheets"

        # Presentations
        elif extension in ['.ppt', '.pptx', '.odp']:
            return "presentations"

        # Images
        elif extension in ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.svg', '.webp']:
            return "images"

        # Videos
        elif extension in ['.mp4', '.avi', '.mov', '.mkv', '.wmv', '.flv']:
            return "videos"

        # Audio
        elif extension in ['.mp3', '.wav', '.flac', '.aac', '.ogg', '.m4a']:
            return "audio"

        # Code
        elif extension in ['.py', '.java', '.cpp', '.c', '.js', '.html', '.css', '.json', '.xml']:
            return "code"

        # Archives
        elif extension in ['.zip', '.rar', '.7z', '.tar', '.gz']:
            return "archives"

        else:
            return "other"

    def get_organized_structure(self, user_id: str) -> Dict:
        """Get the organized file structure for a user"""
        user_dir = self.base_dir / user_id

        if not user_dir.exists():
            return {
                "personal": {},
                "professional": {}
            }

        structure = {
            "personal": self._scan_category(user_dir / "personal"),
            "professional": self._scan_category(user_dir / "professional")
        }

        return structure

    def _scan_category(self, category_path: Path) -> Dict:
        """Scan a category directory and return file counts by type"""
        if not category_path.exists():
            return {}

        structure = {}
        for type_dir in category_path.iterdir():
            if type_dir.is_dir():
                files = list(type_dir.glob("*"))
                structure[type_dir.name] = {
                    "count": len(files),
                    "files": [f.name for f in files]
                }

        return structure

    def delete_file(self, file_path: str) -> bool:
        """Delete an organized file"""
        try:
            path = Path(file_path)
            if path.exists() and str(path).startswith(str(self.base_dir)):
                path.unlink()
                return True
            return False
        except Exception:
            return False

    def move_file(self, file_path: str, new_category: str) -> Dict:
        """Move a file from one category to another"""
        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        # Extract user_id and current category from path
        parts = path.parts
        user_id = parts[-4]
        file_type = parts[-2]

        # Create new destination
        new_dir = self.base_dir / user_id / new_category / file_type
        new_dir.mkdir(parents=True, exist_ok=True)
        new_path = new_dir / path.name

        # Move file
        shutil.move(str(path), str(new_path))

        return {
            "success": True,
            "new_path": str(new_path),
            "category": new_category
        }