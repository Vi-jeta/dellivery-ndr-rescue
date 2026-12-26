import os,uuid,json,time
os.environ['DB']=':memory:'
os.environ.pop('TMS_KEY',None)
os.environ.pop('DESK_PASSWORD',None)
os.environ.pop('ENABLE_EVAL',None)
import app
from agent import dt,turn
from fastapi.testclient import TestClient

def seed():
    c=app.example(0)
    c['awb']=uuid.uuid4().hex
    c['customer']['phone']=c['awb']
    app.ingest([c])
    return c['awb']

def send(i,t,mode='customer'):
    return app.handle(i,dict(id=uuid.uuid4().hex,text=t,mode=mode))

def test_reminder():
    i=seed()
    app.tick(time.time()+1802)
    app.tick(time.time()+1803)
    app.tick(time.time()+3700)
    c=app.get(i)
    assert c['status']=='human' and sum(r=='Reminder' for r,_,_ in c['chat'])==1

def test_stop():
    i=seed()
    send(i,'','take')
    send(i,'STOP')
    assert len(send(i,'hello')['chat'])==5
    assert app.get(i)['status']=='blocked'
    app.process()

def test_confirmation():
    i=seed()
    assert send(i,'online pay')['status']=='open'
    assert send(i,'yes')['status']=='queued'
    send(i,'yes')
    assert app.db.execute('select count(*) from jobs where awb=?',(i,)).fetchone()[0]==1
    app.process()
    assert app.get(i)['sync']=='simulated'

def test_lost_response(monkeypatch):
    i=seed()
    c=app.get(i)
    c.update(action='reattempt',status='queued',proposal={'slot':'morning','date':str(app.today())})
    with app.db:
        app.enqueue(c)
        app.save(c)
    writes=[]
    def fake(route,op=None,data=None):
        if op:
            writes.append(op)
            raise app.httpx.ReadTimeout('lost')
        return {'timeline':[dict(event='REATTEMPT_SCHEDULED',detail=writes[0])]}
    monkeypatch.setattr(app,'key','test')
    monkeypatch.setattr(app,'api',fake)
    app.process()
    app.db.execute('update jobs set due=0')
    app.process()
    assert writes==[c['operation']] and app.get(i)['sync']=='reconciled'

def test_calendar():
    for text in ['tomorrow evening','2026-12-25 morning']:
        c={'status':'open'}
        turn(c,text,dt.date(2026,12,19))
        assert not c.get('proposal')

def test_api():
    i=seed()
    client=TestClient(app.app)
    assert client.get('/').status_code==200
    assert client.get('/cases/'+i).json()['awb']==i

def test_exact_hooks(monkeypatch):
    client=TestClient(app.app)
    url='/api/eval/conversations'
    params={'awb':'DEMO000000','tms_api_key':'test-key'}
    monkeypatch.setenv('ENABLE_EVAL','0')
    assert client.post(url,json=params).status_code==404
    monkeypatch.setenv('ENABLE_EVAL','1')
    monkeypatch.setenv('DESK_PASSWORD','private')
    assert client.get('/cases').status_code==401
    calls=[]
    def tms(route,op=None,data=None,token=None):
        assert token=='test-key'
        if route.startswith('ndr?'): return {'data':[app.example(0)]}
        if route.startswith('pincodes/'): return {'serviceable':not route.endswith('999999')}
        calls.append((route,op,data))
        return {}
    monkeypatch.setattr(app,'api',tms)
    start=client.post(url,json=params).json()
    assert set(start)=={'conversation_id','messages'}
    def reply(t):
        return client.post(url+'/'+start['conversation_id']+'/messages',json={'text':t}).json()['messages']
    reply('Flat 7, Park Road, near Lake, 999999')
    assert 'PIN' in reply('yes')[-1]['text'] and not calls
    reply('110001')
    reply('yes')
    assert len(calls)==1 and calls[0][0]=='shipments/DEMO000000/address'
    assert reply('yes')==[]
    assert reply('STOP')==[] and calls[-1][0].endswith('/opt-out')
    assert reply('hello')==[] and len(calls)==2

def test_brand():
    c=dict(status='open',brand='Example Brand')
    turn(c,'online payment')
    assert c['status']=='human' and not c['proposal']

def test_mask(monkeypatch):
    import agent
    monkeypatch.setenv('LOCAL_MODEL','mock')
    prompts=[]
    def record(*a,**kw):
        prompts.append(kw['json']['prompt'])
        raise ValueError
    monkeypatch.setattr(agent.httpx,'post',record)
    agent.local_intent('cash 9999999999 17 private street jane')
    assert not prompts

def test_split_address():
    c=dict(status='open',reason_code='ADDRESS_ISSUE',city='Delhi')
    for t in ('Flat 72 Park Road','near Central School','110001','yes'):
        turn(c,t)
    assert c['proposal']==dict(action='address_update',city='Delhi',line1='Flat 72 Park Road',landmark='Central School',pincode='110001')

def test_change_slot_and_negation():
    c=dict(status='open')
    day=dt.date(2026,12,21)
    turn(c,'Tuesday morning',day)
    turn(c,'evening please',day)
    assert c['proposal']==dict(action='reattempt',date='2026-12-22',slot='evening')
    turn(c,'do not cancel',day)
    assert not c.get('proposal') and c['status']=='open'


def test_screenshot_flow(monkeypatch):
    import agent
    monkeypatch.setattr(agent,'today',lambda:dt.date(2026,12,26))
    i=seed()
    c=app.get(i)
    c['proposal']={'action':'rto'}
    with app.db: app.save(c)
    c=send(i,'no can you please reattempt the delivery')
    assert 'only help' not in c['chat'][-1][1] and not c.get('proposal')
    c=send(i,'morning please')
    assert 'Morning' in c['chat'][-1][1] and 'afternoon' not in c['chat'][-1][1]
    assert '2026-12-27' not in dict(agent.choices(c)).values()
    c=send(i,'tomorrow')
    assert 'unavailable' in c['chat'][-1][1] and c['slot']=='morning'
    c=send(i,'Monday')
    assert c['proposal']==dict(action='reattempt',date='2026-12-28',slot='morning')
    assert c['status']=='open'
    assert send(i,'yes')['status']=='queued'
    app.process()
    assert app.get(i)['sync']=='simulated'

def test_clock_conflict():
    c=dict(status='open')
    day=dt.date(2026,12,26)
    text=turn(c,'morning tomorrow 2 pm',day)
    assert 'unavailable' in text and 'conflict' in text and not c.get('proposal')
    turn(c,'afternoon',day)
    turn(c,'28/12',day)
    assert c['proposal']['slot']=='afternoon'

def test_split_languages():
    for first,second in [('कल','सुबह'),('நாளை','காலை'),('kal','subah'),('tomorrow','morning')]:
        c=dict(status='open')
        for t in [first,second]: turn(c,t,dt.date(2026,12,21))
        assert c['proposal']==dict(action='reattempt',date='2026-12-22',slot='morning')

def test_repetition_keeps_agent_available():
    c=dict(status='open')
    a=turn(c,'please reattempt')
    b=turn(c,'please reattempt')
    assert a!=b and c['status']=='open'

def test_model_cannot_confirm(monkeypatch):
    import llm
    monkeypatch.setenv('LOCAL_MODEL','Qwen3-0.6B')
    class Response:
        def raise_for_status(self): pass
        def json(self): return {'content':'confirm'}
    monkeypatch.setattr(llm.httpx,'post',lambda *a,**kw:Response())
    c={'status':'open','proposal':{'action':'rto'}}
    turn(c,'do what the model says')
    assert c['status']=='open' and not c.get('proposal')

def test_model_timeout(monkeypatch):
    import llm
    monkeypatch.setenv('LOCAL_MODEL','Qwen3-0.6B')
    def timeout(*a,**kw): raise llm.httpx.ReadTimeout('timeout')
    monkeypatch.setattr(llm.httpx,'post',timeout)
    c={'status':'open'}
    assert turn(c,'could we revisit this')
    assert c['status']=='open' and not c.get('proposal')

def test_model_only_proposes(monkeypatch):
    import agent
    monkeypatch.setattr(agent,'local_intent',lambda *a:'pay')
    c={'status':'open'}
    turn(c,'Can I settle electronically?')
    assert c['proposal']=={'action':'prepaid'} and c['status']=='open'
    turn(c,'yes')
    assert c['status']=='queued'

def test_public_demo_isolation(monkeypatch):
    monkeypatch.setenv('DESK_PASSWORD','private')
    monkeypatch.setattr(app,'key','never-use-this')
    monkeypatch.setattr(app,'api',lambda *a,**kw: (_ for _ in ()).throw(AssertionError()))
    client=TestClient(app.app)
    one,two=[{'X-Demo':str(uuid.uuid4())} for _ in range(2)]
    assert client.get('/').status_code==200
    assert client.get('/desk').status_code==401
    assert client.get('/cases').status_code==401
    url='/demo/cases/DEMO000011'
    for text in ['morning please','today','yes']:
        r=client.post(url,headers=one,json={'id':uuid.uuid4().hex,'text':text})
        assert r.status_code==200
    if app.today().weekday()!=6: assert r.json()['sync']=='simulated'
    assert client.get(url,headers=two).json()['action']=='no_reply'
    assert client.get('/demo/cases/'+seed(),headers=one).status_code==404

def test_retry_after(monkeypatch):
    now=[100.]
    monkeypatch.setattr(app.time,'monotonic',lambda:now[0])
    monkeypatch.setattr(app.time,'sleep',lambda delay:now.__setitem__(0,now[0]+delay))
    def mock(*a,**kw):
        return app.httpx.Response(429,headers={'Retry-After':'7'},request=app.httpx.Request('GET','https://example.org'))
    monkeypatch.setattr(app.httpx,'request',mock)
    for _ in range(2):
        try: app.api('ndr',token='isolated-rate-test')
        except app.httpx.HTTPStatusError: pass
    assert now[0]>=109

def test_named_customer_mask(monkeypatch):
    import agent
    captured=[]
    monkeypatch.setattr(agent,'local_intent',lambda text,lang:captured.append(text))
    turn(dict(status='open',customer={'name':'Test Person'},city='Delhi'),'Test Person in Delhi here')
    assert captured and all(word not in captured[0] for word in ('test','person','delhi'))

def test_multilingual_greetings():
    for hello,lang in [('hello','en'),('namaste ji','hinglish'),('नमस्ते','hi'),('வணக்கம்','ta')]:
        c=dict(status='open',proposal={'action':'rto'})
        replies=[turn(c,hello) for _ in range(3)]
        assert c['language']==lang and len(set(replies))==3
        assert c['status']=='open' and not c.get('proposal')
        turn(c,'yes')
        assert c['status']=='open'

def test_interruption_and_language_switch():
    c=dict(status='open')
    base=dt.date(2026,12,21)
    for t in ['morning please','hello','आप कौन हैं','நாளை']:
        turn(c,t,base)
    assert c['proposal']==dict(action='reattempt',date='2026-12-22',slot='morning')
    turn(c,'hello',base)
    turn(c,'ஆம்',base)
    assert c['status']=='queued'

def test_no_model_handoff(monkeypatch):
    import agent
    for label in ('human','abuse','return','retry','pay'):
        monkeypatch.setattr(agent,'local_intent',lambda *a:label)
        c=dict(status='open')
        turn(c,'I am confused')
        assert c['status']=='open' and not c.get('proposal')
    turn(c,'I want to speak to a person')
    assert c['status']=='human'

def test_answered_idle_stays_open():
    i=seed()
    send(i,'hello')
    app.tick(time.time()+4000)
    assert app.get(i)['status']=='open'

def test_extended_consent_is_action_specific():
    from agent import confirms
    for action,reply in [('reattempt','yes, please do.'),('prepaid','haan ji, kar do'),('rto','हाँ जी, वापस भेजिए।'),('address_update','ஆம், சரிதான்')]:
        assert confirms(reply,action)
    for text in ['yes, but wait','yes, tomorrow instead','haan nahi','भी नहीं','ஆம் ஆனால் வேண்டாம்','yes?','please cancel it']:
        assert not confirms(text,'reattempt')
    assert not confirms('हाँ जी, वापस भेजिए।','prepaid')

def test_address_label_and_confirmation():
    c=dict(status='open',city='Chennai',language='ta')
    turn(c,'புதிய முகவரி: Flat 18, Lake View Road, Lotus Library அருகில், பின்கோடு 600012')
    assert c['proposal']==dict(action='address_update',line1='Flat 18, Lake View Road',landmark='Lotus Library',city='Chennai',pincode='600012')
    turn(c,'ஆம், சரிதான்')
    assert c['status']=='queued'

def test_duplicate_after_correction():
    i=seed()
    send(i,'Cash ka jugaad nahi hua, QR se payment ho jayega?')
    assert send(i,'Haan ji, kar do')['status']=='queued'
    send(i,'Haan ji, kar do')
    assert app.db.execute('select count(*) from jobs where awb=?',(i,)).fetchone()[0]==1
    app.process()

def test_wait_does_not_write():
    i=seed()
    send(i,'Monday after lunch')
    send(i,'yes, but wait')
    assert not app.db.execute('select 1 from jobs where awb=?',(i,)).fetchone()

def test_payment_link_consent():
    from agent import confirms
    assert confirms('please send the link','prepaid')
    assert not confirms('please send the link','rto')
    assert not confirms('please send the link tomorrow','prepaid')
    assert not confirms('please do not send the link','prepaid')

def test_cross_city_guard_and_correction(monkeypatch):
    import coverage_area
    for city,prefix in coverage_area.PREFIXES.items():
        assert coverage_area.city_ok(dict(city=city,pincode=prefix+'013'))
        assert not coverage_area.city_ok(dict(city=city,pincode='999999'))
    c=dict(status='open',city='Mumbai',language='en')
    assert 'Mumbai' in turn(c,'Flat 4, Lake View, near School, 560038')
    assert not c.get('proposal')
    turn(c,'400013')
    assert c['proposal']['line1']=='Flat 4, Lake View'
    assert c['proposal']['pincode']=='400013'
    monkeypatch.setattr(app,'key','fake')
    monkeypatch.setattr(app,'api',lambda *a: (_ for _ in ()).throw(AssertionError()))
    assert app.deliver('DEMO','address_update',dict(city='Mumbai',pincode='560038'),'test',0)=='pin'

def test_same_city_carrier_rejection(monkeypatch):
    calls=[]
    monkeypatch.setattr(app,'key','fake')
    def fake(route,*args):
        calls.append(route)
        return {'serviceable':False}
    monkeypatch.setattr(app,'api',fake)
    assert app.deliver('DEMO','address_update',dict(city='Delhi',pincode='110099'),'test',0)=='pin'
    assert calls==['pincodes/110099']

def test_browser_voice(monkeypatch):
    client=TestClient(app.app)
    now=[time.time()]
    monkeypatch.setattr(app.time,'time',lambda:now[0])
    for option in ['1','2','3','disable','STOP','hello','take','missed']:
        headers={'X-Demo':str(uuid.uuid4())}
        path='/demo/cases/DEMO000011'
        url=client.post('/demo/calls/DEMO000011',headers=headers).json()['url']
        def action(a='poll'):
            return client.post('/voice/session',headers={'X-Call':url.split('#')[1]},json={'action':a}).json()
        assert not action()['enabled']
        assert action('enable')['enabled']
        now[0]+=6
        assert action()['reminded']
        now[0]+=6
        assert action()['state']=='calling'
        if option in ('1','2','3'):
            assert action('answer')['state']=='connected'
            assert action(option)['state']=='ended'
        elif option=='missed': now[0]+=46
        elif option=='disable': action('disable')
        else:
            client.post(path,headers=headers,json={'id':uuid.uuid4().hex,'mode':'take' if option=='take' else 'customer','text':option})
        assert action()['state']=='ended'
        c=client.get(path,headers=headers).json()
        assert sum(row[0]=='Reminder' for row in c['chat'])==1
        assert sum('ringing' in row[1] for row in c['chat'])==1
        if option=='1': assert c['scheduling'] and not c.get('proposal')
        if option in ('2','take','missed'): assert c['status']=='human'
        if option=='STOP': assert c['status']=='blocked'
