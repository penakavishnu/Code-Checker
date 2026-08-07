import os


LANGUAGE_MAP = {
    ".py": "python",
    ".sql": "sql",
    ".tf": "terraform",
    ".java": "java",
    ".scala": "scala",
    ".js": "javascript",
    ".sh": "shell",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".json": "json",
}


def detect_language(file_path):
    for ext, lang in LANGUAGE_MAP.items():
        if file_path.endswith(ext):
            return lang

    # Not in the map -- still process the file. Fall back to the raw
    # extension as a hint rather than throwing the information away.
    _, ext = os.path.splitext(file_path)
    return ext.lstrip(".") if ext else "unknown"