# Parkinson Guardian hosted synthetic deployment candidate
This is not a medical device. Do not enter real patient information, connect real health sensors, or rely on it for emergency assistance.

Vercel's Python size and ephemeral filesystem constraints mean the mounted application uses the same trained model tensors with lightweight NumPy inference and a separate PostgreSQL private schema. The original train.py and model.pt are preserved for research training, but are not required by hosted inference. Local use continues with SQLite.

## Setup
- Import the private project repository into Vercel; project root is the repository root. FastAPI preset, no extra root path.
- Use only the dedicated Parkinson Guardian Supabase project `qvwschfbxgkstafkbyuj`. Do not use ForensicChain DB.
- Put a secret transaction pooler PostgreSQL URL in `PG_DATABASE_URL`, production/preview as appropriate. Do not use public anon or service REST keys for database connections. The app verifies the project ref. Use an appropriately permissioned server-only PostgreSQL role. Provision the private guardian_private schema owned by the least-privilege guardian_vercel login role before startup; require no database-wide CREATE privilege, and grant no anonymous/public access. First startup creates only tables in that private schema.
- Put a new unique 16+ character secret in `PG_DEMO_PASSWORD` privately, never in source or chat. Hosted accounts are fictional, password only for restricted testing. Shared test passphrase is not suitable for real patients or broad production access.
- Build the frontend with `cd frontend && npm ci && VITE_PG_HOSTED=1 npm run build` before deployment; it is bundled in this release. Keep the hosted build private for authorised reviewers.
- Check /api/health, sign in with test accounts, record a synthetic window, verify persisted event across requests, role filtering, acknowledgement, CSV and sign-out. Never count a deployment URL as a verified workflow without these checks.
- Cloud sync mirror is optional and only enabled with its own server key; PostgreSQL persistence does not need it.
- Hosted external device keys, arbitrary signal uploads and free-text notes are blocked so accidental medical identifiers are not uploaded. No real data can be used.

The complete local API regression and separate held-out synthetic parity test are required; actual cloud interaction must be verified after credentials are configured.
