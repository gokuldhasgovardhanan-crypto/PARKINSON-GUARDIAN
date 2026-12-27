# Parkinson Guardian — research software 1.1 (hosted candidate)

The original local prototype is retained. See [hosted setup](docs/VERCEL_DEPLOY.md) for the separate Vercel/PostgreSQL path. The serverless build uses the original trained CNN tensors via NumPy; the full held-out synthetic test reproduced 640/640 correct, and local API tests passed. Hosted PostgreSQL connectivity and Vercel deployment remain to be tested with private configuration.
A functional local-first prototype of the proposed Parkinson Guardian platform. **Synthetic data only. This is not a clinical, diagnosis, fall-prevention or emergency-response system.** No real patients, no real sensor connection, no clinical accuracy claims.
## Run
Windows: extract this zip, install Python 3.12, open PowerShell in the folder, run ` .\START_WINDOWS.ps1 ` and open http://127.0.0.1:8000. Linux/macOS: `sh START_LINUX.sh`. First installation needs internet for official Python/PyTorch packages (CPU wheel is large). Frontend bundle already included. No paid services required; no Node required to run the compiled frontend. Use a proper local Python environment. Local-only default login is intentional; do not expose this server to the network or enter real medical details.
## Test accounts
Select one of five fictional roles on the sign-in page. Local research password: PG-SYNTHETIC-2026. Set PG_DEMO_PASSWORD to a different private passphrase before creating a new local database if desired. The password is hashed with scrypt and sessions use random server-side tokens in HttpOnly, SameSite cookies. These are test accounts, never production credentials.
- Patient A and Patient B: separate records/devices, synthetic stream, notes, offline queue, CSV.
- Caregiver: consented demo profile A only; acknowledgement (not actual delivery).
- Clinician: read-only profile A only; review/export.
- Admin: device key issuance/revocation and optional cloud mirror; no direct patient event response access.
## Role-adaptive workspace in 1.1
Patient screens prioritise own recording and notes. Caregiver screens prioritise plain-language event explanations (what was observed, data quality, synthetic score and review action), pending review and timestamp/freshness, with Tamil help on the at-a-glance card. Clinician sees authorised raw windows and model evaluation, not treatment recommendations. Admin sees device operations and model registry without patient timelines. Model metadata is restricted server-side to clinician/admin.
## Features
React/Vite responsive teal/mint/warm-white UI; FastAPI HTTP API + SQLite local event store; role-scoped reads, authenticated device ingestion, compressed raw synthetic windows with role-restricted CSV, idempotent replay, event review and notes; explicit synthetic generator, offline queue, service-worker app shell, model lab, downloadable CSV; cloud schema in dedicated Supabase; model metadata and confusion matrix. No real notification, SMS, Bluetooth device or commercial feature is asserted.
## Actual ML
PyTorch CPU 2.8 1D CNN in ml/train.py, with three convolutional layers and global pooling. Trained on 2,880 synthetic 128x6 input windows; 512 validation and 640 test from non-overlapping simulated subject groups (36/8/10). The held-out test yielded accuracy 100% on only the controlled generator. That metric is not representative of real human movement, Parkinson's diagnosis, tremor, freezing or falls. Model predicts four synthetic patterns; malformed and missing data, unavailable weights and low confidence explicitly return unknown. A future real model requires approved representative datasets and independent participant-level validation.
Model weights and measured metrics included. Reproduce inside the Python environment: `python -m ml.train`.
## Tests
`python -m unittest discover -s tests -p test_api.py -v`. Browser smoke script included; install Playwright and its Chromium binary for UI testing. Build React from source: `cd frontend && npm ci && npm run build`.
API docs: http://127.0.0.1:8000/docs. Device contract and optional cloud setup in docs/.
## Scope and safety
The physically assembled ankle band is not present. Device data must remain explicitly synthetic. No ML predictions should guide patient care; no emergency messages are automatically sent. Browser storage contains queued test scenario requests only, keyed by fictional profile; no real patient records allowed. On a device with access to local files, protect the database as needed; do not claim local encryption or certified privacy protections. Server stores no external service keys in this package. Any live app deployment, access changes, paid services or real-patient validation is a separate task.
