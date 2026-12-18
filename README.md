# FeastForward

# FeastForward

FeastForward is a food redistribution platform that connects food donors with NGOs through an eligibility-based matching system.

## Prerequisites

- Python 3.10 or later
- Git
- pip

## 1. Clone the Repository

```bash
git clone https://github.com/AkHiLhehe/FeastForward.git
cd FeastForward
```

## 2. Create a Virtual Environment

**Windows (PowerShell):**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

## 3. Install Dependencies

From the project root:

```bash
pip install -r backend/requirements.txt
```

## 4. Run the Backend

```bash
cd backend
python -m uvicorn main:app --reload
```

The backend will start at:

- API: http://127.0.0.1:8000
- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc

Open Swagger UI to interact with and test the API endpoints.

The repository includes a SQLite database containing development data, so you can explore the existing records without running the seed script again.

## 5. What You Can Test

Using Swagger UI (`/docs`), you can explore the following functionality:

| Feature | Endpoint | What to test |
|---|---|---|
| List donations | `GET /donations` | View available donations |
| Create donation | `POST /donations` | Create a new food donation |
| Get donation details | `GET /donations/{id}` | Retrieve a donation by ID |
| Find NGO matches | `GET /donations/{id}/matches` | View eligible NGO recommendations |
| Claim donation | `POST /donations/{id}/claim` | Claim an available donation |
| Update donation status | `POST /donations/{id}/status` | Move a donation through its lifecycle |
| View pickups | `GET /pickups` | View NGO pickup history |
| View impact statistics | `GET /stats/` | View completed donations and distributed servings |

### Suggested Testing Flow

1. Retrieve existing donations using `GET /donations`.
2. Select an available donation.
3. Retrieve its eligible NGO recommendations.
4. Claim the donation using an eligible NGO ID.
5. Update its status from `CLAIMED` to `COLLECTED`.
6. Update its status from `COLLECTED` to `DISTRIBUTED`.
7. Record the actual number of servings distributed.
8. Check `GET /pickups` and `GET /stats/` to verify the results.

You can also test:
- Whether an NGO with insufficient capacity is excluded from matching.
- Whether incompatible food categories are filtered out.
- Whether two NGOs attempting to claim the same donation are prevented from claiming it twice.
- Whether invalid donation status transitions are rejected.
- Whether distributed servings are reflected correctly in the impact statistics.

**Note:** Use a newly created donation for lifecycle testing if the existing demo donation has already been distributed.

## 6. Run Automated Tests

Stop the server if it is running and return to the project root.

**Windows (PowerShell):**

```powershell
$env:PYTHONPATH="backend"
python -m pytest -v
```

**macOS / Linux:**

```bash
PYTHONPATH=backend python -m pytest -v
```

The test suite covers:

- Donation claiming and duplicate claim prevention.
- NGO matching and eligibility.
- Donation status transitions.
- NGO pickup history.

## Current Implementation

The current version provides a working FastAPI backend with SQLite persistence and automated tests.

Frontend development, Cognito authentication, DynamoDB integration and AWS deployment are still in progress.
