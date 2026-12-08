# MediGrid AI — API Contracts Draft

## 1. Standard Error Format

All API errors return a consistent JSON structure without stack traces:

```json
{
  "error": {
    "code": "RBAC_FORBIDDEN",
    "message": "Role 'analyst' is not authorized for this action.",
    "request_id": "req_9f3a21",
    "timestamp": "2026-12-08T14:30:00Z"
  }
}
```

---

## 2. Canonical Shared Schemas & Validation Rules

### 2.1 Hospital (`Hospital`)
- `id`: `string` (UUID / `FAC-*`), required
- `name`: `string` (3–80 chars), required
- `city_zone`: `string` (2–50 chars)
- `contact_phone`: `string`
- `x`, `y`: `number` (`0 <= x, y <= 100`)
- `icu_beds_total`, `icu_beds_available`: `integer >= 0` (`available <= total`)
- `er_beds_total`, `er_beds_available`: `integer >= 0` (`available <= total`)
- `cold_chain_capable`: `boolean`
- `availability_source`: `"verified" | "reported" | "unknown"`
- `last_updated_at`: ISO-8601 UTC timestamp

### 2.2 Patient (`Patient`, Synthetic Only)
- `id`: `string` (`PAT-*`)
- `alias`: `string` (2–60 chars, synthetic identifier only)
- `age_group`: `string` (2–30 chars)
- `blood_group`: `"A+" | "A-" | "B+" | "B-" | "O+" | "O-" | "AB+" | "AB-"`
- `assigned_facility_id`: `string` (valid `Hospital.id`)
- `status`: `"active" | "discharged"`

### 2.3 Emergency Request (`EmergencyRequest`)
- `id`: `string` (`SOS-*`)
- `patient_alias`: `string` (2–60 chars)
- `condition`: `string` (3–120 chars; screened by `administrativeSafetyGuard`)
- `severity`: `"critical" | "high" | "moderate"`
- `required_item_id`: `string`
- `required_units`: `integer` (`1..50`)
- `assigned_facility_id`: `string`
- `facility_availability_source`: `"verified" | "reported" | "unknown"`
- `ambulance_id`: `string`
- `status`: `"dispatched" | "en_route" | "arrived" | "resolved" | "escalated"`

### 2.4 Ambulance (`Ambulance`)
- `id`: `string` (`AMB-*`)
- `callsign`: `string`
- `status`: `"idle" | "en_route" | "on_scene"`
- `x`, `y`: `number` (`0..100`)
- `assigned_emergency_id`: `string | null`
- `target_facility_id`: `string | null`
- `eta_minutes`: `integer >= 0`
- `location_source`: `string` (e.g., `"Simulated GPS Telemetry"`)

### 2.5 Medicine (`Medicine`)
- `item_id`: `string` (2–40 chars)
- `item_name`: `string` (2–80 chars)
- `category`: `"medicine" | "blood" | "oxygen"`
- `cold_chain_required`: `boolean`
- `unit_cost`: `number >= 0`

### 2.6 Inventory Batch (`InventoryBatch`)
- `batch_id`: `string` (2–40 chars)
- `facility_id`: `string`
- `item_id`: `string`
- `supplier`: `string`
- `quantity`: `integer >= 0`
- `safety_stock`: `integer >= 0`
- `expiry_days`: `integer >= 0` (used for FEFO sorting)

### 2.7 Forecast (`Forecast`)
- `facility_id`, `item_id`: `string`
- `predicted_daily_burn`: `number > 0`
- `days_remaining`: `number >= 0`
- `ci_90_low`, `ci_90_high`: `number` (`ci_90_low <= days_remaining <= ci_90_high`)
- `risk_level`: `"critical" | "warning" | "stable"`
- `holdout_mae`, `baseline_mae`, `holdout_wape`: `number >= 0`
- `is_anomaly`: `boolean` (investigation signal only)
- `model_used`, `model_version`, `generated_at`: `string`

### 2.8 Optimization Recommendation (`OptimizationRecommendation`)
- `id`: `string` (`TRF-*`)
- `from_facility_id`, `to_facility_id`: `string` (`from != to`)
- `item_id`, `batch_id`: `string`
- `quantity`: `integer >= 1`
- `cold_chain_verified`: `boolean`
- `fefo_expiry_days`: `integer > 7`
- `assumptions`: `string`
- `status`: `"recommended" | "approved" | "rejected" | "escalated"`

### 2.9 Approval (`Approval`)
- `target_id`: `string` (transfer or blood request ID)
- `decision`: `"approve" | "reject" | "escalate"`
- `note`: `string` (max 240 chars)
- `approved_by_role`: `UserRole`
- `compatibility_verified_by_human`: `boolean` (mandatory `true` for blood requests)

### 2.10 Audit Event (`AuditEvent`)
- `id`: `string` (`AUD-*`)
- `timestamp`: ISO-8601 UTC
- `actor_role`: `string`
- `actor_name`: `string`
- `action`: `string`
- `detail`: `string` (must never contain real PHI or secrets)
