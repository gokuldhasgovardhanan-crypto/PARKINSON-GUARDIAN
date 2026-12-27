"""Optional server-only mirror into the separately provisioned synthetic project.
No credentials are embedded, logged, exposed to the browser or accepted from API callers.
"""
import os, httpx
URL='https://qvwschfbxgkstafkbyuj.supabase.co'
def configured():
    return bool(os.getenv('PG_SUPABASE_SERVICE_KEY'))
def send(table,rows):
    key=os.getenv('PG_SUPABASE_SERVICE_KEY')
    if not key: raise RuntimeError('Set PG_SUPABASE_SERVICE_KEY privately on the server')
    if table not in {'pg_research_devices','pg_research_events','pg_research_model_runs','pg_research_windows'}:raise ValueError('Unexpected table')
    if not rows:return
    if not all(r.get('synthetic') is True for r in rows):raise ValueError('Only synthetic records are permitted')
    headers={'apikey':key,'Prefer':'resolution=merge-duplicates,return=minimal'}
    if not key.startswith('sb_secret_'):headers['Authorization']='Bearer '+key
    for start in range(0,len(rows),100):
        response=httpx.post(URL+'/rest/v1/'+table,headers=headers,json=rows[start:start+100],timeout=15)
        if response.status_code not in (200,201,204):raise RuntimeError('Cloud rejected sync (HTTP '+str(response.status_code)+')')
