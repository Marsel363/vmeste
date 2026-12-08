import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select,func
from app import main
from app.database import Base,engine,SessionLocal,UserAppearance

H={'Origin':'http://localhost:8000','X-Vmeste-Client':'pwa'}
@pytest.fixture
def pair(monkeypatch):
    Base.metadata.drop_all(engine);Base.metadata.create_all(engine)
    async def no_sync(*a,**k):return {}
    monkeypatch.setattr(main,'sync_couple',no_sync)
    with TestClient(main.app) as one,TestClient(main.app) as two:
        assert one.post('/api/register',json={'username':'theme_one','display_name':'Я','password':'very-secure-pass','mode':'create'},headers=H).status_code==200
        code=one.get('/api/me').json()['invite_code']
        assert two.post('/api/register',json={'username':'theme_two','display_name':'Она','password':'very-secure-pass','mode':'join','invite_code':code},headers=H).status_code==200
        yield one,two

def test_default_and_independent_persisted_choices(pair):
    one,two=pair
    assert one.get('/api/me').json()['user']['theme']==two.get('/api/me').json()['user']['theme']=='lavender'
    for theme in ['ocean','mint','rose','peach','dark','lavender']:
        assert one.put('/api/appearance',json={'theme':theme},headers=H).json()=={'theme':theme}
        assert one.get('/api/me').json()['user']['theme']==theme
        assert two.get('/api/me').json()['user']['theme']=='lavender'
    assert two.put('/api/appearance',json={'theme':'mint'},headers=H).status_code==200
    assert one.put('/api/appearance',json={'theme':'dark'},headers=H).status_code==200
    assert one.get('/api/me').json()['user']['theme']=='dark'
    assert two.get('/api/me').json()['user']['theme']=='mint'
    with SessionLocal() as db:assert db.scalar(select(func.count()).select_from(UserAppearance))==2
    one.post('/api/logout',json={},headers=H)
    assert one.post('/api/login',json={'username':'theme_one','password':'very-secure-pass'},headers=H).status_code==200
    assert one.get('/api/me').json()['user']['theme']=='dark'

@pytest.mark.parametrize('payload',[{'theme':'unknown'},{'theme':'DARK'},{'theme':None},{'theme':1},{'theme':'dark','owner_id':2},{'theme':'dark','couple_id':9}])
def test_invalid_or_forged_preference_rejected(pair,payload):
    one,two=pair
    assert one.put('/api/appearance',json=payload,headers=H).status_code==422
    assert one.get('/api/me').json()['user']['theme']==two.get('/api/me').json()['user']['theme']=='lavender'

def test_authentication_origin_and_read_only_widget_token(pair):
    one,_=pair
    with TestClient(main.app) as anonymous:
        assert anonymous.put('/api/appearance',json={'theme':'dark'},headers=H).status_code==401
        token=one.post('/api/widget/connect',json={},headers=H).json()['token']
        assert anonymous.put('/api/appearance',json={'theme':'dark'},headers={**H,'Authorization':'Bearer '+token}).status_code==401
    assert one.put('/api/appearance',json={'theme':'dark'},headers={**H,'Origin':'https://other.example'}).status_code==403
