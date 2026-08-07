import os
import json
import hmac
import hashlib
import base64
import re

import boto3


# Loads OPENAI_API_KEY, GITHUB_TOKEN, and GITHUB_WEBHOOK_SECRET from
# AWS Systems Manager Parameter Store (SecureString) into environment
# variables, so the existing local modules (llm_review.py,
# github_helper.py) can read them via os.environ exactly as they
# already do -- no changes needed there. Parameter Store's standard
# tier is free, unlike Secrets Manager, which has no free tier.
# Must run before importing those modules, since llm_review.py
# creates its OpenAI client at import time.
def load_secrets():
    ssm = boto3.client("ssm")

    prefix = os.environ.get("PARAM_PREFIX", "/code-checker/")

    names = [
        prefix + "OPENAI_API_KEY",
        prefix + "GITHUB_TOKEN",
        prefix + "GITHUB_WEBHOOK_SECRET",
    ]

    response = ssm.get_parameters(Names=names, WithDecryption=True)

    values = {
        param["Name"].split("/")[-1]: param["Value"]
        for param in response["Parameters"]
    }

    os.environ["OPENAI_API_KEY"] = values["OPENAI_API_KEY"]
    os.environ["GITHUB_TOKEN"] = values["GITHUB_TOKEN"]
    os.environ["GITHUB_WEBHOOK_SECRET"] = values["GITHUB_WEBHOOK_SECRET"]


load_secrets()

from github_helper import get_pr_diff, post_pr_comment, store_report_in_s3
from language_detect import detect_language
from llm_review import generate_review


# Confirms the webhook actually came from GitHub, using the shared
# secret configured on both sides. Without this, anyone who finds
# the endpoint URL could trigger paid OpenAI calls on demand.
def verify_signature(payload_body, signature_header):
    if not signature_header:
        return False

    secret = os.environ["GITHUB_WEBHOOK_SECRET"].encode()
    expected = "sha256=" + hmac.new(secret, payload_body, hashlib.sha256).hexdigest()

    return hmac.compare_digest(expected, signature_header)


def build_report(owner, repo, base_sha, head_sha):
    files = get_pr_diff(owner, repo, base_sha, head_sha)

    changes = [
        {
            "file": f["file"],
            "language": detect_language(f["file"]),
            "diff": f["diff"],
        }
        for f in files
        if f["diff"]
    ]

    return {"changes": changes}


# Checks the model's own "Risk:" label in its response. This is a
# heuristic, not a guaranteed-robust parse of the LLM's free-text
# output -- but the prompt consistently produces a "Risk: Low/Medium/
# High" line per file, so a case-insensitive search for "High" next
# to that label is a reasonable, cheap way to detect it without
# restructuring the review into strict machine-readable output.
def contains_high_risk(review_text):
    return bool(re.search(r"risk:\**\s*high", review_text, re.IGNORECASE))


# Sends an SNS notification (email) only for High-risk findings --
# not every review, since the PR comment already covers the general
# case. This exists specifically because a High-risk finding (e.g.
# data loss, major regression) shouldn't depend on someone noticing
# a PR comment; it gets escalated immediately instead.
def send_high_risk_alert(owner, repo, pr_number, review_text):
    topic_arn = os.environ.get("HIGH_RISK_TOPIC_ARN")

    if not topic_arn:
        return  # alerting not configured -- skip silently, don't fail the review

    sns_client = boto3.client("sns")

    pr_url = f"https://github.com/{owner}/{repo}/pull/{pr_number}"

    message = (
        f"High-risk change flagged on PR #{pr_number} in {owner}/{repo}\n"
        f"{pr_url}\n\n"
        f"{review_text}"
    )

    sns_client.publish(
        TopicArn=topic_arn,
        Subject=f"[High Risk] {owner}/{repo} PR #{pr_number}",
        Message=message,
    )


def handler(event, context):

    raw_body = event.get("body", "")

    if event.get("isBase64Encoded"):
        body_bytes = base64.b64decode(raw_body)
    else:
        body_bytes = raw_body.encode() if isinstance(raw_body, str) else raw_body

    headers = {k.lower(): v for k, v in event.get("headers", {}).items()}
    signature = headers.get("x-hub-signature-256")

    if not verify_signature(body_bytes, signature):
        return {"statusCode": 401, "body": "Invalid signature"}

    payload = json.loads(body_bytes)

    # Only act on PR opened or updated events -- ignore closed, labeled, etc.
    action = payload.get("action")
    if action not in ("opened", "synchronize", "reopened"):
        return {"statusCode": 200, "body": "Ignored event"}

    pr = payload["pull_request"]
    owner = payload["repository"]["owner"]["login"]
    repo = payload["repository"]["name"]
    base_sha = pr["base"]["sha"]
    head_sha = pr["head"]["sha"]
    pr_number = pr["number"]

    report = build_report(owner, repo, base_sha, head_sha)

    if not report["changes"]:
        return {"statusCode": 200, "body": "No reviewable changes"}

    review_text = generate_review(report)

    run_id = store_report_in_s3(owner, repo, pr_number, report, review_text)

    post_pr_comment(owner, repo, pr_number, review_text)

    high_risk_alerted = False
    if contains_high_risk(review_text):
        send_high_risk_alert(owner, repo, pr_number, review_text)
        high_risk_alerted = True

    return {
        "statusCode": 200,
        "body": f"Review posted, run_id={run_id}, high_risk_alerted={high_risk_alerted}",
    }