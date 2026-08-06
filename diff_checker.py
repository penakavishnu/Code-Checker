import json
import os

from git_helper import get_modified_files, get_diff
from llm_review import generate_review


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


def build_change_object(file_path):
    """
    Builds a structured JSON object for a single changed file:
    file name, language, and git's actual unified diff (changed lines
    + surrounding context only -- not the full file, so this stays
    cheap even on large files with small changes).
    """

    diff_text = get_diff(file_path)

    return {
        "file": file_path,
        "language": detect_language(file_path),
        "diff": diff_text,
    }


def generate_report():
    """
    Builds structured change objects for every modified file
    in the current git working directory.
    """

    modified_files = get_modified_files()

    changes = [
        build_change_object(file_path)
        for file_path in modified_files
    ]

    return {"changes": changes}


if __name__ == "__main__":

    report = generate_report()

    if not report["changes"]:
        print("No modified files detected.")
    else:
        print(json.dumps(report, indent=2))

        review = generate_review(report)

        print("\n\nAI REVIEW")
        print("----------------")
        print(review)