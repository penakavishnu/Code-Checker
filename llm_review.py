import os
import json
from openai import OpenAI


# API key is now read from the environment -- never hardcode it in source.
# Set it before running, e.g.:
#   export OPENAI_API_KEY="your-key-here"      (macOS/Linux)
#   setx OPENAI_API_KEY "your-key-here"        (Windows)
client = OpenAI(
    api_key=os.environ["OPENAI_API_KEY"]
)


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


def generate_review(changes):

    response = client.responses.create(
        model="gpt-5.4-mini",
        input=[
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": json.dumps(
                    changes,
                    indent=2
                )
            }
        ]
    )

    return response.output_text