# Architecture notes

## Request flow

Browser -> Amplify-hosted React app -> Cognito sign-in -> API Gateway -> Lambda
-> DynamoDB. Lambda logs and errors are sent to CloudWatch.

## Matching sequence

1. Query candidate donations/NGOs using indexed attributes; avoid full-table scans.
2. Apply hard constraints: active status, deadline, category, distance,
   NGO availability and capacity.
3. Rank eligible candidates using proximity (40%), urgency (35%) and NGO need
   (25%). Treat the score as a prioritisation aid, not a safety assessment.

## Claim safety

Use a DynamoDB conditional update requiring `status = AVAILABLE` and an
unexpired deadline. Return a conflict response if the condition fails. Never
trust a client-supplied NGO identity; derive it from the authenticated identity.

## Lifecycle

AVAILABLE -> CLAIMED -> COLLECTED -> DISTRIBUTED

Additional terminal states: EXPIRED and CANCELLED. Validate transitions in the
backend and record timestamps for each transition.
