import zlib, base64, os, sqlite3, secrets, hashlib, json, time, csv, io, pathlib, hmac, datetime, sys, threading
from contextlib import contextmanager
from fastapi import FastAPI, Request, HTTPException, Response
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
import numpy as np
from ml.patterns import CLASSES,N,RATE,simulate
ROOT=pathlib.Path(__file__).resolve().parent.parent
DB=os.getenv('PG_DB',str(ROOT/'data'/'guardian.sqlite3'))
HOSTED=os.getenv('VERCEL')=='1' or os.getenv('PG_HOSTED')=='1'
if HOSTED:
    from backend import postgres
    DEMO_PASSWORD=os.getenv('PG_DEMO_PASSWORD','')
    if len(DEMO_PASSWORD)<16 or DEMO_PASSWORD=='PG-SYNTHETIC-2026':raise RuntimeError('Set private PG_DEMO_PASSWORD (minimum 16 characters) before hosted startup')
    postgres.connection_url()
else:
    pathlib.Path(DB).parent.mkdir(exist_ok=True,parents=True)
    DEMO_PASSWORD=os.getenv('PG_DEMO_PASSWORD','PG-SYNTHETIC-2026')
app=FastAPI(title='Parkinson Guardian',version='1.0.0')
def utc(): return datetime.datetime.now(datetime.timezone.utc).isoformat()
def hash_token(v):return hashlib.sha256(v.encode()).hexdigest()
def password_hash(p,salt): return hashlib.scrypt(p.encode(),salt=bytes.fromhex(salt),n=2**14,r=8,p=1).hex()
@contextmanager
def db():
    if HOSTED:
        d=postgres.connect()
        proxy=postgres.Adapter(d)
    else:
        d=sqlite3.connect(DB,timeout=15);d.row_factory=sqlite3.Row;d.execute('PRAGMA foreign_keys=ON');proxy=d
    try:
        yield proxy;d.commit()
    except: d.rollback();raise
    finally:d.close()
def init():
    with db() as d:
        if HOSTED:postgres.lock_schema(d.d)
        d.executescript('''
        CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,name TEXT NOT NULL,role TEXT NOT NULL,salt TEXT NOT NULL,pw TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY,uid TEXT REFERENCES users(id),expires REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS devices(id TEXT PRIMARY KEY,owner TEXT REFERENCES users(id),name TEXT,battery REAL,last_seen TEXT,token_hash TEXT,revoked INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS grants(viewer TEXT REFERENCES users(id),owner TEXT REFERENCES users(id),active INTEGER DEFAULT 1,PRIMARY KEY(viewer,owner));
        CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY,device_id TEXT REFERENCES devices(id),owner TEXT REFERENCES users(id),ts TEXT NOT NULL,pattern TEXT NOT NULL,confidence REAL,quality TEXT,source TEXT NOT NULL,model_version TEXT,features TEXT NOT NULL,payload_hash TEXT NOT NULL,ack_by TEXT,ack_at TEXT,note TEXT);
        CREATE TABLE IF NOT EXISTS raw_windows(event_id TEXT PRIMARY KEY REFERENCES events(id), encoding TEXT NOT NULL, payload BLOB NOT NULL);
        CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY AUTOINCREMENT, actor TEXT,action TEXT,ref TEXT,ts TEXT);
        CREATE INDEX IF NOT EXISTS ix_events_owner ON events(owner,ts);
        ''')
        for uid,name,role in [('patient-a','Asha – fictional profile','patient'),('patient-b','Ravi – fictional profile','patient'),('caregiver','Caregiver demo','caregiver'),('clinician','Clinician reviewer','clinician'),('admin','Device administrator','admin')]:
            if not d.execute('SELECT 1 FROM users WHERE id=?',(uid,)).fetchone():
                salt=secrets.token_hex(16);d.execute('INSERT OR IGNORE INTO users VALUES(?,?,?,?,?)',(uid,name,role,salt,password_hash(DEMO_PASSWORD,salt)))
        d.execute("INSERT OR IGNORE INTO devices(id,owner,name,battery) VALUES('PG-SIM-001','patient-a','Guardian A (synthetic)',NULL)")
        d.execute("INSERT OR IGNORE INTO devices(id,owner,name,battery) VALUES('PG-SIM-002','patient-b','Guardian B (synthetic)',NULL)")
        for u in ('caregiver','clinician'): d.execute("INSERT OR IGNORE INTO grants VALUES(?,?,1)",(u,'patient-a'))
        if HOSTED:postgres.protect_tables(d.d)
init()
MODEL=None;METRICS=None;lock=threading.Lock()
def load_model():
    global MODEL,METRICS
    with lock:
        if MODEL is None:
            try:
                from ml.infer import load
                MODEL=load();METRICS=json.loads((ROOT/'ml'/'metrics.json').read_text())
            except (ImportError,FileNotFoundError):return None
        return MODEL
def predict(a):
    if a.shape!=(N,6) or not np.isfinite(a).all() or np.abs(a).max()>12 or np.allclose(a,0):return ('unknown',None,'invalid_or_missing','not_applicable')
    m=load_model()
    if m is None:return ('unknown',None,'model_unavailable','not_loaded')
    from ml.infer import scores
    p=scores(a.T[None,...],m)[0]
    v=float(p.max());return (CLASSES[int(p.argmax())] if v>=.70 else 'unknown',v,'synthetic_valid','synthetic-cnn-1.0')
@app.middleware('http')
async def protect(request:Request,call_next):
    if request.method in ('POST','PUT','PATCH','DELETE'):
        origin=request.headers.get('origin')
        if origin and origin!=('https://'+request.headers['host'] if HOSTED else str(request.base_url).rstrip('/')):return JSONResponse({'detail':'Cross-origin request denied'},status_code=403)
    res=await call_next(request);res.headers['X-Content-Type-Options']='nosniff';res.headers['X-Frame-Options']='DENY';res.headers['Cache-Control']='no-store' if request.url.path.startswith('/api/') else 'no-cache';return res
def who(req,d):
    token=req.cookies.get('pg_session','')
    u=d.execute('SELECT u.id,u.name,u.role FROM sessions s JOIN users u ON s.uid=u.id WHERE s.token_hash=? AND s.expires>?',(hash_token(token),time.time())).fetchone()
    if not u:raise HTTPException(401,'Sign in required')
    return dict(u)
def visible(d,u):
    if u['role']=='patient':return [u['id']]
    if u['role'] in ('caregiver','clinician'):return [r[0] for r in d.execute('SELECT owner FROM grants WHERE viewer=? AND active=1',(u['id'],))]
    return []
def audit(d,user,action,ref):d.execute('INSERT INTO audit(actor,action,ref,ts) VALUES(?,?,?,?)',(user,action,ref,utc()))
class Login(BaseModel):
    model_config=ConfigDict(extra='forbid')
    user:str
    password:str=Field(min_length=1,max_length=128)
@app.get('/api/health')
def health(): return {'status':'ready','mode':'synthetic hosted' if HOSTED else 'synthetic local','database':'PostgreSQL' if HOSTED else 'SQLite','model_ready':bool(load_model())}
@app.post('/api/login')
def login(x:Login,res:Response):
    with db() as d:
        u=d.execute('SELECT * FROM users WHERE id=?',(x.user,)).fetchone()
        if not u or not hmac.compare_digest(u['pw'],password_hash(x.password,u['salt'])):raise HTTPException(401,'Invalid research workspace credentials')
        v=secrets.token_urlsafe(32);d.execute('INSERT INTO sessions VALUES(?,?,?)',(hash_token(v),u['id'],time.time()+3600*8));audit(d,u['id'],'login',u['id'])
        res.set_cookie('pg_session',v,httponly=True,samesite='strict',secure=HOSTED or os.getenv('PG_HTTPS')=='1',max_age=28800);return {'id':u['id'],'name':u['name'],'role':u['role']}
@app.post('/api/logout')
def logout(req:Request,res:Response):
    with db() as d:d.execute('DELETE FROM sessions WHERE token_hash=?',(hash_token(req.cookies.get('pg_session','')),))
    res.delete_cookie('pg_session');return {'ok':True}
@app.get('/api/me')
def me(req:Request):
    with db() as d:return who(req,d)
@app.get('/api/dashboard')
def dash(req:Request):
    with db() as d:
        u=who(req,d);owners=visible(d,u);vs=','.join('?'*len(owners)) or 'NULL'
        events=[dict(r) for r in d.execute(f'SELECT id,device_id,owner,ts,pattern,confidence,quality,source,model_version,features,ack_by,ack_at,note FROM events WHERE owner IN ({vs}) ORDER BY ts DESC LIMIT 200',owners)]
        query='SELECT id,owner,name,battery,last_seen,revoked FROM devices'+('' if u['role']=='admin' else f' WHERE owner IN ({vs})')
        devices=[dict(r) for r in d.execute(query,[] if u['role']=='admin' else owners)]
        for r in events:r['features']=json.loads(r['features'])
        return {'user':u,'devices':devices,'events':events,'counts':{'events':len(events),'candidates':sum(x['pattern'] not in ('routine_motion','unknown') for x in events),'unacknowledged':sum(x['pattern'] not in ('routine_motion','unknown') and not x['ack_at'] for x in events)},'mode':'synthetic only'}
class Window(BaseModel):
    model_config=ConfigDict(extra='forbid')
    event_id:str=Field(min_length=4,max_length=100)
    device_id:str=Field(max_length=100)
    samples:list[list[float]]=Field(min_length=N,max_length=N)
    battery:float=Field(ge=0,le=100)
    source:str='synthetic'
    sample_rate:int=RATE
    captured_at:str|None=None
class Scenario(BaseModel):
    device_id:str
    scenario:str
    event_id:str
    battery:float=Field(default=85,ge=0,le=100)
    captured_at:str|None=None
class Text(BaseModel):
    note:str=Field(max_length=500)
def ingest(d,dev, payload,actor):
    if payload.source!='synthetic' or payload.sample_rate!=RATE:raise HTTPException(422,'Only 50 Hz synthetic research windows accepted')
    try:a=np.asarray(payload.samples,dtype=np.float32)
    except ValueError:raise HTTPException(422,'Expected 128 rows of 6 axes')
    if a.shape!=(N,6) or not np.isfinite(a).all():raise HTTPException(422,'Expected 128 finite rows of 6 axes')
    raw=payload.model_dump_json();ph=hash_token(raw);old=d.execute('SELECT payload_hash,pattern FROM events WHERE id=?',(payload.event_id,)).fetchone()
    if old:
        if old['payload_hash']!=ph:raise HTTPException(409,'Event ID collision')
        return {'deduplicated':True,'pattern':old['pattern'],'event_id':payload.event_id}
    label,confidence,quality,mv=predict(a)
    ts=utc()
    if payload.captured_at:
        try: dt=datetime.datetime.fromisoformat(payload.captured_at.replace('Z','+00:00'))
        except ValueError:raise HTTPException(422,'Invalid capture timestamp')
        if dt.tzinfo is None:raise HTTPException(422,'Timestamp must include timezone')
        if abs((datetime.datetime.now(datetime.timezone.utc)-dt).total_seconds())>31*86400:raise HTTPException(422,'Timestamp outside synthetic retention window')
        ts=dt.astimezone(datetime.timezone.utc).isoformat()
    vals={'ax_rms':float(np.sqrt(np.mean(a[:,0]**2))),'gyro_rms':float(np.sqrt(np.mean(a[:,3]**2))),'peak_z':float(np.abs(a[:,2]).max()),'sample_count':N,'preview':[round(float(v),4) for v in a[:,0][::4]]}
    d.execute('INSERT INTO events(id,device_id,owner,ts,pattern,confidence,quality,source,model_version,features,payload_hash) VALUES(?,?,?,?,?,?,?,?,?,?,?)',(payload.event_id,dev['id'],dev['owner'],ts,label,confidence,quality,'synthetic',mv,json.dumps(vals),ph))
    d.execute('INSERT INTO raw_windows(event_id,encoding,payload) VALUES(?,?,?)',(payload.event_id,'zlib-float32le-128x6',zlib.compress(a.astype('<f4').tobytes())));d.execute('UPDATE devices SET battery=?,last_seen=? WHERE id=?',(payload.battery,utc(),dev['id']));audit(d,actor,'ingest',payload.event_id)
    return {'deduplicated':False,'pattern':label,'confidence':confidence,'quality':quality,'event_id':payload.event_id}
def dev_access(d,u,dev_id):
    dev=d.execute('SELECT * FROM devices WHERE id=? AND revoked=0',(dev_id,)).fetchone()
    if not dev:raise HTTPException(404,'Device unavailable')
    if u['role']!='patient' or dev['owner']!=u['id']:raise HTTPException(403,'Only device owner can ingest')
    return dev
@app.post('/api/ingest')
def api_ingest(payload:Window,req:Request):
    if HOSTED:raise HTTPException(403,'Hosted research demo accepts only server-generated synthetic scenarios')
    with db() as d:
        auth=req.headers.get('authorization','')
        if auth.startswith('Bearer '):
            dev=d.execute('SELECT * FROM devices WHERE id=? AND token_hash=? AND revoked=0',(payload.device_id,hash_token(auth[7:]))).fetchone()
            if not dev:raise HTTPException(401,'Invalid device identity')
            return ingest(d,dev,payload,dev['id'])
        u=who(req,d);return ingest(d,dev_access(d,u,payload.device_id),payload,u['id'])
@app.post('/api/simulate')
def simulation(x:Scenario,req:Request):
    if x.scenario not in CLASSES:raise HTTPException(422,'Unknown scenario')
    seed=int(hash_token(x.event_id)[:8],16)
    sample=simulate(x.scenario,seed,1000).tolist()
    payload=Window(event_id=x.event_id,device_id=x.device_id,samples=sample,battery=x.battery,captured_at=x.captured_at)
    with db() as d:
        u=who(req,d);return ingest(d,dev_access(d,u,x.device_id),payload,u['id'])
@app.post('/api/events/{event_id}/ack')
def ack(event_id:str,req:Request):
    with db() as d:
        u=who(req,d);e=d.execute('SELECT owner,ack_at FROM events WHERE id=?',(event_id,)).fetchone()
        if not e or e['owner'] not in visible(d,u):raise HTTPException(404,'Event unavailable')
        if u['role']!='caregiver':raise HTTPException(403,'Caregiver acknowledgement only')
        if not e['ack_at']:
            d.execute('UPDATE events SET ack_by=?,ack_at=? WHERE id=?',(u['id'],utc(),event_id));audit(d,u['id'],'acknowledge',event_id)
        return {'ok':True}
@app.post('/api/events/{event_id}/note')
def note(event_id:str,x:Text,req:Request):
    if HOSTED and x.note:raise HTTPException(422,'Hosted synthetic demo does not store free-text notes')
    with db() as d:
        u=who(req,d); e=d.execute('SELECT owner FROM events WHERE id=?',(event_id,)).fetchone()
        if not e or e['owner'] not in visible(d,u):raise HTTPException(404,'Event unavailable')
        if u['role']!='patient':raise HTTPException(403,'Owner notes only')
        d.execute('UPDATE events SET note=? WHERE id=?',(x.note,event_id));audit(d,u['id'],'note',event_id);return {'ok':True}
@app.post('/api/devices/{dev_id}/token')
def mint_token(dev_id:str,req:Request):
    if HOSTED:raise HTTPException(403,'Device keys are available only in local synthetic mode')
    with db() as d:
        u=who(req,d)
        if u['role']!='admin':raise HTTPException(403,'Device administrator only')
        token=secrets.token_urlsafe(32)
        if not d.execute('UPDATE devices SET token_hash=?,revoked=0 WHERE id=?',(hash_token(token),dev_id)).rowcount:raise HTTPException(404,'Device unavailable')
        audit(d,u['id'],'provision',dev_id);return {'token':token,'device_id':dev_id,'mode':'synthetic test only'}
@app.post('/api/devices/{dev_id}/revoke')
def revoke(dev_id:str,req:Request):
    if HOSTED:raise HTTPException(403,'Device revocation is available only in local synthetic mode')
    with db() as d:
        u=who(req,d)
        if u['role']!='admin':raise HTTPException(403,'Device administrator only')
        if not d.execute('UPDATE devices SET token_hash=NULL,revoked=1 WHERE id=?',(dev_id,)).rowcount:raise HTTPException(404,'Device unavailable')
        audit(d,u['id'],'revoke',dev_id);return {'ok':True}
@app.get('/api/events/{event_id}/window.csv')
def raw_export(event_id:str,req:Request):
    with db() as d:
        u=who(req,d)
        e=d.execute('SELECT owner FROM events WHERE id=?',(event_id,)).fetchone()
        if not e or e['owner'] not in visible(d,u):raise HTTPException(404,'Event unavailable')
        if u['role'] not in ('patient','clinician'):raise HTTPException(403,'Raw window export restricted to owner or authorised clinician')
        row=d.execute('SELECT payload FROM raw_windows WHERE event_id=?',(event_id,)).fetchone()
        if not row:raise HTTPException(404,'Raw window unavailable')
    a=np.frombuffer(zlib.decompress(row[0]),dtype='<f4').reshape(N,6)
    o=io.StringIO();w=csv.writer(o);w.writerow(['sample','ax','ay','az','gx','gy','gz'])
    for i,r in enumerate(a):w.writerow([i,*map(float,r)])
    return Response(o.getvalue(),media_type='text/csv',headers={'Content-Disposition':'attachment; filename=synthetic-sensor-window.csv'})

@app.get('/api/model')
def modelinfo(req:Request):
    with db() as d:
        u=who(req,d)
        if u['role'] not in ('clinician','admin'):raise HTTPException(403,'Model evaluation restricted to clinician and device administrator')
    load_model();return METRICS or {'name':'No trained model installed','data':'No clinical claims','test_accuracy':None}
@app.get('/api/export.csv')
def export(req:Request):
    data=dash(req); out=io.StringIO();w=csv.writer(out)
    w.writerow(['event_id','device','timestamp','synthetic_pattern','synthetic_confidence','quality','acknowledged','note'])
    # Prevent spreadsheet formula injection in owner note.
    def clean(x):return "'"+x if isinstance(x,str) and x[:1] in '=+-@' and x else x
    for e in data['events']:w.writerow([clean(e[k]) for k in ('id','device_id','ts','pattern','confidence','quality','ack_at','note')])
    return Response(out.getvalue(),media_type='text/csv',headers={'Content-Disposition':'attachment; filename=parkinson-guardian-synthetic.csv'})
from backend import cloud
@app.get('/api/cloud/status')
def cloud_status(req:Request):
    with db() as d:who(req,d)
    return {'project':'PARKINSON-GUARDIAN','url':cloud.URL,'configured':cloud.configured(),'mode':'synthetic persistent PostgreSQL' if HOSTED else 'synthetic server-only sync','hosted':HOSTED}
@app.post('/api/cloud/sync')
def cloud_sync(req:Request):
    with db() as d:
        u=who(req,d)
        if u['role']!='admin':raise HTTPException(403,'Device administrator only')
        if not cloud.configured():raise HTTPException(409,'Private server key must be configured; cloud has no public data permissions')
        devs=[{'id':r['id'],'owner_label':r['owner'],'battery':r['battery'],'last_seen':r['last_seen'],'revoked':bool(r['revoked']),'synthetic':True} for r in d.execute("SELECT * FROM devices WHERE id LIKE 'PG-SIM-%'")]
        evs=[{'id':r['id'],'device_id':r['device_id'],'owner_label':r['owner'],'captured_at':r['ts'],'pattern':r['pattern'],'confidence':r['confidence'],'quality':r['quality'],'model_version':r['model_version'],'features':json.loads(r['features']),'ack_by':r['ack_by'],'ack_at':r['ack_at'],'note':r['note'],'synthetic':True} for r in d.execute("SELECT * FROM events WHERE source='synthetic' ORDER BY ts DESC LIMIT 2000")]
        # Notes intentionally excluded from cloud mirror to avoid unreviewed real-world identifiers.
        for e in evs:e['note']=None
        raw=[]
        for e in evs:
            r=d.execute('SELECT encoding,payload FROM raw_windows WHERE event_id=?',(e['id'],)).fetchone()
            if r:raw.append({'event_id':e['id'],'encoding':r['encoding'],'payload_base64':base64.b64encode(r['payload']).decode(),'synthetic':True})
        try:
            cloud.send('pg_research_devices',devs);cloud.send('pg_research_events',evs);cloud.send('pg_research_windows',raw)
            if (ROOT/'ml'/'metrics.json').exists():cloud.send('pg_research_model_runs',[{'version':'synthetic-cnn-1.0','metadata':json.loads((ROOT/'ml'/'metrics.json').read_text()),'synthetic':True}])
        except RuntimeError as exc:raise HTTPException(502,str(exc))
        except Exception:raise HTTPException(502,'Cloud connection unavailable')
        audit(d,u['id'],'cloud_sync',str(len(evs)));return {'devices':len(devs),'events':len(evs),'mode':'synthetic only'}

DIST=ROOT/'frontend'/'dist'
if DIST.exists():app.mount('/',StaticFiles(directory=DIST,html=True),name='frontend')
