import base64

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from test_appearance import H, pair


def test_push_device_and_partner_delivery(pair, monkeypatch):
    import pywebpush
    one, two = pair
    key = ec.generate_private_key(ec.SECP256R1()).public_key()
    raw = key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    subscription = {'endpoint':'https://web.push.apple.com/Qtest',
                    'keys':{'auth':'A'*22,'p256dh':base64.urlsafe_b64encode(raw).decode().rstrip('=')}}
    calls = []
    monkeypatch.setattr(pywebpush, 'webpush', lambda **kwargs: calls.append(kwargs))
    assert len(two.get('/api/push/key').json()['key']) == 87
    assert two.post('/api/push/subscribe',json={**subscription,'endpoint':'https://example.org/a'},headers=H).status_code==422
    assert two.post('/api/push/subscribe',json=subscription,headers=H).is_success
    assert two.post('/api/hearts',json={},headers=H).is_success
    assert not calls
    assert one.post('/api/hearts',json={},headers=H).is_success
    assert calls[0]['subscription_info']==subscription
    assert '💜' in calls[0]['data']
    # Exercise payload encryption and VAPID signing without contacting a real device.
    from pywebpush import WebPusher
    assert WebPusher(subscription).encode(calls[0]['data'].encode(),'aes128gcm')['body']
    signer = calls[0]['vapid_private_key']
    claims = {**calls[0]['vapid_claims'], 'aud': 'https://web.push.apple.com'}
    assert signer.sign(claims)['Authorization']
    assert two.post('/api/logout',json={},headers=H).is_success
    assert one.post('/api/hearts',json={},headers=H).is_success
    assert len(calls)==1
