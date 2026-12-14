# LIORA System Architecture

## Overview
LIORA (Live Intelligent Optimization for Refrigeration Applications) is a smart cold storage temperature control system using advanced optimization algorithms implemented in Rust and Python.

## System Components

### 1. Data Acquisition Layer (`data_sources/`)
- **Edge sensors**: Real hardware (DHT22 temperature/humidity, ACS712 current, ADC voltage)
- **Synthetic data**: Test scenarios for development and training

### 2. Data Processing Pipeline (`stream_processing/`, `preprocessing/`)
- **Stream routing**: Real-time data flow orchestration
- **Filtering**: EMA, low-pass filtering for noise reduction
- **Normalization**: Min-max scaling to [0,1]
- **Feature engineering**: Thermal, electrical, and trend features

### 3. Optimization Engines (`models/`)

#### SRG Optimizer (Rust)
- **Stochastic Recursive Gradient** for real-time control
- Adaptive learning rates with variance reduction
- Momentum-based updates for stability

#### Non-Convex Optimizer (Rust)
- **Hybrid GA + SA**: Genetic Algorithm + Simulated Annealing
- Global search to escape local minima
- Population-based evolutionary optimization

#### Hybrid Controller (Python)
- Coordinates SRG and non-convex optimizers
- Blends outputs: 70% SRG (fast local) + 30% non-convex (global)
- Fallback to Python PID if Rust unavailable

### 4. Control Layer (`control/`)
- **Peltier controller**: PWM (GPIO18 @ 1kHz)
- **Power manager**: Energy tracking and limits
- **Constraints**: Hard bounds on temperature, current, voltage

### 5. Monitoring & Prediction (`models/rul_predictor.py`)
- **RUL prediction**: Remaining useful life of Peltier module
- **Health index**: Degradation tracking
- **Status classification**: healthy/degraded/warning/critical

### 6. Dashboard (`dashboard/`)
- **REST API**: FastAPI with real-time telemetry
- **WebSocket streaming**: Real-time data updates
- **Analytics**: Energy, thermal, and performance metrics

## Data Flow

```
Sensors → Filtering → Normalization → Feature Engineering
                                            ↓
                                    Feature Vector φ(t)
                                            ↓
                    SRG Optimizer ←→ Non-Convex Optimizer
                            ↓                    ↓
                        Blend (70%/30%)
                            ↓
                    Hybrid Controller
                            ↓
                    Constraint Validation
                            ↓
                    PWM Control Signal [0,1]
                            ↓
                    Peltier Module (GPIO18)
                            ↓
                    Temperature Regulation
```

## Feature Vector φ(t)

13-dimensional feature vector per timestep:

1. **dT/dt**: Temperature rate of change
2. **dH/dt**: Humidity rate of change
3. **thermal_load**: Combined thermal indicator
4. **temp_error**: Deviation from setpoint
5. **power_w**: Instantaneous power consumption
6. **current_stress**: Current magnitude
7. **voltage_deviation**: Voltage quality metric
8. **current_spike**: Rapid current changes
9. **peltier_efficiency**: Power/current² ratio
10. **temp_trend**: Long-term temperature trend
11. **temp_variance**: Temperature stability
12. **current_trend**: Current degradation trend
13. **degradation_score**: System health metric

## Optimization Strategy

### Phase 1: SRG (Fast Local Refinement)
- Computes gradient on current sample
- Updates weights with momentum
- 10 Hz control loop for real-time response

### Phase 2: Non-Convex (Global Exploration)
- Every 10 samples, runs GA+SA search
- Explores solution space for better optima
- Helps escape temperature overshoot

### Phase 3: Blending
- 70% SRG: Fast local convergence
- 30% non-convex: Global exploration
- Provides balance between responsiveness and optimality

## Configuration

Key parameters in `config.json`:
- **target_temperature_c**: 4°C (typical cold storage)
- **control_loop_hz**: 10 Hz
- **srg learning_rate**: 0.001
- **non_convex generations**: 100 per cycle

## Hardware Interface

- **Peltier PWM**: GPIO18, 1kHz, 0-100% duty
- **Temperature/Humidity**: GPIO4 (DHT22)
- **Current Sensing**: ADC channel 0 (ACS712)
- **Voltage Monitoring**: ADC channel 1

## Performance Targets

- **Temperature stability**: ±0.5°C around 4°C
- **Response time**: < 1 second
- **Power efficiency**: > 80%
- **Peltier lifespan**: Degradation minimization
