# LIORA Smart Cold Storage - Quick Start Guide

## ⚡ 5-Minute Setup on Raspberry Pi

### Step 1: Clone and Setup (2 minutes)
```bash
cd liora/
bash pi_setup.sh
```

This automatically:
- ✅ Installs all Python dependencies
- ✅ Enables I2C and SPI interfaces
- ✅ Sets GPIO permissions
- ✅ Builds Rust optimizers for ARM
- ✅ Creates log directories

### Step 2: Hardware Connection (Check List)
```
DHT22 (Temp/Humidity)    → GPIO 4 (or I2C 0x77)
TMP36 (Ambient Temp)      → ADS1115 Channel A0
ACS712 (Current Sensor)   → ADS1115 Channel A1
Voltage Divider           → ADS1115 Channel A2
Peltier PWM              → GPIO 18 (1 kHz)
Peltier Enable           → GPIO 17
Peltier Direction        → GPIO 27
Status LED Green         → GPIO 22
Status LED Yellow        → GPIO 23
Status LED Red           → GPIO 24
Emergency Stop           → GPIO 25
```

### Step 3: Configure Hardware (30 seconds)
```bash
nano hardware_config.py
```

Key settings to verify:
- `PELTIER_PWM_PIN = 18` ✓
- `DHT22_GPIO_PIN = 4` ✓
- `ADS1115_ADDR = 0x48` ✓
- `TARGET_TEMP_C = 4.0` ✓
- `MAX_CURRENT_A = 5.0` ✓

### Step 4: Launch System (1 minute)
```bash
python3 pi_launcher.py
```

### Step 5: Access Dashboard (30 seconds)
```
Open browser: http://raspberrypi.local:8000
```

---

## 🎯 What You'll See

### Console Output
```
[INFO] GPIO initialized successfully
[INFO] Temperature sensor OK
[INFO] Humidity sensor OK
[INFO] Current sensor OK
[INFO] Sensor initialization complete
[INFO] All systems initialized successfully!
[INFO] Starting control loop...

[INFO] T=4.23°C (target=4.0°C), I=2.15A, PWM=65.0%, H=47.3%
[INFO] RUL: Health=0.98, Status=healthy, Remaining=8200.5h
```

### Dashboard Display
- Real-time temperature gauge
- Humidity indicator
- Current draw monitor
- **RUL Status**: `Remaining: 342 days | Health: 98% | Status: Healthy`
- Stress factors visualization
- Historical trends

---

## 📊 RUL Output Details

Every 10 seconds, the system calculates and logs:

### Health Metrics
- **Health Index**: 0-1 (1 = new, 0.3 = critical)
- **Degradation Score**: Accumulated wear
- **Remaining Hours**: Estimated time to failure
- **Status**: healthy → degraded → warning → critical

### Stress Factors
- **Temperature**: How hot/cold pushes the Peltier
- **Current**: How hard it's working
- **Thermal Cycling**: Number of on/off cycles
- **Humidity**: Corrosion risk

### Telemetry Stored
**CSV Files** (in `logs/telemetry/`):
- `sensors.csv` - Temperature, humidity, current every sample
- `rul_predictions.csv` - Health metrics every 10 seconds
- `control_commands.csv` - PWM values and errors

**JSON Stream**:
- `telemetry_full.jsonl` - Complete event log (newline-delimited JSON)

---

## 🔍 Monitoring RUL

### View Current RUL
```bash
curl http://localhost:8000/api/rul/detailed | jq
```

**Sample Output**:
```json
{
  "health_index": 0.98,
  "degradation_score": 0.02,
  "status": "healthy",
  "remaining_hours": 8200.5,
  "remaining_days": 341.7,
  "temp_stress_factor": 1.15,
  "current_stress_factor": 1.05,
  "cycling_stress_factor": 1.0,
  "thermal_stability": 0.96,
  "timestamp": "2024-02-21T10:30:45.123Z"
}
```

### View RUL Summary
```bash
curl http://localhost:8000/api/rul/summary | jq
```

### View Health Dashboard
```bash
curl http://localhost:8000/api/health/dashboard | jq
```

### All Telemetry (Sensor + RUL + Control)
```bash
curl http://localhost:8000/api/telemetry | jq .rul
```

---

## 📈 Check Logs

```bash
# Latest sensor data
tail -f logs/telemetry/sensors.csv

# RUL predictions
tail -f logs/telemetry/rul_predictions.csv

# System log
tail -f logs/telemetry/telemetry.log

# Control commands
tail -f logs/telemetry/control_commands.csv
```

---

## ⚠️ Troubleshooting

### GPIO Not Working
```bash
# Check permissions
groups $USER
# Should include: gpio, i2c, spi

# Fix permissions
sudo usermod -aG gpio $USER
sudo usermod -aG i2c $USER
sudo reboot
```

### Sensor Not Detected
```bash
# Check I2C devices
i2cdetect -y 1

# Check DHT22 (if digital, GPIO 4)
python3 -c "import Adafruit_DHT; print(Adafruit_DHT.read_retry(22, 4))"
```

### No RUL Output
- Wait 100 samples (~10 seconds) for first prediction
- Check `logs/telemetry.log` for errors
- Verify sensor data is flowing

### PWM Not Controlling Peltier
```bash
# Test PWM on GPIO 18
python3 -c "import RPi.GPIO as GPIO; GPIO.setmode(GPIO.BCM); GPIO.setup(18, GPIO.OUT); p=GPIO.PWM(18,1000); p.start(50); input('PWM running...')"
```

---

## 🛑 Emergency Stop

```bash
# Press GPIO 25 button or:
Ctrl+C  # in console
```

System will:
1. Set PWM to 0% (safe)
2. Log shutdown event
3. Export telemetry
4. Cleanup GPIO

---

## 📊 Performance Check

```bash
# See full telemetry statistics
python3 -c "from utils import get_telemetry_logger; logger = get_telemetry_logger(); print(logger.get_statistics())"

# Export report
python3 -c "from utils import get_telemetry_logger; logger = get_telemetry_logger(); logger.export_report()"
```

---

## 🧪 Run Tests

```bash
# Test RUL predictions
pytest tests/test_srg.py -v

# Test non-convex optimizer
pytest tests/test_non_convex.py -v

# Test complete pipeline
pytest tests/test_pipeline.py -v

# Run all with coverage
pytest tests/ -v --cov
```

---

## 📋 Checklist Before Production

- [ ] All sensors physically connected
- [ ] GPIO pins verified in `hardware_config.py`
- [ ] I2C addresses confirmed with `i2cdetect -y 1`
- [ ] Target temperature set to 4.0°C
- [ ] Max current set to your Peltier rating
- [ ] Power supply adequate (12V @ 5A minimum)
- [ ] Emergency stop button working
- [ ] Dashboard accessible at `http://raspberrypi.local:8000`
- [ ] Logs directory has write permission
- [ ] Rust optimizers compiled (`cargo build --release`)
- [ ] First RUL prediction shows "healthy" status

---

## 🎯 Next: Integration Examples

### Custom Alerts
```python
from utils import get_telemetry_logger
from dashboard.api.routes import _rul_predictor

logger = get_telemetry_logger()
rul = _rul_predictor.last_prediction

if rul['health_index'] < 0.5:
    # Send email/SMS alert
    send_alert(f"Peltier health critical: {rul['health_index']:.1%}")
```

### Data Export
```python
# Export full telemetry report
logger.export_report('my_report.json')

# Export to external service
import requests
requests.post('https://monitoring.example.com/telemetry', 
              json=rul)
```

### Custom Controls
```python
# Adjust temperature setpoint
config.control_limits.TARGET_TEMP_C = 3.5

# Modify stress factors
config.rul.TEMPERATURE_STRESS_FACTOR = 0.9
```

---

## ✅ You're Done!

Your LIORA smart cold storage system is now:
- ✅ **Running** with optimized temperature control
- ✅ **Monitoring** Peltier module health via RUL
- ✅ **Logging** all telemetry data
- ✅ **Displaying** real-time metrics on dashboard
- ✅ **Calculating** remaining useful life

**Enjoy predictive maintenance!** 🚀

