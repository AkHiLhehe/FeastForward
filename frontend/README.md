# FeastForward Web — Redesigned frontend

React + Vite, connected to the existing FastAPI, API Gateway, DynamoDB and Cognito deployment. No additional backend resources are provisioned.

## Local setup

Use Node.js 20 or later. If you already have a working `frontend/.env`, keep it unchanged and run `npm ci` and `npm run dev` inside the frontend folder. Only if no .env exists, run from the FeastForward project root with AWS CLI authenticated:

```bash
CLIENT_ID=$(aws cloudformation describe-stacks --stack-name feastforward --region ap-south-1 --query "Stacks[0].Outputs[?OutputKey=='UserPoolClientId'].OutputValue" --output text)
printf 'VITE_API_URL=https://pxbaig9bbc.execute-api.ap-south-1.amazonaws.com\nVITE_COGNITO_USER_POOL_ID=ap-south-1_o1GcKsqfy\nVITE_COGNITO_CLIENT_ID=%s\n' "$CLIENT_ID" > frontend/.env
cd frontend
npm ci
npm run dev
```

Go to http://localhost:5173. The Vite port is intentionally fixed to match the current API CORS setup.

- Existing Cognito account: log in using the same account as the live smoke test.
- New account: sign up, verify the email, log in, and register a demo organisation.
- Donor: publish a donation, see the ranking of eligible NGOs, and check status.
- NGO: create a separate account, configure capacity and accepted food types, claim a listing, confirm collection and distribution.
- Only Cognito access tokens are sent to the API. No user IDs, passwords or tokens are hardcoded. Amplify handles sessions.
- Roles are self-selected for the hackathon demo; use synthetic organisation and food data.
- The production build is `npm run build`. Before deploying it to Amplify Hosting, add the actual Amplify HTTPS origin to the API Gateway CORS AllowOrigins and Lambda CORS_ORIGINS settings in the SAM template.

The matching scores displayed as /100 are the backend's normalized scores multiplied by 100. The NGO available list is filtered by city; actual eligibility and atomic claims are enforced by the API. Impact statistics are platform-wide.


## What's new

- Responsive cream and forest-green landing page, with an original generated community-kitchen photograph (public/community-kitchen.webp).
- Role-specific overview, guided three-step donation publishing, searchable listings, pickup countdowns, match score breakdowns and progress timelines.
- Quick draft extracts clearly stated food names, categories and servings using local rules; it is not an AI or Bedrock feature. Confirm all details, preparation time and pickup deadline manually.
- NGO compatibility filtering uses approximate straight-line distance and registered profile data. The API determines final eligibility.
- Impact totals are based on reported servings and loaded records, not estimated people or carbon savings.
- The existing deployed backend and authentication configuration are unchanged. No extra AWS resources or credentials required.

The production build was checked, and donor interface workflows were exercised using simulated API responses. The live AWS interaction should be smoke-tested using your own existing account.
