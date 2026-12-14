# LIORA Research Alignment 


- SRG now predicts degradation rate; it no longer maps a temperature target directly to PWM.
- The SRG adaptive/variance term now affects the update.
- All six canonical sensor keys (`T_m,H,V,I_p,T_amb,D`) feed feature extraction.
- RUL integrates predicted degradation and no longer uses `cycle * constant` as forced degradation.
- Synthetic health is used only as explicit software-in-the-loop ground truth for SRG update/validation.
- The non-convex objective uses the actual measured state rather than an invented `25 - 3u` temperature model.
- GA+SA runs every 10 cycles, matching the stated 1 Hz schedule at a 10 Hz loop.
- The artificial sine-wave correction used to make hybrid traces look different has been removed.
- Python fallbacks are disclosed in telemetry and must not be presented as Rust experimental results.

Hardware calibration and independent ground-truth degradation data are still required before field-validation claims.
