import os
import json
import time

import requests
import boto3


GITHUB_API_URL = "https://api.github.com"

s3_client = boto3.client("s3")


def get_github_token():
    return os.environ["GITHUB_TOKEN"]


# Fetches the diff for all changed files between two commits
# (e.g. the base and head of a PR) directly via the GitHub API --
# no local clone needed. This is the approach the Lambda version
# uses, since it won't have a local git repo to read from.
def get_pr_diff(owner, repo, base_sha, head_sha):
    url = f"{GITHUB_API_URL}/repos/{owner}/{repo}/compare/{base_sha}...{head_sha}"

    headers = {
        "Authorization": f"token {get_github_token()}",
        "Accept": "application/vnd.github+json",
    }

    response = requests.get(url, headers=headers)
    response.raise_for_status()

    data = response.json()

    changes = []

    for file_info in data.get("files", []):
        changes.append(
            {
                "file": file_info["filename"],
                # Binary or renamed-only files may have no readable patch
                "diff": file_info.get("patch", ""),
            }
        )

    return changes


# Posts the AI review as a comment on the pull request, so the
# developer sees it directly on GitHub instead of only in a log.
# Requires the token to have Pull requests: write access.
def post_pr_comment(owner, repo, pr_number, body):
    url = f"{GITHUB_API_URL}/repos/{owner}/{repo}/issues/{pr_number}/comments"

    headers = {
        "Authorization": f"token {get_github_token()}",
        "Accept": "application/vnd.github+json",
    }

    response = requests.post(url, headers=headers, json={"body": body})
    response.raise_for_status()


# Stores the review report in S3, keyed by a run ID, so every review
# has a durable, retrievable record -- not just a PR comment that
# only exists as long as the PR does. Also the foundation for the
# validation set and any future trend dashboard.
def store_report_in_s3(owner, repo, pr_number, report, review_text):
    bucket = os.environ["REPORTS_BUCKET"]

    run_id = f"{int(time.time())}-{pr_number}"
    key = f"{owner}/{repo}/{run_id}.json"

    body = {
        "run_id": run_id,
        "owner": owner,
        "repo": repo,
        "pr_number": pr_number,
        "changes": report["changes"],
        "review": review_text,
    }

    s3_client.put_object(
        Bucket=bucket,
        Key=key,
        Body=json.dumps(body, indent=2),
        ContentType="application/json",
    )

    return run_id