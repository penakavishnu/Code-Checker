import os
import json
from openai import OpenAI


client = OpenAI(
    api_key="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"
)


SYSTEM_PROMPT = """
You are a Senior AWS Data Engineer.

Compare two versions of PySpark code changes.

Your goal is to determine which version is more efficient.

Analyze:
- Spark performance
- Shuffle impact
- Memory usage
- AWS Glue execution cost
- Data correctness impact

Return:
Change:
What changed between the two versions.

Better Version:
Old / New / Cannot determine

Reason:
Why one version is more efficient

Risk:
Low / Medium / High

Recommendation:
Action to take

Keep the response concise.
Limit response to 150 words.
Use bullet points.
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