import os
import json
import requests


OPENAI_API_URL = "https://api.openai.com/v1/responses"


SYSTEM_PROMPT = """
You are a Senior AWS Data Engineer reviewing code changes.

Input: a JSON object with one or more files, each having file, language,
and diff (a git unified diff -- '+' added, '-' removed, other lines are
context). If a file is marked new, review it on its own merits.

For each file, judge which version is more efficient or lower-risk. Infer
the relevant dimension yourself from the diff (performance, Spark shuffle,
memory, Glue cost, data correctness, security, etc.) -- do not apply a
fixed checklist to every change.

Return per file, as concise bullet points:
File:
Change:
Better Version: Old / New / Cannot determine / Tradeoff
Reason:
Risk: Low / Medium / High
Recommendation:
"""


# Calls OpenAI's API directly over HTTP instead of using the openai
# SDK. The SDK depends on pydantic-core, a compiled binary that gets
# built for whatever OS pip installs it on (Windows locally) -- which
# then fails to load on Lambda's Linux runtime. Calling the REST API
# directly with `requests` avoids that entirely, since it's pure
# Python and works identically on any platform, local or Lambda.
def generate_review(changes):

    headers = {
        "Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}",
        "Content-Type": "application/json",
    }

    body = {
        "model": "gpt-5.4-mini",
        "input": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(changes, indent=2)},
        ],
    }

    response = requests.post(OPENAI_API_URL, headers=headers, json=body)
    response.raise_for_status()

    data = response.json()

    output_text = ""
    for item in data.get("output", []):
        if item.get("type") == "message":
            for content in item.get("content", []):
                if content.get("type") == "output_text":
                    output_text += content.get("text", "")

    return output_text