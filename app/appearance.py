"""An account's appearance preference; no shared calendar settings are changed."""
from typing import Literal
from fastapi import Request
from pydantic import BaseModel,ConfigDict
from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from .database import UserAppearance,SessionLocal

THEMES=('lavender','ocean','mint','rose','peach','dark')

def theme_for_user(db,user_id):
    value=db.scalar(select(UserAppearance.theme).where(UserAppearance.owner_id==user_id))
    return value if value in THEMES else 'lavender'

class AppearancePayload(BaseModel):
    model_config=ConfigDict(extra='forbid')
    theme:Literal['lavender','ocean','mint','rose','peach','dark']

def register_appearance_routes(app,get_user):
    @app.put('/api/appearance')
    def update_appearance(payload:AppearancePayload,request:Request):
        user=get_user(request)
        with SessionLocal() as db:
            insert=postgres_insert if db.bind.dialect.name=='postgresql' else sqlite_insert
            stmt=insert(UserAppearance).values(owner_id=user.id,theme=payload.theme)
            db.execute(stmt.on_conflict_do_update(index_elements=['owner_id'],set_={'theme':payload.theme}))
            db.commit()
        return {'theme':payload.theme}
