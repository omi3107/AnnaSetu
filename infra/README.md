# infra — AWS CDK (Python)

AnnaSetu's AWS base, as code. Region is fixed to `ap-south-1` (D63).

| Stack | Holds |
|---|---|
| `AnnaSetu-<stage>-Data` | DynamoDB `core` (+ Streams, TTL, GSI1–7), `audit` (byActor), `stats`, `connections` (TTL); S3 media bucket (30-day expiry for `audio/`, `tts/`, `transcribe/`) |
| `AnnaSetu-<stage>-Events` | EventBridge bus `annasetu-domain-<stage>`, SQS dead-letter queue, alarm on first dead letter |
| `AnnaSetu-<stage>-Api` | REST API (`/v1`, `GET /health`), WebSocket API (`/v1`: `$connect` authorizer, `subscribe` / `unsubscribe` / `ping`), handler Lambdas (one IAM role each) |

Stages: `dev` (default, data destroyed with the stack) and `demo` (data retained, PITR on, audit table deletion-protected).

## Local checks (no AWS account needed)

```powershell
uv sync
npm ci
uv run pytest
uv run ruff check .
npx cdk synth --quiet
```

`cdk synth` builds the Lambda dependency layer with `uv` (Linux ARM64 wheels from `backend/uv.lock`); no Docker needed. Tests skip that build.

## Deploy — needs the user's OK first

Deploying creates AWS resources and can cost money. Do not run these without the user's explicit approval.

1. Budget alarm is the `Cost` stack (D110): pass your email at deploy (step 5).
2. Sign in: `aws sso login` (or a profile) for the target account; region `ap-south-1`.
3. Once per account/region: `npx cdk bootstrap aws://<account-id>/ap-south-1`
4. Review the change: `npx cdk diff -c stage=dev`
5. Deploy: `npx cdk deploy --all -c stage=dev -c budgetEmail=<your email> -c budgetUsd=50` (keep the email out of git)
6. Check: `curl <RestUrl>health` → `{"status":"ok","stage":"dev"}`. WebSocket URL is the `WebSocketUrl` output (set it as `VITE_WS_URL`).

Until `AuthStack` (Cognito) exists, pass the user pool with `-c userPoolId=<id> -c userPoolClientId=<id>`; without them the WebSocket authorizer denies every connection (fails closed) and the PWA falls back to polling.

### Gemini API key (D111, after deploy)
Speak-to-List uses Google Gemini for the demo. The deploy creates a placeholder secret; set the real key once:
1. Create a key at https://aistudio.google.com (Get API key). Keep it out of git and chat.
2. Find the secret ARN: `aws secretsmanager list-secrets --query "SecretList[?starts_with(Name,'GeminiApiKey')].ARN" --output text`
3. Set it: `aws secretsmanager put-secret-value --secret-id <arn> --secret-string <key>`
4. New Lambda containers read it on first use (within a few minutes, or redeploy to force it).

Tear down dev: `npx cdk destroy --all -c stage=dev` (the media bucket is retained; empty and delete it by hand).
