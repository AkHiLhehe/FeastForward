# API plan

| Method | Route | Purpose |
|---|---|---|
| GET | `/profile` | Get the signed-in user's profile |
| PUT | `/profile` | Create/update profile details |
| POST | `/donations` | Create a donation |
| GET | `/donations/mine` | List the user's donations or claims |
| GET | `/donations/matches` | List eligible, ranked donations for an NGO |
| GET | `/donations/{id}` | Get donation details |
| POST | `/donations/{id}/claim` | Atomically claim a donation |
| PATCH | `/donations/{id}/status` | Advance an allowed lifecycle state |

All routes except health checks must authenticate the user and enforce role and
ownership checks on the backend. Add pagination to list endpoints.
