"""Professor approval. Super admins only."""

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException

from app.api.auth import require_super_admin
from app.database import DEFAULT_ADMIN_ID, get_db
from app.models.schemas import AdminResponse
from app.services import account_emails
from app.services.auth_service import is_super_admin, to_response
from app.services.database_service import DatabaseService

router = APIRouter(dependencies=[Depends(require_super_admin)])


@router.get("/professors", response_model=list[AdminResponse])
async def list_professors(db=Depends(get_db)):
    admins = await DatabaseService(db).get_all_admins()
    return [
        to_response(a)
        for a in admins
        if a["id"] != DEFAULT_ADMIN_ID and not is_super_admin(a["email"])
    ]


async def _set_status(db, professor_id: str, status: str) -> dict:
    service = DatabaseService(db)
    admin = await service.get_admin_by_id(professor_id)
    if not admin or professor_id == DEFAULT_ADMIN_ID or is_super_admin(admin["email"]):
        raise HTTPException(status_code=404, detail="Professor not found")
    if status == "approved" and not admin["email_verified_at"]:
        raise HTTPException(status_code=409, detail="This professor has not verified their email")
    return await service.update_admin(professor_id, {"status": status})


@router.post("/professors/{professor_id}/approve", response_model=AdminResponse)
async def approve(professor_id: str, background: BackgroundTasks, db=Depends(get_db)):
    admin = await _set_status(db, professor_id, "approved")
    background.add_task(account_emails.send_approved, admin["email"])
    return to_response(admin)


@router.post("/professors/{professor_id}/reject", response_model=AdminResponse)
async def reject(professor_id: str, db=Depends(get_db)):
    """Also suspends an approved professor: their token stops working at once."""
    return to_response(await _set_status(db, professor_id, "rejected"))
