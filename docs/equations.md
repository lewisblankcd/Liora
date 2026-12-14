# LIORA Mathematical Foundation — Research-Aligned v1.1

## 1. Measurement and feature vectors
The six-sensor measurement is
\[y_t=[T_m,H,V,I_p,T_{amb},D]^T.\]
Feature engineering produces the 13-dimensional control vector and a 7-dimensional normalized degradation-stress vector
\[z_t=[s_T,s_I,s_{\dot T},s_{amb},s_V,s_H,s_D]^T.\]

## 2. SRG predictive-maintenance model
SRG estimates degradation rate rather than PWM or temperature:
\[\hat r_t=\max(0,\theta_t^Tz_t).\]
For an observed degradation-rate target \(r_t\), the sample loss is
\[\ell_t(\theta)=(\theta^Tz_t-r_t)^2+\lambda\|\theta\|_2^2.\]
The recursive gradient estimator is
\[v_t=\nabla\ell_t(\theta_t)-\nabla\ell_t(\theta_{t-1})+v_{t-1}.\]
With accumulated squared recursive gradients \(G_t=G_{t-1}+v_t\odot v_t\), the coordinate-wise adaptive step is
\[a_{t,i}=\eta/(\sqrt{G_{t,i}}+\epsilon).\]
The momentum update is then applied to the adaptive recursive-gradient step. In software-in-the-loop experiments, the synthetic health trajectory supplies the observed degradation increment. In real-hardware mode, no artificial target is generated; the current learned estimator or the disclosed physics proxy is used until calibrated ground-truth maintenance data are available.

## 3. Health and RUL
Cumulative degradation is integrated, not reconstructed from cycle count:
\[D_t=\min(1,D_{t-1}+\hat r_t),\qquad HI_t=1-D_t.\]
Using a smoothed degradation rate \(\bar r_t\),
\[RUL_t\approx \frac{1-D_t}{\bar r_t}\frac{\Delta t}{3600}\;\text{hours}.\]

## 4. Maintenance-aware non-convex objective
Every 10 control cycles, the GA+SA optimizer searches \(u\in[0,1]\) using the measured current state. A one-step thermal surrogate is
\[T_{t+1}=T_t+\Delta t[k_h(T_{amb}-T_t)+k_dD-k_cu].\]
The implemented software-stage cost is
\[J(u)=w_T(T_{t+1}-T_{ref})^2+w_EP(u)+w_R\hat r_t(1+u^2)+w_VV^2u+w_{\Delta u}(u-u_{t-1})^2.\]
This objective explicitly trades temperature regulation, energy, degradation risk and actuator smoothness. Its physical coefficients require hardware calibration before field-valid claims.

## 5. Hybrid schedule
SRG degradation prediction is updated/evaluated every 100 ms. The fast local maintenance-aware policy runs every control cycle. Non-convex GA+SA runs every 10th cycle (1 Hz at a 10 Hz loop), and on those cycles
\[u_{hyb}=0.7u_{local}+0.3u_{NC}.\]
No artificial sinusoidal correction is added to either controller.

## 6. Reporting rule
Runs using `PYTHON_SRG_FALLBACK` must be identified as fallback runs. Final IEEE comparative results should be generated with the intended Rust SRG and Rust GA+SA backends, or the backend must be explicitly disclosed.
