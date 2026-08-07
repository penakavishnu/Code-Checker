import json

from git_helper import get_modified_files, get_diff
from language_detect import detect_language
from llm_review import generate_review


# Builds a structured JSON object for a single changed file:
# file name, language, and git's actual unified diff (changed lines
# + surrounding context only -- not the full file, so this stays
# cheap even on large files with small changes).
def build_change_object(file_path):
    diff_text = get_diff(file_path)

    return {
        "file": file_path,
        "language": detect_language(file_path),
        "diff": diff_text,
    }


# Builds structured change objects for every modified file
# in the current git working directory.
def generate_report():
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