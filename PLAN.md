# FeastForward — 2-day build checklist

## Day 1 — Working end-to-end backend and basic UI

- [ ] Create React + Vite frontend and install styling dependencies.
- [ ] Configure AWS SAM and deploy a health-check endpoint.
- [ ] Create DynamoDB users and donations tables with required indexes.
- [ ] Configure Cognito donor/NGO roles and authenticated API access.
- [ ] Implement donation create, list and detail operations.
- [ ] Implement NGO eligibility filters and weighted match ranking.
- [ ] Implement conditional claim operation to prevent duplicate claims.
- [ ] Build basic donor and NGO dashboards.
- [ ] Test the complete donation -> match -> claim flow.

## Day 2 — Integration, reliability and submission

- [ ] Complete sign-in and role-based frontend navigation.
- [ ] Add donation tracking and valid status transitions.
- [ ] Add impact counters based on confirmed distributions.
- [ ] Deploy frontend using Amplify.
- [ ] Test expired donations, insufficient capacity and concurrent claims.
- [ ] Add loading, empty, validation and API error states.
- [ ] Add realistic demo data clearly marked as simulated.
- [ ] Update README, architecture and API documentation.
- [ ] Record a short demo showing the live AWS deployment.

## Must-have acceptance criteria

- [ ] A donor can publish a donation.
- [ ] An NGO can see only eligible matches.
- [ ] Two NGOs cannot claim the same donation.
- [ ] Only authorised users can update a donation.
- [ ] Collection and distribution progress is visible.
- [ ] The deployed demo works from a fresh browser session.

## Scope protection

Do not add AI, live maps, route optimisation, chat, payment systems or complex
microservices until every must-have acceptance criterion passes.
