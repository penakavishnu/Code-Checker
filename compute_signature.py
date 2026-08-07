import hmac
import hashlib

# Paste your GITHUB_WEBHOOK_SECRET value here, exactly as stored in
# Parameter Store -- watch for accidental leading/trailing spaces.
secret = "330e62724f418c42bc514ab012dc84e5ab42d8810e2e554bd9c8dc4fc629cb55"

body = '{"action": "opened"}'

signature = "sha256=" + hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()

print("Signature:", signature)
print("Body used:", body)