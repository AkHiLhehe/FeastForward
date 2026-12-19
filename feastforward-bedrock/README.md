# FeastForward — Amazon Bedrock AI draft integration

This add-on updates the existing FeastForward Cognito backend and redesigned React frontend. It does not replace your database, authentication, .env, or other source files. Run the installer from the root of the project, not from its own directory; it checks expected anchors, backs up affected existing files, and can be rerun.

## Install on your Mac

```bash
cd ~/Downloads/AWS-HACK/FeastForward
unzip -o ~/Downloads/FeastForward_Bedrock_Integration.zip -d .
python feastforward-bedrock/install_bedrock.py
```

If any anchor check fails, stop and report the error. Do not overwrite the entire project.

## Run the new tests

```bash
STORAGE_BACKEND=sqlite PYTHONPATH=backend python -m unittest discover -s tests -p 'test_ai_draft.py' -v
```

These tests mock the provider and verify schema rejection, missing data, authentication, donor-only access and provider failures.

## Deploy the existing stack

Ensure Docker is running. Build from the explicit source template into a NEW build directory, and deploy the explicit built template:

```bash
sam validate --template-file infrastructure/template.yaml --region ap-south-1
sam build --use-container --template-file infrastructure/template.yaml --build-dir .aws-sam/bedrock-build
grep -nE 'BEDROCK_MODEL_ID|AiDraft|InvokeFeastForwardNovaProfile' .aws-sam/bedrock-build/template.yaml
sam deploy --template-file .aws-sam/bedrock-build/template.yaml --stack-name feastforward --region ap-south-1 --capabilities CAPABILITY_IAM --resolve-s3 --confirm-changeset
```

Review the changeset. It should update the existing Lambda, IAM policy and HTTP API/stage and add the new AI route and permission as needed. Do not approve unexpected deletion/replacement of data tables or Cognito resources.

## Restart frontend

```bash
cd frontend
npm run dev
```

Open localhost:5173, sign in as an existing donor and select New donation. Try the AI assistant with synthetic text. When Bedrock is unavailable, use Local extraction or enter fields manually. The model will not create donations or infer food safety, pickup deadlines, or coordinates. If the pickup city changes, confirm the coordinates manually. Do not include personal or confidential information in the draft description. Bedrock APAC cross-Region inference may process requests outside India.

## Implementation and limits

- POST /ai/draft uses Cognito-authenticated donor identity; unauthenticated or non-donor calls are rejected.
- Uses Nova Lite via the APAC inference profile, with the scoped InvokeModel policy and route-level throttling (one request/sec, burst two; best effort and not a hard spending cap).
- Limits description to 1500 characters and output to 256 tokens, uses no automatic retry.
- No database write, secret or model key is needed. A donor must confirm all details before publishing. Prompting and JSON schema validation cannot guarantee factual accuracy; review AI suggestions.
- English, Tamil and Hindi descriptions are accepted; real multilingual quality depends on the model. Model inference is billed according to AWS terms and may consume credits. No paid-plan upgrade is required by the installer; actual Free Plan access may vary.
- Local extraction remains rule-based, not a model.
- Six new mocked backend tests, YAML syntax checks, frontend production build and mocked UI flow passed. Live AWS verification, SAM CLI validation, deployment, real inference and multilingual quality require your AWS account.
