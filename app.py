from agent import *
import hashlib, copy, logging
logging.getLogger("httpx").setLevel(logging.WARNING)
from pydantic import BaseModel, SecretStr, Field
from fastapi import APIRouter, Header
from contextvars import ContextVar
from contextlib import contextmanager
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi import FastAPI, HTTPException, Depends
from fastapi.responses import FileResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from contextlib import asynccontextmanager
import threading, sqlite3, time, uuid, secrets, logging

key=os.getenv('TMS_KEY')
path=os.getenv('DB','sandbox.db' if key else 'demo.db')
primary=sqlite3.connect(path,check_same_thread=False)
active=ContextVar("database",default=primary)
lock=threading.RLock()
SCHEMA="""
pragma journal_mode=WAL;
create table if not exists cases(id text primary key,phone text,body text);
create table if not exists blocked(phone text primary key);
create table if not exists jobs(id text primary key,awb text,action text,payload text,state text,tries integer,due real);
create table if not exists seen(id text primary key);
"""
primary.executescript(SCHEMA)

db=primary

def save(c):
    active.get().execute('insert or replace into cases values(?,?,?)',(c['awb'],c['customer']['phone'],json.dumps(c,ensure_ascii=False)))

def get(awb):
    row=active.get().execute('select body from cases where id=?',(awb,)).fetchone()
    if not row: raise HTTPException(404)
    return json.loads(row[0])

def log(c,role,text):
    c['chat'].append([role,text,int(time.time())])

def example(i):
    return dict(awb=f'DEMO{i:06d}',ndr_id=f'NDR{i}',brand='Demo Store',cod_amount=450,
        reason_code=['CUSTOMER_NOT_REACHABLE','ADDRESS_ISSUE','COD_NOT_READY','CUSTOMER_REFUSED'][i%4],
        customer=dict(phone=f'demo-{i}',preferred_language='en'),address=dict(city='Delhi'),
        items=[dict(name='T-shirt')],attempted_at=dt.datetime.now(dt.timezone.utc).isoformat())

def ingest(rows):
    with lock,active.get():
        for c in rows:
            if active.get().execute('select 1 from cases where id=?',(c['awb'],)).fetchone(): continue
            muted=active.get().execute('select 1 from blocked where phone=?',(c['customer']['phone'],)).fetchone()
            c.update(city=c['address']['city'],language=c['customer']['preferred_language'] or 'en',chat=[],status='blocked' if muted else 'open',action='no_reply',due=time.time()+1800)
            if not muted:
                log(c,'System',c['reason_code']+' · '+c['attempted_at'])
                log(c,'Desk',opening(c))
                offer={'COD_NOT_READY':'prepaid','CUSTOMER_REFUSED':'rto'}.get(c['reason_code'])
                if offer and offer in policy(c).get('allowed_actions',[offer]): c['proposal']={'action':offer}
            save(c)

def tick(now):
    with lock,active.get():
        for body, in active.get().execute("""select body from cases where json_extract(body,'$.status')='open' and json_extract(body,'$.due')<=?""",(now,)).fetchall():
            c=json.loads(body)
            if c.get('ring') in ('calling','connected'):
                c.update(ring='missed',status='human',due=None)
                log(c,'System','No keypad response · transferred to desk')
            elif c.get('answered'):
                c['due']=None
            elif c.get('reminded') and c.get('voice_opt') and not c.get('ring'):
                c.update(ring='calling',due=now+45)
                log(c,'System','Outbound browser call · ringing')
            elif c.get('reminded'):
                c['status']='human'
                log(c,'System','Transferred to desk after inactivity')
            else:
                log(c,'Reminder',opening(c))
                c.update(reminded=True,due=now+(5 if c.get('fast_voice') else 1800))
            save(c)

def enqueue(c):
    # Stable across process restarts and replay of the same NDR after a redeploy.
    a=c['action']
    op=hashlib.sha256(json.dumps([c['awb'],c['ndr_id'],a,c.get('proposal')],sort_keys=True).encode()).hexdigest()[:32]
    data=c.get('proposal',{}).copy()
    data.pop('action',None)
    if a=='reattempt': data['note']=op
    if a=='prepaid': data={'mode':'prepaid'}
    if a=='rto': data={'reason':'Customer confirmed refusal'}
    if active.get().execute("select 1 from jobs where id=?",(op,)).fetchone():
        # Rechecking a rejected PIN is a fresh validation, never a duplicate write.
        active.get().execute("update jobs set state='pending',due=0,tries=0 where id=? and state='pin'",(op,))
        c.update(operation=op,sync='pending')
        return
    active.get().execute("insert into jobs values(?,?,?,?,'pending',0,0)",(op,c['awb'],a,json.dumps(data)))
    c.update(operation=op,sync='pending')
    log(c,'System',a+' · pending · '+op)

def handle(awb,x):
    with lock,active.get():
        c=get(awb)
        if not isinstance(x.get('id'),str) or not x['id']: raise HTTPException(422,'Provide a unique message id')
        if not active.get().execute('insert or ignore into seen values(?)',(awb+':'+x['id'],)).rowcount: return c
        mode=x.get('mode','customer')
        t=x.get('text','').strip()
        if c['status']=='blocked': return c
        if mode in ('take','customer') and c.get('voice_opt'):
            c.update(voice_opt=False,ring='ended')
            log(c,'System','Browser call cancelled or ended')
        if mode in ('take','resume') and c['status'] in ('open','human'):
            c.pop('last_prompt',None)
            c.update(status='human' if mode=='take' else 'open',due=time.time()+1800)
            log(c,'System',c['status'])
        elif mode=='ops' and c['status']=='human' and t in ('slot','addr','prepaid','rto','redirect'):
            if t in ('prepaid','rto') and t not in policy(c).get('allowed_actions',[t]): raise HTTPException(409)
            log(c,'Ops',say(c,t))
            if t in ('prepaid','rto'): c['proposal']={'action':t}
            else: c.pop('proposal',None)
        elif mode=='customer' and 0<len(t)<=1500:
            log(c,'Customer',t)
            c.update(answered=True,due=time.time()+1800)
            before=c['status']
            reply=turn(c,t)
            if c.get('inference'): log(c,'System',c['inference'])
            if reply:
                log(c,'Desk',reply)
                if c['action']=='close_politely': log(c,'Desk','Help - '+os.getenv('OPS_CONTACT','Dellivery NDR desk'))
            if c['status']=='blocked':
                phone=c['customer']['phone']
                active.get().execute('insert or ignore into blocked values(?)',(phone,))
                for other, in active.get().execute('select id from cases where phone=?',(phone,)).fetchall():
                    obj=c if other==awb else get(other)
                    obj.update(status='blocked',action='opt_out',proposal={},voice_opt=False,ring='ended')
                    active.get().execute("update jobs set state='cancelled' where awb=? and state='pending'",(other,))
                    enqueue(obj)
                    save(obj)
            elif before=='open' and c['status']=='queued': enqueue(c)
        else: raise HTTPException(409,'Action unavailable')
        save(c)
        return c

# Keep evaluator credentials in RAM only. No fallback to the operator tenant.
sessions={}
gates={}
last={}
network=threading.Lock()
def api(route,op=None,data=None,token=None):
    token=token or key
    with network:
        gate=gates.setdefault(token,threading.Lock())
    with gate:
        return request(token,route,op,data)

def request(token,route,op,data):
    global last
    time.sleep(max(0,last.get(token,0)+2.1-time.monotonic()))
    last[token]=time.monotonic()
    headers={'Authorization':'Bearer '+token}
    if op: headers['Idempotency-Key']=op
    r=httpx.request('POST' if op else 'GET','https://d2fx6o52qv8n2b.cloudfront.net/v1/'+route,headers=headers,json=data,timeout=10)
    if r.status_code==429:
        delay=r.headers.get('Retry-After','60')
        last[token]+=float(delay) if re.fullmatch(r'\d+(\.\d+)?',delay) else 60
    r.raise_for_status()
    return r.json()

def deliver(awb,a,p,op,tries):
    token=None if active.get() is not primary else (sessions[awb] if awb.startswith("eval_") else key)
    call=api if token==key else lambda *args: api(*args,token=token)
    awb=awb.split('_',2)[2] if awb.startswith('eval_') else awb
    route='shipments/'+awb
    if a=='address_update':
        if not coverage_area.city_ok(p): return 'pin'
        if token and not call('pincodes/'+p['pincode'])['serviceable']: return 'pin'

    if a=='reattempt':
        if tries and token:
            history=call(route)['timeline']
            if any(e['event']=='REATTEMPT_SCHEDULED' and op in str(e['detail']) for e in history): return 'reconciled'
            if any(e['event']=='REATTEMPT_SCHEDULED' for e in history): return 'review'
        if p['date']<str(today()): return 'review'
    if not token: return 'simulated'
    call(route+'/'+{'address_update':'address','opt_out':'opt-out','prepaid':'payment-mode'}.get(a,a),op,p)
    return 'synced'

def process(target=None):
    with lock,active.get():
        row=active.get().execute("select * from jobs where state='pending' and due<=? and ((? is null and substr(awb,1,5)!='eval_') or awb=?) order by action='opt_out' desc,rowid limit 1",(time.time(),target,target)).fetchone()
        if not row: return False
        op,awb,a,p,_,tries,_=row
        active.get().execute('update jobs set tries=tries+1 where id=?',(op,))
    try: result=deliver(awb,a,json.loads(p),op,tries)
    except httpx.HTTPStatusError as e:
        result='review' if 400<=e.response.status_code<500 and e.response.status_code not in (408,429) else 'pending'
    except (httpx.HTTPError,ValueError,KeyError): result='pending'
    if result=='pending' and tries>=4: result='review'
    with lock,active.get():
        c=get(awb)
        if c.get('operation')!=op:
            log(c,'System',a+' · superseded · '+result+' · '+op)
            save(c)
            return True
        active.get().execute('update jobs set state=?,due=? where id=?',(result,time.time()+min(300,3*2**tries),op))
        c['sync']=result
        if a!='opt_out':
            if result=='pin':
                c.update(status='open',draft={k:v for k,v in json.loads(p).items() if k!='pincode'},proposal={},action='pending',due=time.time()+1800)
                log(c,'Desk',say(c,'pin'))
            elif result!='pending': c['status']='human' if result=='review' else 'done'
        log(c,'System',a+' · '+result+' · '+op)
        if result in ('synced','reconciled','simulated'):
            c['resolved_at']=int(time.time())
            if a!='opt_out': log(c,'Desk',say(c,'success_'+a))
        elif result=='review' and a!='opt_out': log(c,'Desk',say(c,'review'))
        save(c)
    return True

def worker():
    page,next_poll,next_tick=1,0,0
    while True:
        try:
            if time.time()>=next_tick:
                tick(time.time())
                next_tick=time.time()+10
            if process(): continue
            if key and time.time()>=next_poll:
                next_poll=time.time()+10
                r=api(f'ndr?status=open&page={page}&per_page=50')
                ingest(r['data'])
                page=r['next_page'] or 1
                next_poll=time.time()+(60 if page==1 else 0)
            else: time.sleep(.5)
        except Exception as e:
            logging.warning('Worker retry %s',type(e).__name__)
            time.sleep(5)

@asynccontextmanager
async def lifespan(app):
    if not key and os.getenv("DEMO_FEED","1")!="0":
        feed=Path(os.getenv('FEED','ndr_events.jsonl'))
        if feed.exists():
            with feed.open(encoding='utf8') as f: ingest(map(json.loads,f))
        else: ingest(example(i) for i in range(12))
    threading.Thread(target=worker,daemon=True).start()
    yield

def auth(credentials:HTTPBasicCredentials=Depends(HTTPBasic(auto_error=False))):
    password=os.getenv('DESK_PASSWORD')
    if enabled() and not password: raise HTTPException(403,'Configure DESK_PASSWORD')
    if password and (not credentials or not secrets.compare_digest(credentials.password.encode(),password.encode())):
        raise HTTPException(401,headers={'WWW-Authenticate':'Basic'})

app=FastAPI(lifespan=lifespan)
desk=APIRouter(dependencies=[Depends(auth)])
@desk.get('/desk')
def home(): return FileResponse('index.html')
@desk.get('/cases')
def cases():
    with lock:
        rows=active.get().execute("""select id,json_extract(body,'$.brand'),json_extract(body,'$.reason_code'),json_extract(body,'$.status'),json_extract(body,'$.action'),json_extract(body,'$.language'),json_extract(body,'$.sync'),json_array_length(body,'$.chat'),json_extract(body,'$.resolved_at')-json_extract(body,'$.chat[0][2]'),(select count(*) from json_each(cases.body,'$.chat') where json_extract(value,'$[0]') in ('Desk','Reminder','Ops')) from cases order by rowid desc""").fetchall()
    return dict(rows=rows,live=active.get() is primary and bool(key),cost=float(os.getenv('MESSAGE_INR','0.15')))
@desk.get('/cases/{awb}')
def detail(awb):
    with lock:
        c=get(awb)
        return dict(c,choices=choices(c),customer={},address={})
@desk.post('/cases/{awb}')
def message(awb:str,x:dict):
    if awb.startswith('eval_'):
        if awb not in sessions: raise HTTPException(409,'Restart evaluation session')
        if x.get('mode','customer')=='customer': raise HTTPException(409,'Use evaluator channel')
    handle(awb,x)
    return detail(awb)

app.include_router(desk)

# Public reviewers get separate in-memory SQLite stores. Never use operator
# credentials, customer datasets or grader sessions for these requests.
previews={}
@app.get('/')
def review_home():
    return FileResponse('index.html',headers={'Cache-Control':'no-store'})

@contextmanager
def preview_store(session):
    if not re.fullmatch('[a-f0-9-]{36}',session): raise HTTPException(400)
    now=time.monotonic()
    with lock:
        for k,(last,conn) in list(previews.items()):
            if now-last>3600:
                conn.close()
                del previews[k]
        if session not in previews:
            if len(previews)>=48: raise HTTPException(503,'Demo capacity reached')
            conn=sqlite3.connect(':memory:',check_same_thread=False)
            conn.executescript(SCHEMA)
        else: conn=previews[session][1]
        previews[session]=(now,conn)
        previous=active.set(conn)
        try:
            if not conn.execute('select 1 from cases limit 1').fetchone():
                for i in range(12):
                    event=example(i)
                    event['brand']=['Riverloom','Mint Leaf','Northstar'][i%3]
                    event['customer']['preferred_language']=['en','hi','ta','hinglish'][(11-i)//3]
                    if i==11: event['reason_code']='CUSTOMER_NOT_REACHABLE'
                    ingest([event])
            tick(time.time())
            yield
        finally: active.reset(previous)

@app.get('/demo/cases')
def review_list(x_demo:str=Header()):
    with preview_store(x_demo): return cases()

@app.get('/demo/cases/{awb}')
def review_detail(awb:str,x_demo:str=Header()):
    with preview_store(x_demo): return detail(awb)

@app.post('/demo/cases/{awb}')
def review_send(awb:str,x:dict,x_demo:str=Header()):
    with preview_store(x_demo):
        if len(get(awb)['chat'])>=120: raise HTTPException(429,'Reset this demo to continue')
        handle(awb,x)
        process(awb)
        return detail(awb)


@app.get('/health')
def health():
    import llm
    return {'status':'ok','eval_enabled':enabled(),'model':os.getenv('LOCAL_MODEL','disabled'),
            'model_ready':bool(os.getenv('LOCAL_MODEL')) and llm.ready()}

@app.exception_handler(RequestValidationError)
async def invalid(request,exc):
    return JSONResponse({'detail':'Invalid request fields'},status_code=422)

class Start(BaseModel):
    awb:str=Field(pattern=r'^[a-zA-Z0-9_-]{1,100}$')
    tms_api_key:SecretStr

class Message(BaseModel):
    text:str=Field(min_length=1,max_length=1500)

def enabled():
    return os.getenv('ENABLE_EVAL','').lower() in ('1','true','yes')

def fetch(route,token):
    for attempt in range(5):
        try: return api(route,token=token)
        except httpx.HTTPStatusError as e:
            if e.response.status_code in (401,403,404):
                raise HTTPException(e.response.status_code,'TMS rejected lookup') from None
        except (httpx.HTTPError,ValueError): pass
        time.sleep(.4*2**attempt)
    raise HTTPException(503,'Sandbox unavailable')

def replies(c,start):
    return [{'text':t} for role,t,_ in c['chat'][start:] if role in ('Desk','Ops','Reminder')]

turn_locks={}
def turn_lock(cid):
    with lock: return turn_locks.setdefault(cid,threading.Lock())

@app.post('/api/eval/conversations')
def start_eval(x:Start):
    if not enabled(): raise HTTPException(404)
    token=x.tms_api_key.get_secret_value().strip()
    if not re.fullmatch(r'[!-~]{1,512}',token): raise HTTPException(422)
    tenant=hashlib.sha256(token.encode()).hexdigest()[:32]
    internal='eval_'+tenant+'_'+x.awb
    cid=hashlib.sha256((token+':'+x.awb).encode()).hexdigest()
    with turn_lock(cid):
        with lock:
            exists=active.get().execute('select 1 from cases where id=?',(internal,)).fetchone()
        if not exists:
            page=1
            while page:
                r=fetch(f'ndr?awb={x.awb}&page={page}&per_page=50',token)
                event=next((e for e in r['data'] if e['awb']==x.awb),None)
                if event: break
                page=r.get('next_page')
            if not event: raise HTTPException(404,'No NDR')
            event=copy.deepcopy(event)
            event['awb']=internal
            event['customer']['phone']=tenant+':'+event['customer']['phone']
            ingest([event])
        with lock:
            sessions[internal]=token
            conversations[cid]=internal
            c=get(internal)
        finish(internal)
        with lock: c=get(internal)
        return dict(conversation_id=cid,messages=[] if c['status']=='blocked' else replies(c,0)[:1])

conversations={}
def finish(internal):
    for _ in range(8):
        with lock:
            row=active.get().execute("select due from jobs where awb=? and state='pending'",(internal,)).fetchone()
        if not row: return
        time.sleep(max(0,row[0]-time.time()))
        process(internal)
    raise HTTPException(503,'Pending reconciliation')

@app.post('/api/eval/conversations/{id}/messages')
def eval_message(id:str,x:Message):
    if not enabled() or id not in conversations: raise HTTPException(404)
    with turn_lock(id):
        internal=conversations[id]
        with lock:
            n=len(get(internal)['chat'])
            c=handle(internal,dict(text=x.text,id=uuid.uuid4().hex))
            related=[internal]
            if c['status']=='blocked':
                related=[i for i, in active.get().execute('select id from cases where phone=?',(c['customer']['phone'],))]
                for i in related: sessions[i]=sessions[internal]
        for i in related: finish(i)
        with lock:
            c=get(internal)
            if c.get('sync')=='review': raise HTTPException(502,'Write needs review')
            return dict(messages=replies(c,n))

# Capability links are time-limited, held in memory and scoped to one shipment.
# The receiver never gets a desk password, phone, raw chat or grader credentials.
from contextlib import nullcontext
from voice_prompts import PROMPTS
invites={}

def issue_invite(awb,session=None):
    with lock:
        c=get(awb)
        if awb.startswith('eval_') or c['status']!='open' or c.get('answered') or c.get('ring'):
            raise HTTPException(409,'Only unanswered non-grader conversations are eligible.')
        now=time.time()
        for token,(expires,sid,item) in list(invites.items()):
            if expires<=now or (session==sid and item==awb): invites.pop(token)
        token=secrets.token_urlsafe(32)
        invites[token]=(now+7200,session,awb)
        return {'url':'/voice#'+token}

@app.post('/calls/{awb}',dependencies=[Depends(auth)])
def invite_operator(awb:str):
    return issue_invite(awb)

@app.post('/demo/calls/{awb}')
def invite_demo(awb:str,x_demo:str=Header()):
    with preview_store(x_demo): return issue_invite(awb,x_demo)

@app.get('/voice')
def receiver():
    return FileResponse('voice.html',headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer'})

@app.get('/voice/audio/{lang}')
def audio_prompt(lang:str):
    if lang not in PROMPTS: raise HTTPException(404)
    path=Path('prompt-'+lang+'.wav')
    if not path.exists(): raise HTTPException(404)
    return FileResponse(path,media_type='audio/wav')

@app.post('/voice/session')
def call_state(x:dict,x_call:str=Header()):
    with lock:
        entry=invites.get(x_call)
        if not entry or entry[0]<=time.time(): raise HTTPException(410)
        _,sid,awb=entry
        if sid and sid not in previews: raise HTTPException(410)
        with (preview_store(sid) if sid else nullcontext()),active.get():
            now=time.time()
            c=get(awb)
            action=x.get('action','poll')
            state=c.get('ring','waiting')
            if c['status']!='open' or c.get('answered') or state in ('ended','missed'):
                return {'state':'ended'}
            if action=='enable' and not c.get('voice_opt'):
                c.update(voice_opt=True,fast_voice=bool(sid))
                if sid: c['due']=now+5
                log(c,'System','Customer opted in to one browser call')
            elif action=='disable':
                c.update(voice_opt=False,ring='ended',fast_voice=False,due=now+1800)
                log(c,'System','Customer disabled voice or declined call')
            elif action=='answer' and state=='calling':
                c.update(ring='connected',due=now+90)
                log(c,'System','Browser call answered')
            elif action in ('1','2','3') and state=='connected':
                c.update(ring='ended',voice_opt=False,answered=True,due=None)
                log(c,'System','Browser keypad · '+action)
                if action=='1':
                    c.pop('proposal',None)
                    if 'reattempt' in policy(c).get('allowed_actions',['reattempt']):
                        log(c,'Desk',schedule(c,'reattempt',today(),{}))
                    else: c['status']='human'
                if action=='2': c['status']='human'
                log(c,'System',{'1':'Continue in chat','2':'Transferred to desk','3':'Call ended'}[action])
            elif action not in ('poll','enable'):
                raise HTTPException(409)
            if action!='poll': save(c)
            return dict(state=c.get('ring','waiting'),enabled=bool(c.get('voice_opt')),
                        reminded=bool(c.get('reminded')),demo=bool(sid),language=c['language'])
