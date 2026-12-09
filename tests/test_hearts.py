from test_appearance import H, pair


def test_delivery_reply_and_late_dismissal(pair):
    one, two = pair
    with two.websocket_connect('/api/live', headers={'Origin': H['Origin']}) as ws:
        assert one.post('/api/hearts', json={}, headers=H).is_success
        assert ws.receive_json()['type'] == 'heart'
    first = two.get('/api/hearts').json()['heart']
    assert first['sender'] == 'Я'
    assert one.get('/api/hearts').json()['heart'] is None
    assert one.post('/api/hearts', json={}, headers=H).is_success
    assert two.post('/api/hearts/'+first['id']+'/seen', json={}, headers=H).is_success
    latest = two.get('/api/hearts').json()['heart']
    assert latest['id'] != first['id']
    assert two.post('/api/hearts', json={}, headers=H).is_success
    assert one.get('/api/hearts').json()['heart']['sender'] == 'Она'
    assert two.post('/api/hearts/'+latest['id']+'/seen', json={}, headers=H).is_success
    assert two.get('/api/hearts').json()['heart'] is None
