# Code-Checker — AI-Assisted Code Change Review

![Python](https://img.shields.io/badge/python-3.13-blue?logo=python&logoColor=white)
![AWS Lambda](https://img.shields.io/badge/AWS-Lambda-FF9900?logo=awslambda&logoColor=white)
![License](https://img.shields.io/badge/license-unlicensed-lightgrey)
![Status](https://img.shields.io/badge/status-working%20POC-success)

Automated pull request review that reasons about *what a diff actually does*, not just what it says — flagging the kind of small, easy-to-miss changes (a write mode flipped, a filter widened, a join type changed) that quietly cause data loss, slow queries, or duplicate records in production.

Every PR gets a risk-tiered, AI-generated review posted automatically as a comment, stored as a durable audit record, and escalated by email when something genuinely dangerous is found — with no manual step required.

![Pipeline flow](docs/images/pipeline_flow.gif)

![Architecture](docs/images/architecture.png)

## Why

Manual code review quality depends on who's reviewing and how much context they have. A change like `.mode("append")` → `.mode("overwrite")` reads as a harmless one-line diff, but it can silently delete an entire dataset the next time the job runs. This tool runs the same check, consistently, on every PR, regardless of who opens or reviews it.

## What it does

- Diffs the changed code on every PR (`opened`, `synchronize`, `reopened`)
- Sends the diff — and only the diff, never the full repo or file — to an LLM for reasoning
- Classifies each change as **Low / Medium / High** risk, based on whether the harm is automatic and irreversible or merely conditional
- Posts the review as a PR comment
- Stores every review as a JSON report in S3 (an audit trail that outlives the PR itself)
- Sends an immediate email alert — only for High-risk findings, so it doesn't depend on someone noticing a comment

## How it works

```
Developer commits code
        │
        ▼
   GitHub PR (pull_request event)
        │
        ▼
   Webhook → API Gateway → AWS Lambda
        │
        ├─→ GitHub API      (fetch diff, post comment)
        ├─→ OpenAI API      (risk-tiered review)
        ├─→ S3              (durable report, JSON)
        └─→ SNS             (email, High risk only)
```

1. GitHub sends a `pull_request` webhook event to an API Gateway HTTP endpoint.
2. API Gateway triggers a Lambda function.
3. Lambda verifies the webhook's HMAC signature, then fetches the PR's diff via the GitHub API.
4. The diff is sent to an LLM with a risk-calibrated system prompt — the model infers the relevant risk dimension itself (data correctness, performance, security, cost) rather than applying a fixed checklist.
5. The review is posted as a PR comment and stored as a JSON report in S3.
6. If any file is flagged **High** risk, an SNS email alert fires immediately.

Diff-only input is deliberate: it keeps cost, latency, and noise low, and mirrors how production code-review tools scope their context.

## Risk calibration

![Risk tiers and alerting](docs/images/risk_tiers.png)

| Risk | Meaning | Triggers email |
|---|---|---|
| **High** | Irreversible harm (data loss, security exposure, financial/reporting corruption) that happens automatically, the very next time the code runs | ✅ |
| **Medium** | Real risk, but conditional on something outside the diff (a rerun, a retry, a specific upstream state) | ❌ |
| **Low** | No meaningful risk — a genuine improvement or a stylistic/performance tradeoff | ❌ |

## Repository layout

| File | Purpose |
|---|---|
| `lambda_function.py` | Entry point — webhook signature verification, event filtering, orchestration |
| `github_helper.py` | GitHub API integration: fetch diffs, post PR comments, write S3 reports |
| `llm_review.py` | Calls the LLM with the risk-calibrated review prompt |
| `language_detect.py` | Maps file extensions to language names for the review prompt |
| `github_diff_checker.py` | Manual CLI tool — run a review against any `owner repo base_sha head_sha` without a live webhook |
| `sample_job.py` | Sample AWS Glue/Spark job used as a test fixture |
| `requirements.txt` | Python dependencies (`requests`) |

## AWS services used

| Service | Role | Why |
|---|---|---|
| **Lambda** | Runs the review logic on every PR event | Serverless, scales automatically, generous free tier |
| **API Gateway** | Public HTTP endpoint for GitHub's webhook | Standard, low-cost way to expose Lambda to an external webhook |
| **Parameter Store** | Stores the OpenAI key, GitHub token, webhook secret | Encrypted secret storage with no per-secret charge |
| **S3** | Stores every review as a JSON report, keyed by run ID | Durable system of record — a PR comment disappears when the PR closes |
| **SNS** | Sends email only for High-risk findings | A High-risk finding shouldn't depend on someone noticing a PR comment |
| **IAM** | Least-privilege access for Lambda to the above | Required for secure service-to-service access |

Not AWS: the **GitHub API** fetches diffs and posts comments; the **OpenAI API** is the reasoning engine (Bedrock was the original AWS-native plan — see Future Scope).

## Setup

![Setup flow](docs/images/setup_flow.png)

### 1. AWS resources

Create: a Lambda function, an API Gateway HTTP endpoint (routed to the Lambda), an S3 bucket for reports, an SNS topic for High-risk alerts, and an IAM role granting the Lambda least-privilege access to Parameter Store, the S3 bucket, and the SNS topic.

### 2. Parameter Store (SecureString values)

| Parameter | Purpose |
|---|---|
| `/code-checker/GITHUB_TOKEN` | Fine-grained PAT with repo access + read/write on Contents and PR comments |
| `/code-checker/GITHUB_WEBHOOK_SECRET` | Shared secret for HMAC signature verification |
| `/code-checker/OPENAI_API_KEY` | LLM API key |

### 3. Lambda environment variables

| Variable | Purpose |
|---|---|
| `HIGH_RISK_TOPIC_ARN` | SNS topic ARN for High-risk alerts |
| `REPORTS_BUCKET` | S3 bucket name for stored reports |
| `PARAM_PREFIX` | Parameter Store path prefix (`/code-checker/`) |

### 4. Per-repo webhook

Every repo you want reviewed needs its own webhook, but they all share the same secret and the same Lambda — no per-repo AWS resources needed:

1. Repo → **Settings → Webhooks → Add webhook**
2. Payload URL: your API Gateway endpoint
3. Content type: `application/json`
4. Secret: the value in `/code-checker/GITHUB_WEBHOOK_SECRET`
5. Events: **Pull requests** only
6. Confirm the delivery shows a green checkmark under Recent Deliveries

### 5. Deploying code changes

Build the deployment package for Lambda's platform explicitly — a local `pip install` on Windows pulls Windows-only binaries that won't run on Lambda's Linux runtime:

```bash
pip install -r requirements.txt -t deploy_build --platform manylinux2014_x86_64 --only-binary=:all: --python-version 3.13
```

Copy `lambda_function.py`, `github_helper.py`, `language_detect.py`, and `llm_review.py` into `deploy_build/`, zip its contents, and upload via the Lambda console's **Upload from → .zip file**. IDE "Deploy" buttons can silently drop dependencies — verify the deployed package still contains `requests/`, `urllib3/`, `idna/`, and `certifi/` after any deploy.

## Validation

Testing focused on scenarios reconstructed from real production incidents, not synthetic examples:

- **Data safety and correctness** — a write mode flipped from `append` to `overwrite`, a join changed from inner to left, a filter widened to include additional records. The tool correctly named the same underlying mechanism as the real incident in each case (historical data replaced, unmatched records appearing downstream, duplicates reaching reporting tables).
- **Performance and cost** — partitioning removed from a write, a broadcast join hint removed. The tool correctly named the resulting full table scans and unplanned shuffle.
- **Ambiguous business logic** — a filter threshold change with no single right answer. The tool correctly declined to force a verdict rather than guess at business intent.
- **Cross-repo, end-to-end** — validated against a second, independent repository: all three risk tiers (Low/Medium/High) correctly classified on real PRs, with SNS alerting firing only on the High-risk case.

Result: 8/8 directionally correct in initial testing (5 reconstructed from real incidents), plus multiple live, end-to-end webhook-triggered runs across two repositories.

## Known limitations

- **Diff-only** — a change whose impact depends on code outside the diff (e.g. an upstream watermark filter, a retry policy) won't be caught unless that context is included in the diff itself.
- **Reasons, doesn't execute** — conclusions are inferred from reading the diff, not measured by running the code.
- **Config outside Git is invisible** — console-configured job parameters aren't visible to the tool.
- **Risk detection for alerts is a text-based heuristic** — a case-insensitive regex on the model's own `Risk:` output, not a strict machine-readable field.
- **LLM output isn't perfectly deterministic** — an explicit calibration rubric in the prompt (what separates "automatic, irreversible harm" from "conditional risk") significantly reduces, but doesn't eliminate, run-to-run variance in borderline cases.

## Future scope

- Migrate the LLM call from OpenAI to Amazon Bedrock — keeps everything AWS-native, consolidates billing
- Auto-fix suggestions — propose an actual patch alongside the verdict
- Trend dashboard built on the existing S3 report history
- Roll out to additional repositories (same webhook + Lambda, repeated per repo)
- Cost estimation — tie flagged changes to an estimated cloud cost delta
- Multi-language support beyond Python (Java, Scala, SQL, Terraform)

## License

Add a license of your choice before making broader use of this repository.
