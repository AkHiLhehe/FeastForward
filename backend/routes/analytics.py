"""Donor-only forecasting endpoint. No writes, pooled donor data or client-supplied IDs."""
from typing import Literal
from fastapi import APIRouter, HTTPException, Request
from database.store import store
from models.organisation import OrganisationRole
from services.surplus_forecast import aggregate, make_forecast, demo_history, local_today, MAX_RECORDS

router=APIRouter(prefix="/analytics",tags=["Predictive analytics"])

@router.get("/forecast")
def forecast(request:Request, source:Literal["live","demo"]="live"):
    oid=getattr(request.state,"organisation_id",None)
    if not oid or not getattr(request.state,"cognito_sub",None):
        raise HTTPException(401,"A verified Cognito donor account is required")
    org=store.get_organisation(str(oid))
    if org is None or org.role!=OrganisationRole.DONOR:
        raise HTTPException(403,"Forecasting is available for registered donors")
    today=local_today()
    if source=="demo":
        return make_forecast(demo_history(today),today,source="demo")
    # Same existing data-access layer and authoritative donor identity.
    records=store.list_donations(donor_id=str(oid),limit=MAX_RECORDS+1)
    truncated=len(records)>MAX_RECORDS
    # Defence in depth: only the authenticated organisation's records count.
    own=[d for d in records[:MAX_RECORDS] if str(d.donor_id)==str(oid)]
    history,today_servings=aggregate(own,today)
    return make_forecast(history,today,today_servings,source="live",truncated=truncated)
