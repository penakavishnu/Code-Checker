import json
import sys

from github_helper import get_pr_diff
from language_detect import detect_language
from llm_review import generate_review


def build_report(owner, repo, base_sha, head_sha):
    files = get_pr_diff(owner, repo, base_sha, head_sha)

    changes = [
        {
            "file": f["file"],
            "language": detect_language(f["file"]),
            "diff": f["diff"],
        }
        for f in files
        if f["diff"]  # skip files with no readable diff (binary, etc.)
    ]

    return {"changes": changes}


if __name__ == "__main__":

    if len(sys.argv) != 5:
        print("Usage: python github_diff_checker.py <owner> <repo> <base_sha> <head_sha>")
        sys.exit(1)

    owner, repo, base_sha, head_sha = sys.argv[1:5]

    report = build_report(owner, repo, base_sha, head_sha)

    if not report["changes"]:
        print("No reviewable file changes found.")
    else:
        print(json.dumps(report, indent=2))

        review = generate_review(report)

        print("\n\nAI REVIEW")
        print("----------------")
        print(review)