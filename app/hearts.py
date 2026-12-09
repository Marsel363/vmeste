from uuid import uuid4

from fastapi import HTTPException, Request
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from .database import HeartInbox, SessionLocal, User


def register_heart_routes(app, get_user, notify):
    @app.post('/api/hearts')
    async def send_heart(request: Request):
        user = get_user(request)
        with SessionLocal() as db:
            partner = db.scalar(select(User.id).where(
                User.couple_id == user.couple_id, User.id != user.id))
            if partner is None:
                raise HTTPException(409, 'Второй участник ещё не подключился')
            delivery = dict(sender_id=user.id, delivery_id=uuid4().hex)
            insert = pg_insert if db.bind.dialect.name == 'postgresql' else sqlite_insert
            statement = insert(HeartInbox).values(owner_id=partner, **delivery)
            db.execute(statement.on_conflict_do_update(index_elements=['owner_id'], set_=delivery))
            db.commit()
        await notify(user.couple_id, 'heart', user.id, f'💜 {user.display_name} присылает сердечко')
        return {'ok': True}

    @app.get('/api/hearts')
    def pending_heart(request: Request):
        user = get_user(request)
        with SessionLocal() as db:
            row = db.execute(select(HeartInbox.delivery_id, User.display_name)
                .join(User, User.id == HeartInbox.sender_id)
                .where(HeartInbox.owner_id == user.id)).first()
            return {'heart': {'id': row[0], 'sender': row[1]} if row else None}

    @app.post('/api/hearts/{delivery_id}/seen')
    def dismiss_heart(delivery_id: str, request: Request):
        user = get_user(request)
        with SessionLocal() as db:
            db.execute(delete(HeartInbox).where(HeartInbox.owner_id == user.id,
                                               HeartInbox.delivery_id == delivery_id))
            db.commit()
        return {'ok': True}
