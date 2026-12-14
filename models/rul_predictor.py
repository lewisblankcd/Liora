"""SRG-driven degradation and Remaining Useful Life prediction for LIORA."""

from collections import deque
from datetime import datetime
from typing import Any, Dict, Optional
import logging
import numpy as np

logger = logging.getLogger(__name__)


class _PythonSRG:
    """Numerically equivalent fallback for development; results disclose backend."""
    def __init__(self, n_features=8, learning_rate=0.001, momentum=0.9, variance_reduction=True):
        self.lr = learning_rate; self.momentum = momentum; self.vr = variance_reduction
        self.w = np.zeros(n_features); self.prev_w = np.zeros(n_features)
        self.v = np.zeros(n_features); self.rec = np.zeros(n_features); self.g2 = np.zeros(n_features)
        self.iteration = 0; self.lam = 1e-6
    def _grad(self, w, x, y): return 2.0 * (float(np.dot(w, x)) - y) * x + self.lam * w
    def predict(self, features): return max(0.0, float(np.dot(self.w, np.asarray(features, dtype=float))))
    def update(self, features, target):
        x=np.asarray(features,dtype=float); y=max(0.0,float(target)); g=self._grad(self.w,x,y)
        if self.iteration == 0: self.rec=g.copy()
        else: self.rec = self.rec + g - self._grad(self.prev_w,x,y)
        if self.vr:
            self.g2 += self.rec*self.rec; step=self.rec*(self.lr/(np.sqrt(self.g2)+1e-8))
        else: step=self.lr*self.rec
        self.prev_w=self.w.copy(); self.v=self.momentum*self.v-step; self.w += self.v; self.iteration += 1
        return self.predict(x)
    def get_weights(self): return self.w.tolist()


class RULPredictor:
    """Estimate degradation rate with SRG and integrate it into health/RUL."""
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        opt = self.config.get("optimization", {}).get("srg", {}) if isinstance(self.config, dict) else {}
        self.nominal_lifespan_hours = float(self.config.get("rul", {}).get("nominal_lifespan_hours", 8760.0)) if isinstance(self.config, dict) else 8760.0
        self.warning_threshold = 0.6; self.critical_threshold = 0.3; self.dt = 0.1
        self.total_samples = 0; self.degradation_score = 0.0; self.previous_observed_health = None
        self.rate_history = deque(maxlen=100); self.health_scores = deque(maxlen=1000)
        self.temperature_history = deque(maxlen=100); self.current_history = deque(maxlen=100)
        self.start_time = datetime.now(); self.last_prediction = None
        try:
            import srg_optimizer
            self.srg = srg_optimizer.SRGOptimizer(8, float(opt.get("learning_rate",0.001)), float(opt.get("momentum",0.9)), bool(opt.get("variance_reduction",True)))
            self.srg_backend = "RUST_SRG"
        except Exception as exc:
            logger.warning("Rust SRG unavailable (%s); using disclosed Python SRG fallback", exc)
            self.srg = _PythonSRG(8, float(opt.get("learning_rate",0.001)), float(opt.get("momentum",0.9)), bool(opt.get("variance_reduction",True)))
            self.srg_backend = "PYTHON_SRG_FALLBACK"
        self.srg_scale = 1.0e6  # train in micro-degradation/sample for numerical conditioning

    @staticmethod
    def _get(d, *names, default=0.0):
        for n in names:
            if isinstance(d, dict) and n in d and d[n] is not None:
                try: return float(d[n])
                except (TypeError, ValueError): pass
        return float(default)

    def _stress_vector(self, m, f):
        temp=self._get(m,"T_m","temperature_c",default=4.0); hum=self._get(m,"H","humidity_percent",default=50.0)
        current=self._get(m,"I_p","current_a",default=0.0); ambient=self._get(m,"T_amb","ambient_temperature_c",default=25.0)
        vibration=self._get(m,"V","vibration",default=0.0); door=self._get(m,"D","door_status",default=0.0)
        dtdt=self._get(f,"dT_dt",default=0.0)
        # bounded dimensionless stress basis; all six sensors participate
        return np.asarray([
            min(((temp-4.0)/10.0)**2,4.0), min((current/5.0)**2,4.0), min((dtdt/5.0)**2,4.0),
            min(((ambient-25.0)/20.0)**2,4.0), min((vibration/5.0)**2,4.0),
            min((max(0.0,hum-60.0)/40.0)**2,4.0), min(max(door,0.0),1.0), 1.0
        ], dtype=float)

    def predict(self, measurement_vector, features_output=None, degradation_rate=None, observed_health=None, **kwargs):
        f = (features_output or {}).get("features", features_output or {}) if isinstance(features_output, dict) else {}
        z=self._stress_vector(measurement_vector or {}, f); self.total_samples += 1
        observed_rate=None
        if observed_health is not None:
            oh=float(observed_health)
            if self.previous_observed_health is not None:
                observed_rate=max(0.0, self.previous_observed_health-oh)
            self.previous_observed_health=oh
        # Backward-compatible explicit target is used only as an observed training target, never as forced output.
        if degradation_rate is not None: observed_rate=max(0.0,float(degradation_rate))
        if observed_rate is not None:
            predicted_rate=float(self.srg.update(z.tolist(), observed_rate * self.srg_scale)) / self.srg_scale
        else:
            predicted_rate=float(self.srg.predict(z.tolist())) / self.srg_scale
            # Before a learned model exists, use a transparent low-rate physics proxy, not time/cycle count.
            if predicted_rate <= 0.0:
                predicted_rate=float(2e-7*z[0] + 8e-7*z[1] + 2e-7*z[2] + 1e-7*z[3] + 8e-7*z[4] + 1e-7*z[5] + 5e-7*z[6])
        predicted_rate=max(0.0,min(predicted_rate,0.01)); self.rate_history.append(predicted_rate)
        self.degradation_score=min(1.0,self.degradation_score+predicted_rate); health=max(0.0,1.0-self.degradation_score); self.health_scores.append(health)
        mean_rate=float(np.mean(self.rate_history)) if self.rate_history else 0.0
        if mean_rate > 1e-12: remaining_hours=((1.0-self.degradation_score)/mean_rate)*self.dt/3600.0
        else: remaining_hours=self.nominal_lifespan_hours
        remaining_hours=min(max(0.0,remaining_hours),self.nominal_lifespan_hours)
        if health <= self.critical_threshold: status="critical"
        elif health <= self.warning_threshold: status="warning"
        elif health < 0.7: status="degraded"
        else: status="healthy"
        m=measurement_vector or {}; temp=self._get(m,"T_m","temperature_c",default=4.0); current=self._get(m,"I_p","current_a",default=0.0)
        out={
            "health_index":health,"degradation_score":self.degradation_score,"status":status,
            "rul_hours":remaining_hours,"remaining_hours":remaining_hours,"remaining_days":remaining_hours/24.0,
            "degradation_rate":predicted_rate,"degradation_rate_per_sample":predicted_rate,
            "mean_degradation_rate_per_sample":mean_rate,"observed_degradation_rate":observed_rate,
            "srg_backend":self.srg_backend,"srg_weights":list(self.srg.get_weights()),"stress_vector":z.tolist(),
            "current_temperature_c":temp,"current_current_a":current,"humidity_percent":self._get(m,"H",default=50.0),
            "ambient_temperature_c":self._get(m,"T_amb",default=25.0),"vibration":self._get(m,"V",default=0.0),
            "door_status":self._get(m,"D",default=0.0),"total_samples_processed":self.total_samples,
            "operating_hours":(datetime.now()-self.start_time).total_seconds()/3600.0,
            "warning_threshold":self.warning_threshold,"critical_threshold":self.critical_threshold,
            "is_warning":health<=self.warning_threshold,"is_critical":health<=self.critical_threshold,
            "timestamp":datetime.now().isoformat(),"prediction_id":self.total_samples,
        }
        self.last_prediction=out; return out

    def get_summary(self):
        scores=list(self.health_scores)
        return {"avg_health":float(np.mean(scores)) if scores else 1.0,"min_health":float(np.min(scores)) if scores else 1.0,
                "max_health":float(np.max(scores)) if scores else 1.0,"trend":"stable" if len(scores)<20 else ("declining" if np.mean(scores[-10:])<np.mean(scores[-20:-10]) else "stable"),
                "total_operational_hours":(datetime.now()-self.start_time).total_seconds()/3600.0,"total_samples_processed":self.total_samples,"latest_prediction":self.last_prediction}

    def update_srg_parameters(self, alpha, beta, gamma, eta):
        logger.warning("update_srg_parameters is retained for API compatibility; SRG now learns its own 7-feature degradation weights")

    def export_telemetry(self, filepath):
        import json
        with open(filepath,"w") as fh: json.dump(self.last_prediction or {},fh,indent=2)
