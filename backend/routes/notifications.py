"""Notification API; identity comes exclusively from authenticated middleware."""
import os
from fastapi import APIRouter, HTTPException, Request, Query
from services.notification_store import table, list_notices, mark_read

router=APIRouter(prefix="/notifications", tags=["Notifications"])

def identity(request):
    oid=getattr(request.state,"organisation_id",None)
    if not oid or not getattr(request.state,"cognito_sub",None):
        raise HTTPException(401,"A verified Cognito account is required")
    if not os.getenv("NOTIFICATIONS_TABLE"):
        raise HTTPException(503,"Notifications are not configured")
    return oid

@router.get("")
def get_notifications(request:Request, limit:int=Query(default=50,ge=1,le=100)):
    oid=identity(request)
    return list_notices(table(),oid,limit)

@router.post("/{notification_id}/read")
def read_notification(notification_id:str,request:Request):
    oid=identity(request)
    if len(notification_id)>256 or not mark_read(table(),oid,notification_id):
        raise HTTPException(404,"Notification not found")
    return {"read":True}
