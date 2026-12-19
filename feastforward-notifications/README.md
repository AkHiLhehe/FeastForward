# FeastForward — event-driven notifications

Installs private in-app notifications using the current Cognito authentication, DynamoDB Streams, a separate Lambda worker, EventBridge scheduled deadline checks, and optional generic operator SNS email. It does not change the existing API mutation path, Bedrock, maps, pickup planner, or frontend .env.

## Install

```bash
cd ~/Downloads/AWS-HACK/FeastForward
unzip -o ~/Downloads/FeastForward_Notifications.zip -d .
python feastforward-notifications/install_notifications.py
STORAGE_BACKEND=sqlite PYTHONPATH=backend python -m unittest discover -s tests -p 'test_notifications.py' -v
```

The installer checks version anchors and backs up modified source files. If an anchor check fails, stop and send the error rather than overwriting files.

## Deploy (Docker running)

```bash
sam validate --template-file infrastructure/template.yaml --region ap-south-1
sam build --use-container --template-file infrastructure/template.yaml --build-dir .aws-sam/notifications-build
grep -nE 'NotificationWorker|NotificationsTable|StreamViewType|DeadlineChecks' .aws-sam/notifications-build/template.yaml
sam deploy --template-file .aws-sam/notifications-build/template.yaml --stack-name feastforward --region ap-south-1 --capabilities CAPABILITY_IAM --resolve-s3 --confirm-changeset
```

Review changes carefully. The existing DonationsTable logical ID, table name FeastForward-Donations, type after SAM transform, primary key and on-demand billing are retained; only Streams are enabled. The new notifications table, worker, SNS topic, event mapping and scheduled rule are added and the API is updated. Stop if CloudFormation proposes deletion or replacement of existing donations, organisations or Cognito resources.

## Test

Restart the frontend (`cd frontend && npm run dev`) and sign in. Publish a NEW synthetic donation. Open Notifications. Wait for the worker to process the stream, or use Refresh. An already-registered compatible NGO should receive a match alert (up to the top 20 eligible NGOs). Claim the donation with the NGO account and confirm collection/distribution; both parties receive status alerts. For a reminder, claim a donation whose deadline is within 30 minutes and wait until the next five-minute EventBridge check. Do not actually collect expired food.

The stream sees new mutations after deployment, not the entire historical table.

## Optional operator email

Private in-app alerts are the default, and no email subscription is created unless you pass a real consenting operator address as the CloudFormation parameter NotificationOperatorEmail (and the recipient confirms the SNS subscription). In a later deployment, you can add `--parameter-overrides NotificationOperatorEmail=YOUR_EMAIL ReminderScheduleState=ENABLED` to the deploy command, replacing YOUR_EMAIL locally. This sends generic activity messages only, not organisation-specific data or deadline reminders. It is not per-user email or SMS delivery. Leaving the parameter empty keeps emails disabled. Never enter another person's address without consent.

## Operational notes

- Worker consumes committed inserts/status changes via DynamoDB Streams. EventBridge runs reminders every 5 minutes (can be disabled using ReminderScheduleState=DISABLED). Conditional notification writes suppress duplicate alerts, including scheduled reminders. IAM policies restrict data operations, and notification API derives partition key from verified Cognito claims, not the client header.
- Inbox polls while visible approximately every minute; users can refresh and mark items read. Latest 50 alerts only by default; 30-day retention via DynamoDB TTL. No notification guarantees or exactly-once email; worker retries are bounded, so delivery can be delayed/lost on persistent failures. Production should add failure destinations, alarms, indexed queries, recipient-level preference management and paginated inbox.
- Matching/reminder scans cover small demo datasets (up to 2,000 scanned items per run, 20 recipients per match). Scheduled checks incur recurring AWS usage and may consume credits; this is not a hard spending limit. Disable reminders or tear down demo resources when no longer needed without deleting existing business data.
- Five notification tests plus six existing Bedrock mock tests succeeded. React production build and mock browser notification inbox/read/filter tests passed, and YAML syntax and preservation checks passed. Live SAM validation, change-set review and deployment have not been run in your AWS account.
