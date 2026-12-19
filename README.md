# FeastForward

**Rescue surplus. Share warmth.**

An AWS-powered food redistribution platform that connects food donors with NGOs to recover surplus meals, coordinate timely pickups, and track distribution — with a dedicated winter relief experience.

![React](https://img.shields.io/badge/React-18-61DAFB?style=flat-square&logo=react&logoColor=black)
![FastAPI](https://img.shields.io/badge/FastAPI-Python-009688?style=flat-square&logo=fastapi&logoColor=white)
![AWS](https://img.shields.io/badge/AWS-Serverless-FF9900?style=flat-square&logo=amazonaws&logoColor=white)
![DynamoDB](https://img.shields.io/badge/DynamoDB-Database-4053D6?style=flat-square)
![Amazon Bedrock](https://img.shields.io/badge/Amazon_Bedrock-Nova_Lite-172B4D?style=flat-square)
![Leaflet](https://img.shields.io/badge/Leaflet-Maps-199900?style=flat-square&logo=leaflet&logoColor=white)

> Built for a winter-themed AWS hackathon. FeastForward is an MVP, not an emergency-response dispatch system or an assurance of food safety.

## The problem

Restaurants, caterers, weddings, hotels and community kitchens frequently have edible surplus, while aid organisations need timely, reliable access to meals. Coordination is often manual: donors must find a suitable NGO, confirm its capacity, agree on a pickup point, and arrange collection before the food's declared pickup deadline.

Winter adds a further opportunity to prioritise organisations supporting vulnerable communities. FeastForward brings the entire coordination process into one workspace instead of leaving it to disconnected phone calls, spreadsheets and messaging groups.

## What FeastForward does

| For food donors | For NGOs |
| --- | --- |
| Describe and publish confirmed surplus | Discover nearby compatible donations |
| Find ranked, eligible receiving organisations | Set capacity, radius, accepted categories and availability |
| Search an address and confirm the pickup pin | Claim available donations and plan collection |
| View historical listing forecasts | Coordinate private contact with donors |
| Explore winter-aware recommendations | Confirm collection and distribution |

### Core features

- **Role-based dashboards:** Cognito sign-up, email verification, sign-in and editable donor/NGO profiles.
- **Intelligent matching:** filters by category, capacity, collection radius, availability and deadlines; ranks eligible NGOs with explainable scores.
- **AI-assisted donation drafting:** Amazon Bedrock with Nova Lite can extract explicitly stated information from a description. The user reviews and completes the draft before publishing. A labelled local rule-based extractor is available when Bedrock is unavailable.
- **Interactive maps:** Leaflet maps with address-first search, selectable search results, GPS and manual pin placement. Geoapify geocoding can be configured for address lookup.
- **Pickup planner:** finds a deadline- and load-feasible sequence of selected, claimed pickups using subset dynamic programming. Distance and travel times are approximate, not road navigation.
- **Winter Relief:** weather-aware ranking for eligible NGOs that opt into winter relief, seasonal impact summaries and a clearly labelled simulated scenario.
- **Private pickup contact:** the donor and claiming NGO can mutually opt in to share their verified account email. Contact data is scoped to the active pickup, revocable and expires after seven days.
- **Notifications:** donation lifecycle alerts and deadline reminders through a DynamoDB Streams-triggered and scheduled Lambda worker. Optional SNS operator notifications are separate from private contact sharing.
- **Predictive analytics:** seven-day forecasts of posted serving volumes using a transparent statistical baseline and temporal validation when enough history is available.
- **Impact tracking:** track listing, claim, collection and reported distribution, without inventing beneficiaries or environmental savings.

## How it works

1. **Register** as a donor or receiving organisation (NGO). NGOs configure their food preferences, capacity and collection area.
2. **Publish** a donation with confirmed servings, food category, preparation time, pickup deadline, storage information and a public pickup location.
3. **Match and claim.** The matching service identifies eligible NGOs. An NGO claims a compatible available batch; a conditional write is designed to prevent competing claims on the same donation.
4. **Coordinate collection.** Review the map and estimated pickup plan; optionally exchange verified emails through mutual consent.
5. **Collect and distribute.** Confirm collection and distribution in the dashboard. Reported servings feed impact summaries.

```mermaid
flowchart LR
    A[Donor publishes surplus] --> B[Eligibility and ranking]
    B --> C[NGO claims batch]
    C --> D[Pickup coordination]
    D --> E[Collection confirmed]
    E --> F[Distribution reported]
    F --> G[Impact dashboard]
```

## The winter theme

FeastForward's Polar interface and Winter Relief workspace are designed around the idea of sharing warmth through timely food redistribution.

- Live weather observations and daily minimum forecasts from Open-Meteo provide local context.
- A configurable-in-code cold threshold of 18°C enables a preference for eligible NGOs that opt into winter relief. This is a hackathon heuristic, not a medical or emergency-risk threshold.
- The seasonal dashboard summarises reported distributions associated with winter-season listings.
- Christmas, New Year and the Pongal planning window are surfaced as planning reminders.
- Live, unavailable and simulated weather states are distinguished. Weather does not override basic matching eligibility or verify food safety.

## Technical approach

### Matching and allocation

A donation is eligible for an NGO only when the listing is available and unexpired, the NGO accepts the food category, its declared capacity can handle the whole batch, it is available and the donor location is inside its collection radius.

The current ranking is based on normalised scores:

```text
match_score = 0.50 × urgency
            + 0.30 × proximity
            + 0.20 × capacity_fit
```

Haversine distance is used for geographic proximity. Urgency is shared across NGOs for a given donation; proximity and capacity fit differentiate candidate rankings. In the winter workspace, opt-in winter relief preference can modify the ranking without changing eligibility.

**Current limitation:** the standard lifecycle supports one NGO per donation. Aggregate NGO capacity is not reserved across multiple claims. Multi-NGO allocation recommendations are planned, not implemented as transactional split claims.

### Intelligent pickup planning

The planner considers up to ten selected claimed pickups, vehicle capacity, pickup deadlines, NGO availability, assumed travel speed and handling time. A subset dynamic-programming search returns a feasible sequence and explains excluded pickups. All travel distances and times are estimates based on straight-line distances.

### AI and forecasting

| Component | Approach |
| --- | --- |
| Donation assistant | Bedrock Converse API with Amazon Nova Lite (APAC inference profile); structured draft schema, validation and human review |
| Fallback extraction | Local deterministic rules, explicitly identified as non-generative-AI |
| Historical forecast | Trailing 28-day mean versus weekday means with shrinkage |
| Validation | Rolling-origin validation, separate seven-day holdout, mean absolute error (MAE) |
| Data requirements | At least 35 completed calendar days and eight active posting days in the observation window |

The forecast estimates **posted servings**, not the amount of unreported or future actual food waste. Synthetic history is available in a labelled demonstration mode and is not evidence of real-world accuracy. A true event-driven planning experience for new donors is on the roadmap.

## Architecture

```mermaid
flowchart TD
    U[Donor and NGO browsers] --> H[AWS Amplify Hosting]
    H --> R[React and Vite frontend]
    R --> C[Amazon Cognito]
    C -. Access token .-> R
    R -->|JWT protected HTTPS API| A[Amazon API Gateway HTTP API]
    A --> L[AWS Lambda - FastAPI]
    L --> D[(Amazon DynamoDB)]
    L --> B[Amazon Bedrock - Nova Lite]
    L --> W[Open-Meteo]
    R --> G[Leaflet / Geoapify geocoding]
    D -->|Donation stream| N[Notification Lambda]
    E[EventBridge schedule] --> N
    N --> D
    N --> S[Amazon SNS - optional operator alerts]
```

The cloud deployment is defined with AWS SAM. The React frontend is hosted separately from the serverless backend. The API uses API Gateway's Cognito JWT authorizer and derives the organisation identity from verified access-token claims. The local backend uses SQLite for development and tests.

### Technology stack

| Layer | Technology |
| --- | --- |
| Frontend | React 18, Vite, JavaScript, CSS, Leaflet |
| API | Python 3.12, FastAPI, Pydantic |
| Compute & API | AWS Lambda, Amazon API Gateway |
| Authentication | Amazon Cognito, AWS Amplify client |
| Persistence | Amazon DynamoDB (cloud), SQLite (local) |
| Generative AI | Amazon Bedrock, Amazon Nova Lite |
| Event-driven processing | DynamoDB Streams, EventBridge, Lambda, optional SNS |
| Mapping & weather | Leaflet, OpenStreetMap, Geoapify, Open-Meteo |
| Hosting & IaC | AWS Amplify Hosting, AWS SAM, CloudFormation |
| Testing | Python unittest, Node.js test runner |

## Project structure

```text
FeastForward/
├── backend/
│   ├── main.py                     # FastAPI application and routers
│   ├── auth.py                     # Cognito identity middleware
│   ├── handler.py                  # Lambda entry point
│   ├── notification_worker.py      # Stream and scheduled notifications
│   ├── database/                   # SQLite / DynamoDB data access
│   ├── models/                     # Donation and organisation schemas
│   ├── routes/                     # API endpoints
│   ├── services/
│   │   ├── matching.py
│   │   ├── donation_service.py
│   │   ├── ai_draft.py
│   │   ├── surplus_forecast.py
│   │   ├── winter_relief.py
│   │   ├── notification_store.py
│   │   └── contact_store.py
│   └── requirements.txt
├── frontend/
│   ├── public/                     # Visual assets
│   ├── src/
│   │   ├── main.jsx
│   │   ├── LocationPicker.jsx
│   │   ├── MapWorkspace.jsx
│   │   ├── ForecastWorkspace.jsx
│   │   ├── WinterWorkspace.jsx
│   │   ├── PickupContact.jsx
│   │   ├── pickupPlanner.js
│   │   └── polar.css
│   ├── tests/
│   ├── package.json
│   └── .env.example
├── infrastructure/
│   └── template.yaml               # AWS SAM resource definitions
├── tests/                          # Backend feature tests
└── README.md
```

## Getting started

### Prerequisites

- Python 3.12
- Node.js 20 or later (use a version supported by the installed Vite release), npm
- AWS CLI and SAM CLI, and Docker for container builds (cloud deployment only)
- An AWS account with permissions to access the existing infrastructure (cloud mode)

### 1. Run the local backend

From the project root:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r backend/requirements.txt

STORAGE_BACKEND=sqlite AUTH_MODE=demo PYTHONPATH=backend \
  python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

Open http://127.0.0.1:8000/docs for local API documentation or check http://127.0.0.1:8000/health.

Local demo mode is intended for development and tests only. Its organisation header is not an authentication mechanism. Cognito-specific features require verified cloud identity; use the deployed backend for the complete web experience.

### 2. Configure and run the frontend

The frontend connects to the cloud API and Cognito user pool. If `frontend/.env` already contains working configuration, preserve it. Otherwise copy the example file:

```bash
cd frontend
cp .env.example .env
```

Populate `frontend/.env` using the CloudFormation stack outputs:

```dotenv
VITE_API_URL=https://<api-id>.execute-api.<region>.amazonaws.com
VITE_COGNITO_USER_POOL_ID=<user-pool-id>
VITE_COGNITO_CLIENT_ID=<app-client-id>
VITE_GEOAPIFY_KEY=<origin-restricted-browser-api-key>
```

The Geoapify key is optional; without a configured provider, GPS and manual map coordinates remain available. An alternative HTTPS geocoder compatible with the expected response format can be configured with `VITE_GEOCODER_URL`.

Retrieve existing deployment outputs with an authenticated AWS CLI:

```bash
aws cloudformation describe-stacks \
  --stack-name feastforward --region ap-south-1 \
  --query 'Stacks[0].Outputs' --output table --no-cli-pager
```

Then start the web app from `frontend/`:

```bash
npm ci
npm run dev
```

Open http://localhost:5173. Register separate donor and NGO test accounts to exercise both workflows.

> Vite embeds its environment variables in the browser build. Never place AWS access keys, passwords or server-side secrets in frontend configuration; restrict the geocoder browser key to approved origins and do not commit `.env`.

## Deploy to AWS

The project uses the existing `feastforward` CloudFormation stack in `ap-south-1` (Mumbai).

**Before deploying:** confirm you are working from the current Git checkout. Older source bundles included placeholder Lambda handlers and incomplete DynamoDB bootstrapping. Verify that the actual `backend/handler.py` invokes FastAPI, the cloud store selects DynamoDB, and all runtime dependencies are in `backend/requirements.txt`. Do not replace a working deployment with an older bundle.

### Backend

From the repository root:

```bash
sam validate --template-file infrastructure/template.yaml
sam build --use-container --template-file infrastructure/template.yaml

sam deploy \
  --template-file .aws-sam/build/template.yaml \
  --stack-name feastforward \
  --region ap-south-1 \
  --capabilities CAPABILITY_IAM \
  --resolve-s3 \
  --confirm-changeset
```

Review the CloudFormation changeset, preserve the Cognito pool and existing tables, and confirm `/health` and authenticated routes after deployment. Ensure API Gateway's CORS allowlist and the Lambda `CORS_ORIGINS` variable include your actual Amplify HTTPS origin and any custom domain.

Bedrock invocation depends on the AWS account's service access and quotas. Nova Lite was configured, but inference access was blocked in the hackathon account during earlier testing. The application is designed to degrade gracefully to local extraction.

### Frontend (Amplify Hosting)

Build with the correct production environment:

```bash
cd frontend
npm ci
npm run build
(cd dist && zip -r ../../feastforward-web.zip .)
```

Upload `feastforward-web.zip` to the existing Amplify production branch using **Deploy updates**. Ensure `index.html` is at the ZIP root. Retest login, address search, protected API requests, and the donor/NGO workflow on the deployed URL.

## API overview

Most business endpoints require a Cognito access token in cloud mode. The organisation identity is derived by the backend, not trusted from arbitrary client headers.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/health` | Public service health |
| POST | `/organisations` | Register organisation |
| GET / POST | `/profile` | Read or update own profile |
| GET / POST | `/donations/` | List or publish donations |
| GET | `/donations/{id}/matches` | Ranked NGO matches |
| POST | `/donations/{id}/claim` | Claim a donation |
| POST | `/donations/{id}/status` | Record lifecycle transition |
| GET | `/pickups/` | NGO pickup list |
| GET | `/stats/` | Impact statistics |
| POST | `/ai/draft` | Generate structured draft |
| GET | `/analytics/forecast` | Donor-specific historical forecast |
| GET | `/winter/overview` | Winter relief overview |
| GET | `/winter/matches/{id}` | Winter-aware matching |
| GET | `/notifications` | User notifications |
| POST | `/notifications/{id}/read` | Mark notification read |
| GET / POST | `/contacts/{id}` | Retrieve or update consent for private pickup contact |

## Testing

From the project root:

```bash
STORAGE_BACKEND=sqlite PYTHONPATH=backend \
  python -m unittest discover -s tests -v

# Legacy backend suite, if present
STORAGE_BACKEND=sqlite PYTHONPATH=backend \
  python -m unittest discover -s backend/tests -v

cd frontend
node --test tests/*.test.js
npm run build
```

Latest checks on the reconstructed development source:

| Check | Result |
| --- | ---: |
| Backend add-on tests | 37 passed |
| Legacy backend tests | 7 passed |
| JavaScript tests | 11 passed |
| Vite production build | Passed |

These are local development results, not a claim of complete production, security or live AWS validation. Run the suites again against the current Git branch before release.

## Roadmap

The core workflow is implemented in the hackathon development source. The next milestones are:

- [ ] **Event-first surplus planning:** donor-entered event size and surplus assumptions, with low/base/high scenarios for planning before a donation is confirmed.
- [ ] **Rescue Command Centre:** identify at-risk listings, explain matching failures and propose capacity-aware multi-NGO allocations. Initial recommendations will be read-only, not reserved or dispatched allocations.
- [ ] **Capacity and privacy hardening:** cumulative commitment accounting, minimal API response fields, contact refresh and additional authorisation checks.
- [ ] **Improved forecasting:** separate the current day's observed totals, clearly label future listed-volume estimates and add model details progressively as valid data accumulates.
- [ ] **Road-based routing:** replace approximate transit estimates with validated travel times when a routing provider is configured.
- [ ] **Production scaling:** indexed database queries, operational monitoring, rate limiting and verified partner onboarding.

## Responsible use

FeastForward is designed for coordination, not automated food-safety decisions. Donors and receiving organisations must verify food condition, handling/storage requirements, pickup feasibility and recipient suitability. Roles in the hackathon version are self-selected; partner verification and production-grade privacy controls require further work. Use synthetic test records during demonstrations and protect personal information.

---

**FeastForward — technology that helps surplus food become meaningful community support.**
