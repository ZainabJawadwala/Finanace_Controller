from datetime import datetime
from fastapi import Depends, HTTPException
from .. import models as m
from ..core import current_user, get_db


def get_business(bid: int, user=Depends(current_user), db=Depends(get_db)) -> m.Business:
    biz = db.get(m.Business, bid)
    if not biz or biz.owner_id != user.id:  # data access restriction: only the owner's businesses
        raise HTTPException(404, "Business not found")
    return biz


def audit(db, user, biz_id, action, detail=""):
    db.add(m.AuditLog(business_id=biz_id, user_id=user.id, action=action, detail=detail[:500], created_at=datetime.utcnow()))
    db.commit()
