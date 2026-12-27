# Synthetic wearable integration contract
This release deliberately rejects data not labelled synthetic. It does not claim a physically connected band.
Use the administrator workspace to issue a per-device test token. Keep it private. The token is only returned once; issuing a new key revokes the previous one. To send a simulated window:
```
POST /api/ingest
Authorization: Bearer <test device token>
Content-Type: application/json
{
  "event_id": "unique-id",
  "device_id": "PG-SIM-001",
  "samples": [[0.0,0.0,1.0,0.0,0.0,0.0], ... 128 finite six-axis rows ... ],
  "battery": 85,
  "source": "synthetic",
  "sample_rate": 50
}
```
Samples are 3 acceleration axes (g) followed by 3 angular-velocity axes in the synthetic generator convention; the generator is not a calibrated physical gyro model. The server checks 128×6 size, finite values, synthetic marker, and 50 Hz sample rate. Do NOT label real wearable/patient data synthetic. An actual ESP32/MPU6050 transport and units, calibration and real dataset must be tested in a future approved engineering phase. Use `ml.patterns.simulate` for the current test.
Raw synthetic windows are stored as compressed 128×6 float32 payloads and only authorised patient/clinician profiles may export raw CSV. Local sessions are separate from device tokens. Response contains candidate pattern, confidence (synthetic ML softmax), quality and deduplication flag. Same ID + same payload repeats safely; changed payload with same ID gives HTTP 409. Unknown/invalid/missing data are not clinical alerts. Use loopback only with the synthetic profile. For real hardware connectivity, deliver a separately validated LAN/HTTPS gateway, device identity provisioning, and physical tests.
