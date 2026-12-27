"""Server-only PostgreSQL adapter for Vercel cloud research workspace.
All persistent records live in the dedicated private schema. No exposed API grants.
"""
import os, re
from urllib.parse import urlparse, unquote
PROJECT="qvwschfbxgkstafkbyuj"
def connection_url():
    url=os.getenv('PG_DATABASE_URL') or os.getenv('POSTGRES_URL')
    if not url:raise RuntimeError('Private PG_DATABASE_URL is required for hosted synthetic workspace')
    u=urlparse(url)
    if u.scheme not in ('postgresql','postgres') or not u.hostname:raise RuntimeError('Invalid database connection configuration')
    direct=(u.hostname==f'db.{PROJECT}.supabase.co')
    pool=(u.hostname.endswith('.pooler.supabase.com') and (unquote(u.username or '').split('.')[-1]==PROJECT))
    if not (direct or pool):raise RuntimeError('Refusing database outside dedicated Parkinson Guardian project')
    return url
class Row(dict):
    def __getitem__(self,key):
        return tuple(self.values())[key] if isinstance(key,int) else super().__getitem__(key)
def row_factory(cursor):
    names=[c.name for c in cursor.description] if cursor.description else []
    return lambda row:Row(zip(names,row))
class Adapter:
    def __init__(self,d):self.d=d
    def execute(self,sql,params=()):
        add_conflict=sql.lstrip().upper().startswith('INSERT OR IGNORE ')
        if add_conflict:
            sql=re.sub(r'INSERT OR IGNORE', 'INSERT',sql,count=1,flags=re.I)+' ON CONFLICT DO NOTHING'
        sql=sql.replace('INTEGER PRIMARY KEY AUTOINCREMENT','BIGSERIAL PRIMARY KEY').replace(' BLOB',' BYTEA').replace(' REAL',' DOUBLE PRECISION')
        if params:
            sql=sql.replace('%','%%').replace('?','%s')
            return self.d.execute(sql,tuple(params))
        return self.d.execute(sql)
    def executescript(self,script):
        for statement in script.split(';'):
            if statement.strip():self.execute(statement)
def connect():
    import psycopg
    d=psycopg.connect(connection_url(),sslmode='require',connect_timeout=8,prepare_threshold=None,row_factory=row_factory)
    d.execute('SET LOCAL search_path TO guardian_private')
    return d
def lock_schema(d):
    d.execute("SELECT pg_advisory_xact_lock(784106117)")
    if not d.execute("SELECT 1 FROM pg_namespace WHERE nspname = 'guardian_private'").fetchone():
        raise RuntimeError("Private guardian_private schema must be provisioned before hosted startup")
    d.execute("REVOKE ALL ON SCHEMA guardian_private FROM PUBLIC")
    d.execute("REVOKE ALL ON SCHEMA guardian_private FROM anon, authenticated")
    d.execute("SET LOCAL search_path TO guardian_private")
def protect_tables(d):
    d.execute("REVOKE ALL ON ALL TABLES IN SCHEMA guardian_private FROM PUBLIC, anon, authenticated")
    d.execute("REVOKE ALL ON ALL SEQUENCES IN SCHEMA guardian_private FROM PUBLIC, anon, authenticated")
