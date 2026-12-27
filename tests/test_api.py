import unittest,tempfile,os,pathlib
tmp=tempfile.TemporaryDirectory();os.environ['PG_DB']=str(pathlib.Path(tmp.name)/'test.sqlite3')
from fastapi.testclient import TestClient
from backend.app import app
from ml.patterns import simulate
PASS='PG-SYNTHETIC-2026'
def client(u=None):
 c=TestClient(app)
 if u: assert c.post('/api/login',json={'user':u,'password':PASS}).status_code==200
 return c
class Workflow(unittest.TestCase):
 def test_01_health_and_auth(self):
  c=client();self.assertTrue(c.get('/api/health').json()['model_ready']);self.assertEqual(c.get('/api/dashboard').status_code,401);self.assertEqual(c.post('/api/login',json={'user':'patient-a','password':'wrong'}).status_code,401)
 def test_02_model_real_inference(self):
  c=client('patient-a')
  for i,p in enumerate(['routine_motion','oscillatory_pattern','low_motion','impact_pattern']):
   r=c.post('/api/simulate',json={'device_id':'PG-SIM-001','scenario':p,'event_id':f'patterns-{i}'})
   self.assertEqual(r.status_code,200);self.assertEqual(r.json()['pattern'],p);self.assertGreater(r.json()['confidence'],.7)
  self.assertEqual(c.get('/api/model').status_code,403);self.assertEqual(client('clinician').get('/api/model').json()['test_windows'],640);self.assertEqual(len(c.get('/api/events/patterns-0/window.csv').text.splitlines()),129);self.assertEqual(client('caregiver').get('/api/events/patterns-0/window.csv').status_code,403);self.assertEqual(client('patient-b').get('/api/events/patterns-0/window.csv').status_code,404)
 def test_03_dedup_and_conflict(self):
  c=client('patient-a');p={'device_id':'PG-SIM-001','scenario':'routine_motion','event_id':'dupe-001'};self.assertFalse(c.post('/api/simulate',json=p).json()['deduplicated']);self.assertTrue(c.post('/api/simulate',json=p).json()['deduplicated']);self.assertEqual(c.post('/api/simulate',json={**p,'scenario':'low_motion'}).status_code,409)
 def test_04_scope(self):
  a=client('patient-a');b=client('patient-b');cg=client('caregiver');cl=client('clinician');ad=client('admin')
  self.assertEqual(a.post('/api/simulate',json={'device_id':'PG-SIM-002','scenario':'low_motion','event_id':'forbidden'}).status_code,403)
  self.assertEqual(b.post('/api/simulate',json={'device_id':'PG-SIM-002','scenario':'low_motion','event_id':'private-b'}).status_code,200)
  for x in (a,cg,cl,ad):self.assertFalse(any(e['id']=='private-b' for e in x.get('/api/dashboard').json()['events']))
  self.assertEqual(cg.post('/api/events/private-b/ack',json={}).status_code,404)
 def test_05_ack_roles_and_notes(self):
  a=client('patient-a');cg=client('caregiver');cl=client('clinician');a.post('/api/simulate',json={'device_id':'PG-SIM-001','scenario':'impact_pattern','event_id':'ack-001'})
  self.assertEqual(a.post('/api/events/ack-001/ack',json={}).status_code,403);self.assertEqual(cl.post('/api/events/ack-001/ack',json={}).status_code,403);self.assertEqual(cg.post('/api/events/ack-001/ack',json={}).status_code,200)
  self.assertEqual(a.post('/api/events/ack-001/note',json={'note':'=1+1'}).status_code,200)
  self.assertIn("'=1+1",a.get('/api/export.csv').text);self.assertTrue(next(x for x in a.get('/api/dashboard').json()['events'] if x['id']=='ack-001')['ack_at'])
 def test_06_sensor_schema_unknown(self):
  c=client('patient-a');d={'event_id':'bad-data','device_id':'PG-SIM-001','samples':[[0]*6]*128,'battery':89};self.assertEqual(c.post('/api/ingest',json={**d,'source':'real'}).status_code,422);self.assertEqual(c.post('/api/ingest',json=d).json()['pattern'],'unknown')
  self.assertEqual(c.post('/api/ingest',json={**d,'event_id':'wrong-shape','samples':[[0]*2]*128}).status_code,422)
 def test_07_device_tokens_and_revocation(self):
  ad=client('admin');p=client('patient-a');self.assertEqual(p.post('/api/devices/PG-SIM-001/token',json={}).status_code,403)
  token=ad.post('/api/devices/PG-SIM-001/token',json={}).json()['token'];c=client();payload={'event_id':'device-token','device_id':'PG-SIM-001','samples':simulate('routine_motion',123).tolist(),'battery':80}
  self.assertEqual(c.post('/api/ingest',json=payload,headers={'Authorization':'Bearer '+token}).status_code,200)
  self.assertEqual(ad.post('/api/devices/PG-SIM-001/revoke',json={}).status_code,200);self.assertEqual(c.post('/api/ingest',json={**payload,'event_id':'revoked'},headers={'Authorization':'Bearer '+token}).status_code,401)
  ad.post('/api/devices/PG-SIM-001/token',json={})
 def test_08_cloud_scope_and_safe_failure(self):
  p=client('patient-a');a=client('admin');self.assertEqual(p.post('/api/cloud/sync',json={}).status_code,403);self.assertEqual(a.post('/api/cloud/sync',json={}).status_code,409)
 def test_09_logout_and_csrf(self):
  c=client('patient-a');self.assertEqual(c.post('/api/logout',headers={'Origin':'https://other.invalid'}).status_code,403);self.assertEqual(c.post('/api/logout').status_code,200);self.assertEqual(c.get('/api/me').status_code,401)
if __name__=='__main__':unittest.main()
