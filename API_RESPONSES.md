# LIORA API Response Examples - Complete Telemetry & RUL Output

---

## 1. GET /api/telemetry - Full Telemetry with All Variables

**Request**:
```bash
curl http://localhost:8000/api/telemetry
```

**Response** (JSON):
```json
{
  "timestamp": "2024-02-21T14:32:45.123456Z",
  
  "sensors": {
    "temperature_c": 4.23,
    "humidity_percent": 47.3,
    "current_a": 2.15,
    "voltage_v": 12.0
  },
  
  "control": {
    "pwm_duty_cycle": 0.65,
    "pwm_command_percent": 65.0,
    "target_temperature_c": 4.0
  },
  
  "health": {
    "status": "healthy",
    "health_index": 0.9847,
    "degradation_score": 0.0153,
    "is_warning": false,
    "is_critical": false
  },
  
  "rul": {
    "remaining_hours": 8247.5,
    "remaining_days": 343.6,
    "operating_hours": 1.67,
    "degradation_rate_per_hour": 0.0000185
  },
  
  "stress_factors": {
    "temperature": 1.15,
    "current": 1.05,
    "thermal_cycling": 1.0,
    "humidity": 1.08,
    "combined_multiplier": 1.288
  },
  
  "thermal": {
    "current_temp_c": 4.23,
    "deviation_from_optimal_c": 0.23,
    "variance_c": 0.087,
    "mean_recent_c": 4.15,
    "rate_c_per_sample": 0.012,
    "stability": 0.945
  },
  
  "electrical": {
    "current_a": 2.15,
    "normalized_current": 0.43,
    "variance_a": 0.052,
    "mean_recent_a": 2.08
  },
  
  "processing": {
    "total_samples": 1250,
    "prediction_id": 13
  }
}
```

---

## 2. GET /api/rul/summary - RUL Summary with Health Trends

**Request**:
```bash
curl http://localhost:8000/api/rul/summary
```

**Response** (JSON):
```json
{
  "avg_health": 0.9756,
  "min_health": 0.9514,
  "max_health": 0.9999,
  "trend": "stable",
  "total_operational_hours": 2.45,
  "total_samples_processed": 1852,
  "latest_prediction": {
    "health_index": 0.9847,
    "degradation_score": 0.0153,
    "status": "healthy",
    "remaining_hours": 8247.5,
    "remaining_days": 343.6,
    "temp_stress_factor": 1.15,
    "current_stress_factor": 1.05,
    "cycling_stress_factor": 1.0,
    "humidity_stress_factor": 1.08,
    "current_temperature_c": 4.23,
    "temp_deviation_from_optimal_c": 0.23,
    "thermal_stability": 0.945,
    "current_current_a": 2.15,
    "pwm_command_percent": 65.0,
    "degradation_rate_per_hour": 0.0000185,
    "timestamp": "2024-02-21T14:32:45.123456Z"
  },
  "timestamp": "2024-02-21T14:32:50.987654Z"
}
```

---

## 3. GET /api/rul/detailed - Detailed RUL with All Variables (30+ metrics)

**Request**:
```bash
curl http://localhost:8000/api/rul/detailed
```

**Response** (JSON):
```json
{
  "health_index": 0.9847,
  "degradation_score": 0.0153,
  "status": "healthy",
  "remaining_hours": 8247.5,
  "remaining_days": 343.6,
  
  "temp_stress_factor": 1.1502,
  "current_stress_factor": 1.0502,
  "cycling_stress_factor": 1.0,
  "humidity_stress_factor": 1.0845,
  "combined_stress_multiplier": 1.288,
  
  "current_temperature_c": 4.23,
  "temp_deviation_from_optimal_c": 0.23,
  "temp_variance_c": 0.087,
  "temp_mean_recent_c": 4.153,
  "temp_rate_c_per_sample": 0.0123,
  "thermal_stability": 0.9453,
  
  "current_current_a": 2.15,
  "normalized_current": 0.43,
  "current_variance_a": 0.0521,
  "current_mean_recent_a": 2.081,
  "pwm_command_percent": 65.0,
  
  "humidity_percent": 47.3,
  "humidity_stress_indicator": 1.0845,
  
  "degradation_rate_per_sample": 1.848e-07,
  "degradation_rate_per_hour": 0.0000185,
  "total_samples_processed": 1852,
  "operating_hours": 2.45,
  
  "warning_threshold": 0.6,
  "critical_threshold": 0.3,
  "is_warning": false,
  "is_critical": false,
  
  "timestamp": "2024-02-21T14:32:45.123456Z",
  "prediction_id": 13
}
```

---

## 4. GET /api/health/dashboard - Health Dashboard View

**Request**:
```bash
curl http://localhost:8000/api/health/dashboard
```

**Response** (JSON):
```json
{
  "overall_health": 0.9756,
  "status": "healthy",
  
  "remaining_life": {
    "hours": 8247.5,
    "days": 343.6,
    "percentage": 97.56
  },
  
  "alerts": {
    "warning": false,
    "critical": false
  },
  
  "stress_summary": {
    "temperature": 1.15,
    "current": 1.05,
    "thermal_cycling": 1.0,
    "combined": 1.288
  },
  
  "operational": {
    "hours": 2.45,
    "samples_processed": 1852
  }
}
```

---

## 5. GET /api/telemetry/sensors - Sensor Data Only

**Request**:
```bash
curl http://localhost:8000/api/telemetry | jq .sensors
```

**Response** (JSON):
```json
{
  "temperature_c": 4.23,
  "humidity_percent": 47.3,
  "current_a": 2.15,
  "voltage_v": 12.0
}
```

---

## 6. GET /api/telemetry/rul - RUL Data from Telemetry

**Request**:
```bash
curl http://localhost:8000/api/telemetry | jq .rul
```

**Response** (JSON):
```json
{
  "remaining_hours": 8247.5,
  "remaining_days": 343.6,
  "operating_hours": 2.45,
  "degradation_rate_per_hour": 0.0000185
}
```

---

## 7. GET /api/telemetry/stress_factors - Stress Factors Only

**Request**:
```bash
curl http://localhost:8000/api/telemetry | jq .stress_factors
```

**Response** (JSON):
```json
{
  "temperature": 1.15,
  "current": 1.05,
  "thermal_cycling": 1.0,
  "humidity": 1.08,
  "combined_multiplier": 1.288
}
```

---

## 8. GET /api/telemetry/thermal - Thermal Metrics Only

**Request**:
```bash
curl http://localhost:8000/api/telemetry | jq .thermal
```

**Response** (JSON):
```json
{
  "current_temp_c": 4.23,
  "deviation_from_optimal_c": 0.23,
  "variance_c": 0.087,
  "mean_recent_c": 4.153,
  "rate_c_per_sample": 0.0123,
  "stability": 0.9453
}
```

---

## 9. GET /api/telemetry/electrical - Electrical Metrics Only

**Request**:
```bash
curl http://localhost:8000/api/telemetry | jq .electrical
```

**Response** (JSON):
```json
{
  "current_a": 2.15,
  "normalized_current": 0.43,
  "variance_a": 0.0521,
  "mean_recent_a": 2.081
}
```

---

## 🔍 Variable Definitions

### Health Metrics
| Variable | Range | Meaning |
|----------|-------|---------|
| `health_index` | 0-1 | Overall health (1=new, 0.3=critical) |
| `degradation_score` | 0-1 | Cumulative wear |
| `status` | string | healthy/degraded/warning/critical |
| `remaining_hours` | hours | Estimated time to failure |
| `remaining_days` | days | Days equivalent |

### Stress Factors (> 1.0 = accelerated degradation)
| Variable | Typical | High |
|----------|---------|------|
| `temp_stress_factor` | 1.0 | 1.5+ (far from 4°C) |
| `current_stress_factor` | 1.0 | 1.2+ (high load) |
| `cycling_stress_factor` | 1.0 | 1.3+ (many cycles) |
| `humidity_stress_factor` | 1.0 | 1.2+ (>70% humidity) |
| `combined_multiplier` | ~1.0 | 2.0+ (multiple stresses) |

### Thermal Metrics
| Variable | Unit | Healthy Range |
|----------|------|---------------|
| `current_temp_c` | °C | 3.5-4.5 |
| `deviation_from_optimal_c` | °C | <0.5 |
| `variance_c` | °C | <0.2 |
| `thermal_stability` | 0-1 | >0.9 |
| `rate_c_per_sample` | °C | <0.05 |

### Electrical Metrics
| Variable | Unit | Max |
|----------|------|-----|
| `current_a` | A | 5.0 |
| `normalized_current` | 0-1 | 1.0 |
| `pwm_command_percent` | % | 100 |

---

## 📊 CSV Output Formats

### sensors.csv
```
timestamp,temperature_c,humidity_percent,current_a,voltage_v,sample_number
2024-02-21T14:32:40.000Z,4.18,46.5,2.10,12.0,1000
2024-02-21T14:32:40.100Z,4.19,46.6,2.12,12.0,1001
2024-02-21T14:32:40.200Z,4.20,46.7,2.14,12.0,1002
```

### rul_predictions.csv
```
timestamp,health_index,degradation_score,status,remaining_hours,remaining_days,temp_stress,current_stress,cycling_stress,humidity_stress,temp_deviation_c,thermal_stability,degradation_rate_per_hour,prediction_id
2024-02-21T14:32:45.000Z,0.9847,0.0153,healthy,8247.5,343.6,1.15,1.05,1.0,1.08,0.23,0.945,0.0000185,13
2024-02-21T14:32:55.000Z,0.9846,0.0154,healthy,8246.2,343.6,1.16,1.05,1.0,1.09,0.24,0.944,0.0000186,14
```

### control_commands.csv
```
timestamp,pwm_command_percent,target_temp_c,current_temp_c,error_c,sample_number
2024-02-21T14:32:40.000Z,65.0,4.0,4.18,-0.18,1000
2024-02-21T14:32:40.100Z,64.5,4.0,4.19,-0.19,1001
2024-02-21T14:32:40.200Z,64.0,4.0,4.20,-0.20,1002
```

---

## 🔍 JSONL (Newline-Delimited JSON) Format

**File**: `logs/telemetry/telemetry_full.jsonl`

Each line is a complete JSON object:
```json
{"type":"sensor","timestamp":"2024-02-21T14:32:40.000Z","sample_number":1000,"data":{"temperature":4.18,"humidity":46.5,"current":2.10,"voltage":12.0}}
{"type":"sensor","timestamp":"2024-02-21T14:32:40.100Z","sample_number":1001,"data":{"temperature":4.19,"humidity":46.6,"current":2.12,"voltage":12.0}}
{"type":"rul_prediction","timestamp":"2024-02-21T14:32:45.000Z","data":{"health_index":0.9847,"degradation_score":0.0153,"status":"healthy","remaining_hours":8247.5,...}}
{"type":"control_command","timestamp":"2024-02-21T14:32:40.000Z","sample_number":1000,"pwm_percent":65.0,"target_temp_c":4.0,"current_temp_c":4.18,"error_c":-0.18}
```

---

## 🚀 Usage Examples

### Get Just RUL Status
```bash
curl http://localhost:8000/api/rul/detailed | jq '{status, remaining_days, health_index}'
# Output: {"status":"healthy","remaining_days":343.6,"health_index":0.9847}
```

### Monitor Stress Factors
```bash
curl http://localhost:8000/api/telemetry | jq '.stress_factors | to_entries | map("\(.key): \(.value)")[]'
# Output:
# temperature: 1.15
# current: 1.05
# thermal_cycling: 1.0
# humidity: 1.08
# combined_multiplier: 1.288
```

### Alert if Critical
```bash
curl http://localhost:8000/api/health/dashboard | jq 'if .alerts.critical then "⚠️ CRITICAL" else "✓ OK" end'
```

### Export All RUL Data
```bash
curl http://localhost:8000/api/rul/detailed > rul_export.json
```

### Graph Temperature vs Health
```bash
# Requires jq + gnuplot
paste <(cut -d',' -f2 logs/telemetry/sensors.csv) \
      <(cut -d',' -f2 logs/telemetry/rul_predictions.csv) | \
  gnuplot -e "plot '-' using 1:2"
```

---

## ⏰ Update Frequency

| Endpoint | Update Rate | When |
|----------|------------|------|
| `/api/telemetry` | 10 Hz | Every sensor sample (100ms) |
| `/api/rul/summary` | 0.1 Hz | Every 100 samples (10 seconds) |
| `/api/rul/detailed` | 0.1 Hz | Every 100 samples (10 seconds) |
| `/api/health/dashboard` | 0.1 Hz | Every 100 samples (10 seconds) |

---

## 🔐 Data Retention

- **Sensor CSV**: All samples (1 month of operation ≈ 25.9M samples)
- **RUL CSV**: Predictions only (1 month ≈ 259K predictions)
- **Control CSV**: All commands (1 month ≈ 25.9M samples)
- **JSONL**: All events (compressed daily)

---

**API documentation complete!** Ready for integration. 🎉

