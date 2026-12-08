import hashlib,json
from datetime import datetime
from zoneinfo import ZoneInfo
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select,func
from app import main
from app.database import Base,engine,SessionLocal,User,Event,Couple,SyncState,WidgetAccess,LessonAttendance,DayAttendance,LessonExclusion
from app.attendance import lesson_token

H={'Origin':'http://localhost:8000','X-Vmeste-Client':'pwa'}

@pytest.fixture
def pair(monkeypatch):
    Base.metadata.drop_all(engine);Base.metadata.create_all(engine)
    async def no_sync(*a,**k):return {}
    monkeypatch.setattr(main,'sync_couple',no_sync)
    class FixedDatetime(datetime):
        @classmethod
        def now(cls,tz=None):return datetime(2026,12,8,11,45,tzinfo=ZoneInfo('Europe/Moscow')).astimezone(tz)
    monkeypatch.setattr(main,'datetime',FixedDatetime)
    with TestClient(main.app) as one,TestClient(main.app) as two:
        assert one.post('/api/register',headers=H,json={'username':'widget_one','display_name':'Марсель','password':'very-secure-pass','mode':'create'}).status_code==200
        me=one.get('/api/me').json()
        assert two.post('/api/register',headers=H,json={'username':'widget_two','display_name':'Аделина','password':'very-secure-pass','mode':'join','invite_code':me['invite_code']}).status_code==200
        with SessionLocal() as db:
            owner=db.get(User,me['user']['id']);cid=owner.couple_id
            for eid,slot,day,title in [(1,'mai','2026-12-08','Текущая'),(2,'mgsu','2026-12-08','Следующая'),(3,'mai','2026-12-09','Завтрашняя'),(4,'mai','2027-01-20','Вне периода')]:
                db.add(Event(id=eid,couple_id=cid,slot=slot,date=day,start='11:30',end='12:50',title=title,source='mgsu_pdf' if slot=='mgsu' else 'mai_site',external_id=str(eid),room='А-101',override_json='{"note":"private-note"}'))
            db.add(SyncState(couple_id=cid,slot='mgsu',status='baseline',count=2,successful_at=main.now(),coverage_from='2026-12-01',coverage_to='2026-12-20',message='private-source-details'))
            db.commit()
        yield one,two,cid

def connect(client):
    response=client.post('/api/widget/connect',json={},headers=H)
    assert response.status_code==200,response.text
    return response.json()['token']
def feed(client,token):return client.get('/api/widget/schedule',headers={'Authorization':'Bearer '+token})

def test_token_hash_only_rotation_revocation_and_account_isolation(pair):
    one,two,_=pair
    assert one.get('/api/widget/connection').json()=={'connected':False}
    a=connect(one);b=connect(two)
    with SessionLocal() as db:
        access=db.scalar(select(WidgetAccess).where(WidgetAccess.owner_id==one.get('/api/me').json()['user']['id']))
        assert access.token_hash==hashlib.sha256(a.encode()).hexdigest()
        assert access.token_hash!=a
    assert one.get('/api/widget/connection').json()=={'connected':True}
    assert a not in one.get('/api/widget/connection').text
    with TestClient(main.app) as widget:
        assert feed(widget,a).json()['viewer_slot']=='mai'
        assert feed(widget,b).json()['viewer_slot']=='mgsu'
        next_token=connect(one)
        assert next_token!=a and feed(widget,a).status_code==401
        assert feed(widget,b).status_code==200
        assert one.post('/api/widget/disconnect',json={},headers=H).status_code==200
        assert one.post('/api/widget/disconnect',json={},headers=H).status_code==200
        assert feed(widget,next_token).status_code==401 and feed(widget,b).status_code==200
        assert one.get('/api/widget/connection').json()=={'connected':False}
    with SessionLocal() as db:assert db.scalar(select(func.count()).select_from(WidgetAccess))==2

def test_feed_minimizes_private_data_applies_overrides_and_does_not_create_session(pair):
    one,_,_=pair;token=connect(one)
    with SessionLocal() as db:
        e=db.get(Event,3);e.override_json=json.dumps({'note':'private-note','title':'Изменённая','room':'Б-202','date':'2026-12-10'});db.commit()
    with TestClient(main.app) as widget:
        result=feed(widget,token)
        assert result.status_code==200 and result.headers['cache-control']=='no-store'
        data=result.json();assert data['version']==1 and data['viewer_slot']=='mai'
        assert data['server_now'].startswith('2026-12-08T11:45') and data['server_now'].endswith('+03:00')
        assert {e['title'] for e in data['events']}=={'Текущая','Следующая','Изменённая'}
        modified=next(e for e in data['events'] if e['title']=='Изменённая');assert modified['date']=='2026-12-10' and modified['room']=='Б-202'
        assert data['sources']['mgsu']['loaded'] is True
        for forbidden in ['private-note','private-source-details','password_hash','username','invite_code','tasks','token_hash','exclusion_scope']:
            assert forbidden not in result.text
        assert widget.get('/api/me').json()=={'authenticated':False}
        assert widget.get('/api/schedule',headers={'Authorization':'Bearer '+token}).status_code==401
        assert widget.post('/api/sync',json={},headers={**H,'Authorization':'Bearer '+token}).status_code==401
        assert widget.post('/api/widget/connect',json={},headers={**H,'Authorization':'Bearer '+token}).status_code==401

def test_skips_cancelled_single_day_attendance_conflicts_and_exclusions(pair):
    one,two,cid=pair;token=connect(one)
    with SessionLocal() as db:
        one_user=db.scalar(select(User).where(User.couple_id==cid,User.slot=='mai'))
        two_user=db.scalar(select(User).where(User.couple_id==cid,User.slot=='mgsu'))
        e=db.get(Event,1);db.add(LessonAttendance(couple_id=cid,owner_id=one_user.id,source_key=lesson_token(e),not_going=True))
        db.add(DayAttendance(couple_id=cid,owner_id=two_user.id,date='2026-12-08',not_going=True))
        db.commit()
    assert {e['title'] for e in feed(one,token).json()['events']}=={'Завтрашняя'}
    with SessionLocal() as db:
        e=db.get(Event,3);e.override_json='{"cancelled":true}';db.commit()
    assert feed(one,token).json()['events']==[]
    with SessionLocal() as db:
        e=db.get(Event,3);e.active=False;e.override_json='{"note":"keep"}';db.commit()
    assert feed(one,token).json()['events']==[]
    with SessionLocal() as db:
        e=db.get(Event,3);e.active=True;e.override_json='{}'
        db.add(LessonExclusion(couple_id=cid,created_by=one_user.id,slot='mai',title='Завтрашняя',title_key='завтрашняя',weekday=2,start='11:30',end='12:50'));db.commit()
    assert feed(one,token).json()['events']==[]

def test_another_couple_events_never_leak(pair):
    one,_,_=pair;token=connect(one)
    with SessionLocal() as db:
        c=Couple();db.add(c);db.flush();db.add(Event(couple_id=c.id,slot='mai',date='2026-12-08',start='11:00',end='12:00',title='Other couple secret'));db.commit()
    assert 'Other couple secret' not in feed(one,token).text

@pytest.mark.parametrize('forged', [{'owner_id':999},{'slot':'mgsu'},{'couple_id':999}])
def test_cannot_choose_another_owner(pair,forged):
    one,_,_=pair
    assert one.post('/api/widget/connect',json=forged,headers=H).status_code==422
    assert one.post('/api/widget/disconnect',json=forged,headers=H).status_code==422

def test_unauthorized_wrong_origin_and_token_location(pair):
    one,_,_=pair;token=connect(one)
    with TestClient(main.app) as anonymous:
        for path in ['/api/widget/connect','/api/widget/disconnect']:assert anonymous.post(path,json={},headers=H).status_code==401
        assert anonymous.get('/api/widget/connection').status_code==401
        assert anonymous.get('/api/widget/schedule?token='+token).status_code==401
        assert anonymous.get('/api/widget/schedule').status_code==401
        assert anonymous.get('/api/widget/schedule',headers={'Authorization':'Bearer vw_'+'0'*43}).status_code==401
    assert one.get('/api/widget/schedule').status_code==401 # app cookie alone is not widget authentication
    assert one.post('/api/widget/connect',json={},headers={**H,'Origin':'https://other.example'}).status_code==403
