"""Apply FeastForward AI add-on from a project root, with backups and anchor checks."""
from pathlib import Path
from datetime import datetime
import re
import shutil
import sys

root = Path.cwd()
payload = Path(__file__).resolve().parent / "payload"
changes = {}

def edit(rel, replacements, marker):
    p = root / rel
    if not p.is_file():
        raise RuntimeError(f"Missing {rel}; run this from the FeastForward project root.")
    text = p.read_text()
    if marker in text:
        print(f"Already installed: {rel}")
        return
    for old, new in replacements:
        if text.count(old) != 1:
            raise RuntimeError(f"Unexpected version of {rel}; expected exactly one anchor: {old[:90]!r}. Nothing changed.")
        text = text.replace(old, new, 1)
    changes[p] = text

def require(rel, marker):
    if marker not in (root / rel).read_text():
        raise RuntimeError(f"{rel} does not have expected Cognito integration: {marker}")

require("backend/main.py", "CognitoIdentityMiddleware")
require("infrastructure/template.yaml", "DefaultAuthorizer: CognitoJwtAuthorizer")
require("infrastructure/template.yaml", "AUTH_MODE: cognito")

edit("backend/main.py", [
    ("from routes.users import router as organisations_router, profile_router", "from routes.users import router as organisations_router, profile_router\nfrom routes.ai_draft import router as ai_draft_router"),
    ("app.include_router(profile_router)", "app.include_router(profile_router)\napp.include_router(ai_draft_router)")
], "app.include_router(ai_draft_router)")

edit("infrastructure/template.yaml", [
    ("          AUTH_MODE: cognito", "          AUTH_MODE: cognito\n          BEDROCK_ENABLED: 'true'\n          BEDROCK_MODEL_ID: 'apac.amazon.nova-lite-v1:0'"),
    ("      Policies:\n        - DynamoDBCrudPolicy:", """      Policies:
        - Statement:
            - Sid: InvokeFeastForwardNovaProfile
              Effect: Allow
              Action: bedrock:InvokeModel
              Resource: !Sub 'arn:${AWS::Partition}:bedrock:${AWS::Region}:${AWS::AccountId}:inference-profile/apac.amazon.nova-lite-v1:0'
            - Sid: InvokeNovaOnlyThroughProfile
              Effect: Allow
              Action: bedrock:InvokeModel
              Resource: !Sub 'arn:${AWS::Partition}:bedrock:*::foundation-model/amazon.nova-lite-v1:0'
              Condition:
                StringEquals:
                  bedrock:InferenceProfileArn: !Sub 'arn:${AWS::Partition}:bedrock:${AWS::Region}:${AWS::AccountId}:inference-profile/apac.amazon.nova-lite-v1:0'
        - DynamoDBCrudPolicy:"""),
    ("      Events:\n        Health:", """      Events:
        AiDraft:
          Type: HttpApi
          Properties:
            ApiId: !Ref FeastForwardHttpApi
            Path: /ai/draft
            Method: POST
            RouteSettings:
              ThrottlingBurstLimit: 2
              ThrottlingRateLimit: 1
        Health:""")
], "Sid: InvokeFeastForwardNovaProfile")

req = root / "backend/requirements.txt"
if not req.is_file():
    raise RuntimeError("Missing backend/requirements.txt")
req_text = req.read_text()
if not re.search(r"(?im)^boto3(?:[<>=!~;\s]|$)", req_text):
    changes[req] = req_text.rstrip() + "\nboto3>=1.35,<2\n"

edit("frontend/src/main.jsx", [
    ("  const [values,setValues]=useState({food_name:", "  const [aiBusy,setAiBusy]=useState(false),[aiError,setAiError]=useState('');\n  const [values,setValues]=useState({food_name:"),
    ("  function extract(){const found=quickDraft(draft);", "  function extract(){setAiError('');const found=quickDraft(draft);"),
    ("  async function submit(e){e.preventDefault();setError('');if(step<2){", """  async function aiExtract(){
    setAiBusy(true);setAiError('');setDraftNotice('');
    try{
      const response=await call('/ai/draft','POST',{description:draft.trim()});
      if(response?.source!=='bedrock'||!response?.draft)throw new Error('Unexpected draft response.');
      const found=Object.fromEntries(Object.entries(response.draft).filter(([k,v])=>['food_name','food_type','servings','city'].includes(k)&&v!=null));
      setValues(v=>{
        const next={...v,...found};
        if(found.servings!=null)next.servings=String(found.servings);
        if(found.city&&found.city.toLowerCase()!==v.city.toLowerCase()){
          next.latitude='';next.longitude='';
        }
        return next;
      });
      setDraftNotice(Object.keys(found).length?'Bedrock draft ready. Verify the extracted fields and enter pickup times and storage details yourself.':'Bedrock found no unambiguous details. Enter the information manually.');
    }catch(e){setAiError(message(e)+' You can use local extraction or continue manually.')}
    finally{setAiBusy(false)}
  }
  async function submit(e){e.preventDefault();setError('');if(aiBusy)return;if(step<2){"""),
    ("<h3>Quick draft</h3><p>Describe the surplus in one sentence.</p>", "<h3>AI donation assistant</h3><p>Describe the surplus in English, Tamil or Hindi. Review the suggested fields.</p>"),
    ('<textarea value={draft} onChange={e=>setDraft(e.target.value)}', '<textarea value={draft} maxLength={1500} disabled={aiBusy} onChange={e=>setDraft(e.target.value)}'),
    ('<div className="quickBottom"><span>Local text extraction · review required</span><button type="button" className="secondary" disabled={!draft.trim()} onClick={extract}>Fill details →</button></div><Alert text={draftNotice} kind="success"/>', '''<div className="quickBottom aiActions"><span>Amazon Bedrock · review required</span><div className="aiButtons"><button type="button" className="secondary" disabled={aiBusy||!draft.trim()} onClick={extract}>Local extraction</button><button type="button" className="primary" disabled={aiBusy||draft.trim().length<3} onClick={aiExtract}>{aiBusy?'Generating…':'✦ Generate AI draft'}</button></div></div><Alert text={aiError}/><Alert text={draftNotice} kind="success"/>'''),
    ("<button type=\"submit\" className=\"primary\" disabled={busy}>{busy?'Publishing…'", "<button type=\"submit\" className=\"primary\" disabled={busy||aiBusy}>{busy?'Publishing…'")
], "async function aiExtract()")

css = root / "frontend/src/style.css"
if not css.is_file():
    raise RuntimeError("Missing frontend/src/style.css")
if ".aiButtons{" not in css.read_text():
    changes[css] = css.read_text() + "\n.aiButtons{display:flex;gap:8px;flex-wrap:wrap;justify-content:flex-end}.aiActions{flex-wrap:wrap;gap:12px}.aiButtons button{white-space:nowrap}@media(max-width:560px){.aiButtons{width:100%;justify-content:stretch}.aiButtons button{flex:1;white-space:normal}}\n"

for file in payload.rglob("*.py"):
    dest=root / file.relative_to(payload)
    if dest.exists() and dest.read_text()!=file.read_text():
        raise RuntimeError(f"Refusing to overwrite existing {dest.relative_to(root)}. Nothing changed.")
    if not dest.exists():
        changes[dest]=file.read_text()

if not changes:
    print("AI add-on already installed.")
    sys.exit(0)

backup=root / ".feastforward-backups" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
for path in changes:
    if path.exists():
        dest=backup / path.relative_to(root)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path,dest)
for path,content in changes.items():
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(content)
    print("Updated",path.relative_to(root))
print("Backups:",backup)
print("Installation complete. Run unit tests and sam build with infrastructure/template.yaml.")
