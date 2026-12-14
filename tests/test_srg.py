import numpy as np
from models.rul_predictor import RULPredictor
from models.hybrid_optimizer.hybrid_controller import HybridController

def cfg():
    return {"optimization":{"srg":{"learning_rate":0.001,"momentum":0.9,"variance_reduction":True},"non_convex":{"generations":5,"population_size":6,"temperature":10.0,"cooling_rate":0.95},"hybrid":{"srg_weight":0.7,"non_convex_every_n_cycles":10}},"control":{"target_temperature_c":4.0,"min_temperature_c":0.0,"max_temperature_c":8.0,"max_current_a":5.0}}

def test_srg_rul_interface():
    r=RULPredictor(cfg()); m={"T_m":5.0,"H":55.0,"V":0.2,"I_p":2.0,"T_amb":25.0,"D":0}; f={"features":{"dT_dt":0.1}}
    out=r.predict(m,f,observed_health=1.0); out=r.predict(m,f,observed_health=0.9999)
    assert out["degradation_rate"] >= 0.0 and 0.0 <= out["health_index"] <= 1.0
    assert len(out["srg_weights"]) == 8

def test_hybrid_schedule_and_bounds():
    c=HybridController(cfg()); m={"T_m":6.0,"H":50.0,"V":0.1,"I_p":2.0,"T_amb":25.0,"D":0}
    outputs=[c.compute_optimal_control({},m,{"degradation_rate":1e-6}) for _ in range(10)]
    assert all(0.0 <= o["control"] <= 1.0 for o in outputs)
    assert outputs[-1]["cycle_number"] == 10
