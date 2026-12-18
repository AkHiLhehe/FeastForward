# FeastForward

**Share the feast, not the waste.**

A food-rescue platform connecting event organisers, caterers and restaurants
with verified NGO partners who can collect and distribute surplus food.

## MVP workflow

1. A donor signs in and creates a donation with quantity, food category,
   location, preparation time, storage details and collection deadline.
2. The backend checks eligibility and finds nearby NGOs with matching needs
   and sufficient collection capacity.
3. NGOs see ranked matches and can claim an available donation.
4. A DynamoDB conditional write ensures only one NGO can claim it.
5. The NGO updates collection and distribution status.
6. Donors and partners see the donation's progress and impact.

## Planned AWS architecture

- AWS Amplify: host the React frontend.
- Amazon Cognito: authenticate donors and NGO users.
- Amazon API Gateway: expose HTTPS API routes.
- AWS Lambda: run Python API and matching logic.
- Amazon DynamoDB: store profiles, donations and lifecycle state.
- Amazon CloudWatch: logs, metrics and troubleshooting.
- AWS SAM: define and deploy backend infrastructure.

## Repository layout

- `frontend/` — React application.
- `backend/` — Python Lambda handlers and business logic.
- `infrastructure/` — AWS SAM template.
- `tests/` — automated tests.
- `scripts/` — development and demo-data utilities.
- `docs/` — architecture, API and demo notes.

## Build order

1. Complete donation creation and listing with seeded local/demo data.
2. Implement NGO eligibility filtering and match ranking.
3. Implement atomic donation claiming and lifecycle transitions.
4. Connect Cognito, API Gateway and DynamoDB.
5. Finish donor/NGO dashboards and tracking.
6. Deploy, test edge cases and record the demo.

## Important safety boundary

The platform coordinates food donations; it does not certify food as safe.
Collect preparation, storage and handling information, work with verified
partners, and follow applicable food-safety requirements. Do not use AI to
make food-safety decisions.
