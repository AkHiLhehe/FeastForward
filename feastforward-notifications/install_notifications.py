"""Install additive notification worker & inbox into existing FeastForward checkout."""
from pathlib import Path
from datetime import datetime
import shutil
import re
root=Path.cwd()
payload=Path(__file__).resolve().parent/"payload"
changes={}

def edit(rel, pairs, marker):
    p=root/rel
    if not p.is_file():raise SystemExit(f"Missing {rel}. Run from FeastForward project root.")
    s=p.read_text()
    if marker in s:
        print("Already installed:",rel);return
    for old,new in pairs:
        if s.count(old)!=1:raise SystemExit(f"Unexpected {rel} anchor: {old[:100]!r}. Nothing changed.")
        s=s.replace(old,new,1)
    changes[p]=s

template=root/"infrastructure/template.yaml"
if not template.exists() or "DefaultAuthorizer: CognitoJwtAuthorizer" not in template.read_text():
    raise SystemExit("Expected Cognito-enabled SAM template. Nothing changed.")
if "CognitoIdentityMiddleware" not in (root/"backend/main.py").read_text():
    raise SystemExit("Expected Cognito backend. Nothing changed.")

edit("backend/main.py",[
    ("from routes.users import router as organisations_router, profile_router","from routes.users import router as organisations_router, profile_router\nfrom routes.notifications import router as notifications_router"),
    ("app.include_router(profile_router)","app.include_router(profile_router)\napp.include_router(notifications_router)")
],"app.include_router(notifications_router)")

edit("infrastructure/template.yaml",[
    ("Resources:\n", """Parameters:
  NotificationOperatorEmail:
    Type: String
    Default: ''
    Description: Optional demo operator email for generic activity messages (requires SNS confirmation).
  ReminderScheduleState:
    Type: String
    Default: ENABLED
    AllowedValues: [ENABLED, DISABLED]
Conditions:
  EnableOperatorEmail: !Not [!Equals [!Ref NotificationOperatorEmail, '']]

Resources:
"""),
    ("""  DonationsTable:
    Type: AWS::Serverless::SimpleTable
    Properties:
      TableName: FeastForward-Donations
      PrimaryKey:
        Name: donation_id
        Type: String""","""  DonationsTable:
    Type: AWS::DynamoDB::Table
    Properties:
      TableName: FeastForward-Donations
      BillingMode: PAY_PER_REQUEST
      AttributeDefinitions:
        - AttributeName: donation_id
          AttributeType: S
      KeySchema:
        - AttributeName: donation_id
          KeyType: HASH
      StreamSpecification:
        StreamViewType: NEW_AND_OLD_IMAGES

  NotificationsTable:
    Type: AWS::DynamoDB::Table
    Properties:
      TableName: FeastForward-Notifications
      BillingMode: PAY_PER_REQUEST
      AttributeDefinitions:
        - AttributeName: organisation_id
          AttributeType: S
        - AttributeName: notification_id
          AttributeType: S
      KeySchema:
        - AttributeName: organisation_id
          KeyType: HASH
        - AttributeName: notification_id
          KeyType: RANGE
      TimeToLiveSpecification:
        AttributeName: expires_at
        Enabled: true

  NotificationOperatorTopic:
    Type: AWS::SNS::Topic
    Properties:
      DisplayName: FeastForward activity

  NotificationOperatorSubscription:
    Type: AWS::SNS::Subscription
    Condition: EnableOperatorEmail
    Properties:
      Protocol: email
      Endpoint: !Ref NotificationOperatorEmail
      TopicArn: !Ref NotificationOperatorTopic"""),
    ("          AUTH_MODE: cognito","          AUTH_MODE: cognito\n          NOTIFICATIONS_TABLE: !Ref NotificationsTable"),
    ("        - DynamoDBCrudPolicy:\n            TableName: !Ref DonationsTable","""        - DynamoDBCrudPolicy:
            TableName: !Ref DonationsTable
        - Statement:
            - Effect: Allow
              Action:
                - dynamodb:Query
                - dynamodb:UpdateItem
              Resource: !GetAtt NotificationsTable.Arn"""),
    ("Outputs:\n","""  NotificationWorker:
    Type: AWS::Serverless::Function
    Properties:
      CodeUri: ../backend/
      Handler: notification_worker.handler
      Runtime: python3.12
      Architectures: [arm64]
      MemorySize: 256
      Timeout: 60
      Environment:
        Variables:
          NOTIFICATIONS_TABLE: !Ref NotificationsTable
          DONATIONS_TABLE: !Ref DonationsTable
          ORGANISATIONS_TABLE: !Ref OrganisationsTable
          OPERATOR_TOPIC: !Ref NotificationOperatorTopic
          OPERATOR_EMAIL_ENABLED: !If [EnableOperatorEmail, 'true', 'false']
      Policies:
        - Statement:
            - Effect: Allow
              Action:
                - dynamodb:PutItem
              Resource: !GetAtt NotificationsTable.Arn
            - Effect: Allow
              Action:
                - dynamodb:Scan
                - dynamodb:GetItem
              Resource:
                - !GetAtt DonationsTable.Arn
                - !GetAtt OrganisationsTable.Arn
            - Effect: Allow
              Action:
                - dynamodb:DescribeStream
                - dynamodb:GetRecords
                - dynamodb:GetShardIterator
                - dynamodb:ListStreams
              Resource: !GetAtt DonationsTable.StreamArn
            - Effect: Allow
              Action: sns:Publish
              Resource: !Ref NotificationOperatorTopic
      Events:
        DonationChanges:
          Type: DynamoDB
          Properties:
            Stream: !GetAtt DonationsTable.StreamArn
            StartingPosition: TRIM_HORIZON
            BatchSize: 5
            FunctionResponseTypes: [ReportBatchItemFailures]
            MaximumRetryAttempts: 3
            MaximumRecordAgeInSeconds: 3600
        DeadlineChecks:
          Type: Schedule
          Properties:
            Schedule: rate(5 minutes)
            State: !Ref ReminderScheduleState

Outputs:
  NotificationsTableName:
    Value: !Ref NotificationsTable
  NotificationWorkerName:
    Value: !Ref NotificationWorker
  NotificationOperatorTopicArn:
    Value: !Ref NotificationOperatorTopic
""")
],"NotificationsTableName:")

edit("frontend/src/main.jsx",[
    ("import './style.css';","import './style.css';\nimport {useNotifications,NotificationBell,NotificationCenter} from './Notifications.jsx';"),
    ("  const personalPath=isDonor?","  const notifications=useNotifications(call,tab==='notifications');\n  const personalPath=isDonor?"),
    ("if(tab==='create')return;let active=true;","if(tab==='create'||tab==='notifications')return;let active=true;"),
    ("['impact','◒','Impact']];","['notifications','♧','Notifications'],['impact','◒','Impact']];"),
    ("impact:'Impact'}[tab]","notifications:'Notifications',impact:'Impact'}[tab]"),
    ('<div className="topRole"><span className="dot"/>{label(profile.role)} account</div></header>', '<div className="topActions"><NotificationBell state={notifications} onClick={()=>navigate(\'notifications\')}/><div className="topRole"><span className="dot"/>{label(profile.role)} account</div></div></header>'),
    ("tab==='impact'?'See the results of completed handoffs.'","tab==='notifications'?'Stay up to date with food rescue activity.':tab==='impact'?'See the results of completed handoffs.'"),
    ("{tab==='overview'&&<><div className=\"welcomeBanner\">", "{tab==='overview'&&<><div className=\"welcomeBanner\">"),
],"import {useNotifications,NotificationBell,NotificationCenter}")
# Insert inbox at top of the existing view ternary, independent of maps/Bedrock installation.
p=root/"frontend/src/main.jsx"
if p in changes:
    s=changes[p]
    anchor="{tab==='map'?(busy?" if "{tab==='map'?(busy?" in s else "{tab==='create'?<DonationForm"
    if s.count(anchor)!=1:raise SystemExit("Unexpected dashboard view anchor. Nothing changed.")
    s=s.replace(anchor,"{tab==='notifications'?<NotificationCenter state={notifications} navigate={navigate} profile={profile}/>:"+anchor[1:],1)
    s=s.replace("['create','impact','map','planner'].includes(tab)","['create','impact','map','planner','notifications'].includes(tab)").replace("['create','impact'].includes(tab)","['create','impact','notifications'].includes(tab)")
    changes[p]=s

req=root/"backend/requirements.txt"
s=req.read_text()
if not re.search(r"(?im)^boto3(?:[<>=!~;\s]|$)",s):changes[req]=s.rstrip()+"\nboto3>=1.35,<2\n"

for f in payload.rglob("*"):
    if f.is_file() and "__pycache__" not in f.parts:
        dest=root/f.relative_to(payload)
        if dest.exists() and dest.read_bytes()!=f.read_bytes():raise SystemExit(f"Refusing to replace {dest.relative_to(root)}. Nothing changed.")
        if not dest.exists():changes[dest]=f.read_text()

if changes:
    backup=root/".feastforward-backups"/datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    for dest in changes:
        if dest.exists():
            copy=backup/dest.relative_to(root)
            copy.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(dest,copy)
    for dest,text in changes.items():
        dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(text)
        print("Updated",dest.relative_to(root))
    print("Backups:",backup)
print("Installation complete. Validate and build SAM with the explicit template file.")
