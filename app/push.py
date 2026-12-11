"""Web Push for paired accounts. Subscription addresses and keys are confidential."""
import asyncio
import base64
import hashlib
import hmac
import json
import logging
from urllib.parse import urlsplit

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from .database import PushDevice, SessionLocal, User

LOG = logging.getLogger(__name__)
CURVE_ORDER = int('FFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551', 16)


def vapid_key(secret):
    seed = hmac.digest(secret.encode(), b'vmeste/webpush/vapid/v1', 'sha256')
    return ec.derive_private_key(int.from_bytes(seed, 'big') % (CURVE_ORDER-1)+1, ec.SECP256R1())


class Keys(BaseModel):
    auth: str = Field(pattern=r'^[A-Za-z0-9_-]{22}$')
    p256dh: str = Field(pattern=r'^[A-Za-z0-9_-]{87}$')


class Subscription(BaseModel):
    endpoint: str = Field(max_length=2048)
    keys: Keys


def validate_device(device):
    try:
        url = urlsplit(device.endpoint)
        host = url.hostname or ''
        known = (host in ('web.push.apple.com', 'fcm.googleapis.com', 'updates.push.services.mozilla.com')
                 or host.endswith(('.push.apple.com', '.notify.windows.com', '.push.services.mozilla.com')))
        if not (known and url.scheme == 'https' and url.netloc == host and len(url.path)>1):
            raise ValueError()
        raw = base64.urlsafe_b64decode(device.keys.p256dh+'=')
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), raw)
    except ValueError:
        raise HTTPException(422, 'Некорректная подписка устройства') from None
    return hashlib.sha256(device.endpoint.encode()).hexdigest()


def detach(request):
    key = request.session.pop('push_device', None)
    if key:
        with SessionLocal() as db:
            db.execute(delete(PushDevice).where(PushDevice.endpoint_hash==key,
                                                PushDevice.owner_id==request.session.get('uid')))
            db.commit()


def install_push(app, get_user, secret):
    private = vapid_key(secret)
    public = private.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)

    @app.get('/api/push/key')
    def key(request: Request):
        get_user(request)
        return {'key': base64.urlsafe_b64encode(public).decode().rstrip('=')}

    @app.post('/api/push/subscribe')
    def subscribe(device: Subscription, request: Request):
        user = get_user(request)
        endpoint_hash = validate_device(device)
        with SessionLocal() as db:
            insert = pg_insert if db.bind.dialect.name=='postgresql' else sqlite_insert
            values = dict(owner_id=user.id, subscription=device.model_dump_json())
            stmt = insert(PushDevice).values(endpoint_hash=endpoint_hash, **values)
            db.execute(stmt.on_conflict_do_update(index_elements=['endpoint_hash'], set_=values))
            db.commit()
        request.session['push_device'] = endpoint_hash
        return {'ok': True}

    @app.post('/api/push/disable')
    def disable(request: Request):
        get_user(request)
        detach(request)
        return {'ok': True}

    def deliver(couple_id, sender, body, endpoint_hash=None):
        from py_vapid import Vapid
        from pywebpush import WebPushException, webpush

        # RFC 8292 permits an HTTPS subject. py-vapid's strict check only
        # accepts mailto, so use the fixed HTTPS contact with that check off.
        signer = Vapid(private_key=private, conf={'no-strict': True})
        with SessionLocal() as db:
            query = select(PushDevice).join(User).where(User.couple_id==couple_id)
            if sender is not None and endpoint_hash is None:
                query = query.where(User.id!=sender)
            if endpoint_hash is not None:
                query = query.where(User.id==sender, PushDevice.endpoint_hash==endpoint_hash)
            devices = db.scalars(query).all()
        accepted = False
        for device in devices:
            try:
                webpush(subscription_info=json.loads(device.subscription),
                        data=json.dumps({'body':body}, ensure_ascii=False),
                        vapid_private_key=signer,
                        vapid_claims={'sub':'https://vmeste-itzn.onrender.com/'},
                        ttl=3600, timeout=5)
                accepted = True
            except WebPushException as error:
                if error.response is not None and error.response.status_code in (404,410):
                    with SessionLocal() as db:
                        db.execute(delete(PushDevice).where(PushDevice.endpoint_hash==device.endpoint_hash,
                                                            PushDevice.subscription==device.subscription))
                        db.commit()
                else:
                    LOG.warning('Push provider did not accept notification: HTTP %s',
                                error.response.status_code if error.response is not None else 'unknown')
        return accepted

    @app.post('/api/push/test')
    async def test_push(request: Request):
        user = get_user(request)
        endpoint_hash = request.session.get('push_device')
        if not endpoint_hash:
            raise HTTPException(409, 'Сначала включите уведомления на этом устройстве')
        try:
            accepted = await asyncio.to_thread(deliver, user.couple_id, user.id,
                                               'Проверка уведомлений 💜', endpoint_hash)
        except Exception as error:
            LOG.warning('Push test failed (%s)', type(error).__name__)
            raise HTTPException(502, 'Сервис доставки сейчас недоступен') from None
        if not accepted:
            raise HTTPException(502, 'Сервис доставки отклонил подписку. Выключите и снова включите уведомления')
        return {'ok': True}

    async def publish(couple_id, sender, body):
        try:
            await asyncio.to_thread(deliver, couple_id, sender, body)
        except Exception as error:
            LOG.warning('Push notification unavailable (%s)', type(error).__name__)
    return publish
