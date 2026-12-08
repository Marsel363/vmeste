"""Revocable, account-scoped read-only access for the Scriptable Home Screen widget."""
import hashlib
import re
import secrets
from datetime import timedelta
from fastapi import HTTPException, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from .database import SessionLocal, User, WidgetAccess, now


class EmptyPayload(BaseModel):
    model_config=ConfigDict(extra='forbid')


def widget_user(request):
    authorization=request.headers.get('authorization','')
    match=re.fullmatch(r'Bearer (vw_[A-Za-z0-9_-]{43})',authorization)
    if not match:raise HTTPException(401,'Подключите виджет в настройках «Вместе»')
    digest=hashlib.sha256(match.group(1).encode()).hexdigest()
    with SessionLocal() as db:
        row=db.execute(select(WidgetAccess,User).join(User,WidgetAccess.owner_id==User.id).where(WidgetAccess.token_hash==digest)).first()
        if row is None:raise HTTPException(401,'Код виджета отключён или заменён')
        access,user=row
        return user,access.id


def register_widget_routes(app,get_user,schedule_data,clock,refresh):
    @app.get('/api/widget/connection')
    def connection(request:Request):
        user=get_user(request)
        with SessionLocal() as db:
            access=db.scalar(select(WidgetAccess).where(WidgetAccess.owner_id==user.id))
            return {'connected':bool(access and access.token_hash)}

    @app.post('/api/widget/connect')
    def connect(payload:EmptyPayload,request:Request):
        user=get_user(request)
        token='vw_'+secrets.token_urlsafe(32)
        with SessionLocal() as db:
            insert=postgres_insert if db.bind.dialect.name=='postgresql' else sqlite_insert
            stmt=insert(WidgetAccess).values(owner_id=user.id,token_hash=hashlib.sha256(token.encode()).hexdigest(),created_at=now())
            db.execute(stmt.on_conflict_do_update(index_elements=['owner_id'],set_={'token_hash':stmt.excluded.token_hash,'created_at':stmt.excluded.created_at}))
            db.commit()
        # Returned only once, never stored in plain text and never used in a URL.
        return {'token':token,'connected':True}

    @app.post('/api/widget/disconnect')
    def disconnect(payload:EmptyPayload,request:Request):
        user=get_user(request)
        with SessionLocal() as db:
            access=db.scalar(select(WidgetAccess).where(WidgetAccess.owner_id==user.id))
            if access:access.token_hash=None;db.commit()
        return {'connected':False}

    @app.get('/api/widget/schedule')
    async def schedule(request:Request):
        user,connection_id=widget_user(request)
        refresh(user.couple_id)
        current=clock();begin=current.date();end=begin+timedelta(days=35)
        data=schedule_data(user,begin.isoformat(),end.isoformat())
        with SessionLocal() as db:
            members=db.scalars(select(User).where(User.couple_id==user.couple_id).order_by(User.slot)).all()
            people=[{'slot':u.slot,'name':u.display_name} for u in members]
        allowed=('slot','date','start','end','title','lesson_type','room')
        events=[{key:e[key] for key in allowed} for e in data['events']
                if not(e['cancelled'] or e['not_going'] or e['conflict'])]
        sources={slot:{key:s.get(key) for key in ('loaded','coverage_from','coverage_to')}
                 for slot,s in data['sources'].items()}
        return {'version':1,'connection_id':connection_id,'viewer_slot':user.slot,'members':people,
                'events':events,'sources':sources,'server_now':current.isoformat()}
