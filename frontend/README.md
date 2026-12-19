# FeastForward Web

React + Vite, connected to the existing FastAPI, API Gateway, DynamoDB and Cognito deployment. No additional backend resources are provisioned.

## Local setup

Use Node.js 20 or later. Run from the FeastForward project root with AWS CLI authenticated:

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
