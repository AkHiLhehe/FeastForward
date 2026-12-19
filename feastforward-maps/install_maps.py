"""Patch the existing redesigned frontend; preserve Bedrock and AWS config."""
from pathlib import Path
from datetime import datetime
import shutil

root=Path.cwd()
payload=Path(__file__).resolve().parent/"payload"
changes={}
p=root/"frontend/src/main.jsx"
if not p.is_file():
    raise SystemExit("Run this installer from the FeastForward project root.")
s=p.read_text()
if "from './MapWorkspace.jsx'" not in s:
    def replace(old,new):
        global s
        if s.count(old)!=1:
            raise SystemExit(f"Unexpected frontend version: expected one anchor {old[:100]!r}. No files changed.")
        s=s.replace(old,new,1)
    replace("import './style.css';","import './style.css';\nimport './maps.css';\nimport GeoMap from './GeoMap.jsx';\nimport {MapWorkspace,PlannerWorkspace} from './MapWorkspace.jsx';")
    replace("function DonationForm({profile,onSaved,onCancel}){","function DonationForm({profile,onSaved,onCancel}){\n  const [showPicker,setShowPicker]=useState(false);")
    replace('<p className="hint">Coordinates default to your registered organisation location. Confirm or edit them for this pickup.</p>', '''<div className="coordinatePicker"><button className="secondary" type="button" onClick={()=>setShowPicker(v=>!v)}>{showPicker?'Hide map':'Choose pickup on map'}</button>{showPicker&&<><p className="hint">Click the map to select pickup coordinates. Verify that the city matches.</p><GeoMap base={profile} picked={values} onPick={pos=>setValues(v=>({...v,...pos}))}/></>}</div><p className="hint">Coordinates default to your registered organisation location. Confirm or edit them for this pickup.</p>''')
    replace("tab==='available'||(!isDonor&&tab==='overview')?call(availablePath)", "(tab==='available'||(!isDonor&&['overview','map'].includes(tab)))?call(availablePath)")
    replace("setRows(tab==='available'?available:tab==='overview'&&!isDonor?available:own)", "setRows(!isDonor&&['available','overview','map'].includes(tab)?available:own)")
    replace("['create','＋','New donation']]:[['available','◎','Find donations'],['pickups','▤','My pickups']]", "['create','＋','New donation'],['map','⌖','Donation map']]:[['available','◎','Find donations'],['map','⌖','Food map'],['pickups','▤','My pickups'],['planner','↗','Pickup planner']]")
    replace("pickups:'My pickups',impact:'Impact'", "pickups:'My pickups',map:isDonor?'Donation map':'Food rescue map',planner:'Pickup planner',impact:'Impact'")
    replace("tab==='impact'?'See the results of completed handoffs.':'Share surplus food with nearby eligible NGOs.'", "tab==='impact'?'See the results of completed handoffs.':tab==='map'?'Explore donation locations and collection coverage.':tab==='planner'?'Plan a capacity- and deadline-aware collection sequence.':'Share surplus food with nearby eligible NGOs.'")
    replace("['create','impact'].includes(tab)", "['create','impact','map','planner'].includes(tab)")
    # Existing JSX impact view is retained intact. Add two separate tab views.
    replace("{tab==='create'?<DonationForm", """{tab==='map'?(busy?<div className="empty">Loading mapped listings…</div>:<MapWorkspace profile={profile} rows={rows} now={now} city={city} setCity={setCity} applyCity={()=>setQuery(city)} onRefresh={()=>setReload(n=>n+1)} renderCard={d=><DonationCard key={d.donation_id} d={d} profile={profile} view={isDonor?'mine':'available'} onAction={onAction} now={now}/>}/>):tab==='planner'?(busy?<div className="empty">Loading claimed pickups…</div>:<PlannerWorkspace profile={profile} personal={personal} now={now} onRefresh={()=>setReload(n=>n+1)} navigate={navigate}/>):tab==='create'?<DonationForm""")
    changes[p]=s
else:
    print("Map navigation already installed.")

for src in payload.rglob("*"):
    if src.is_file():
        dest=root/src.relative_to(payload)
        if dest.exists() and dest.read_bytes()!=src.read_bytes():
            raise SystemExit(f"Refusing to replace existing {dest.relative_to(root)}. No files changed.")
        if not dest.exists():
            changes[dest]=src.read_text()
if changes:
    backup=root/".feastforward-backups"/datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    for dest in changes:
        if dest.exists():
            copy=backup/dest.relative_to(root)
            copy.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(dest,copy)
    for dest,content in changes.items():
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_text(content)
        print("Updated",dest.relative_to(root))
    print("Backups:",backup)
print("Install complete. From frontend, run: npm install leaflet@1.9.4 --save-exact")
