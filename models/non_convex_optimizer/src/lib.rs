use pyo3::prelude::*;
use rand::prelude::*;

#[pyclass]
pub struct OptimizationResult {
    #[pyo3(get)]
    pub control: f64,

    #[pyo3(get)]
    pub initial_cost: f64,

    #[pyo3(get)]
    pub final_cost: f64,

    #[pyo3(get)]
    pub improvement: f64,

    #[pyo3(get)]
    pub improvement_percent: f64,

    #[pyo3(get)]
    pub predicted_temperature: f64,

    #[pyo3(get)]
    pub predicted_current: f64,

    #[pyo3(get)]
    pub temperature_violation: f64,

    #[pyo3(get)]
    pub current_violation: f64,
}

#[pyclass]
pub struct NonConvexOptimizer {
    population_size: usize,
    generations: usize,
    temperature: f64,
    cooling_rate: f64,
}

impl NonConvexOptimizer {
    #[allow(clippy::too_many_arguments)]
    fn objective(
        &self,
        u: f64,
        current_temp: f64,
        ambient_temp: f64,
        current: f64,
        vibration: f64,
        door: f64,
        target_temp: f64,
        min_temp: f64,
        max_temp: f64,
        max_current: f64,
        degradation_rate: f64,
        previous_control: f64,
    ) -> f64 {
        let u = u.clamp(0.0, 1.0);

        let dt = 0.1;

        // One-step thermal surrogate.
        let heat_leak = 0.025 * (ambient_temp - current_temp);
        let door_gain = 0.20 * door;
        let cooling = 1.20 * u;

        let predicted_temp =
            current_temp + dt * (heat_leak + door_gain - cooling);

        // Temperature tracking cost.
        let tracking =
            (predicted_temp - target_temp).powi(2);

        // Use measured current as the starting electrical state.
        //
        // As control demand increases, current is driven toward max_current.
        // This is still a simplified surrogate and can later be calibrated
        // using real TEC/current measurements.
        let measured_current =
            current.max(0.0).min(max_current.max(0.0));

        let predicted_current =
            measured_current
                + (max_current - measured_current) * u;

        let electrical_power =
            12.0 * predicted_current;

        let energy =
            0.01 * electrical_power;

        // Degradation and vibration-related wear cost.
        let wear =
            2.0e4
                * degradation_rate.max(0.0)
                * (1.0 + u.powi(2))
            + 0.03 * vibration.powi(2) * u;

        // Penalize rapid changes in control demand.
        let slew =
            0.10 * (u - previous_control).powi(2);

        // ---------------------------------------------------------
        // Temperature constraint enforcement
        // ---------------------------------------------------------

        let temperature_violation =
            if predicted_temp < min_temp {
                min_temp - predicted_temp
            } else if predicted_temp > max_temp {
                predicted_temp - max_temp
            } else {
                0.0
            };

        let temperature_constraint_penalty =
            100.0 * temperature_violation.powi(2);

        // ---------------------------------------------------------
        // Current constraint enforcement
        // ---------------------------------------------------------

        let current_violation =
            (predicted_current - max_current).max(0.0);

        let current_constraint_penalty =
            100.0 * current_violation.powi(2);

        tracking
            + energy
            + wear
            + slew
            + temperature_constraint_penalty
            + current_constraint_penalty
    }

    #[allow(clippy::too_many_arguments)]
    fn evaluate_state(
        &self,
        u: f64,
        current_temp: f64,
        ambient_temp: f64,
        current: f64,
        door: f64,
        min_temp: f64,
        max_temp: f64,
        max_current: f64,
    ) -> (f64, f64, f64, f64) {
        let u = u.clamp(0.0, 1.0);

        let dt = 0.1;

        let heat_leak =
            0.025 * (ambient_temp - current_temp);

        let door_gain =
            0.20 * door;

        let cooling =
            1.20 * u;

        let predicted_temperature =
            current_temp
                + dt * (heat_leak + door_gain - cooling);

        let measured_current =
            current.max(0.0).min(max_current.max(0.0));

        let predicted_current =
            measured_current
                + (max_current - measured_current) * u;

        let temperature_violation =
            if predicted_temperature < min_temp {
                min_temp - predicted_temperature
            } else if predicted_temperature > max_temp {
                predicted_temperature - max_temp
            } else {
                0.0
            };

        let current_violation =
            (predicted_current - max_current).max(0.0);

        (
            predicted_temperature,
            predicted_current,
            temperature_violation,
            current_violation,
        )
    }

    #[allow(clippy::too_many_arguments)]
    fn run_optimization(
        &mut self,
        current_temp: f64,
        ambient_temp: f64,
        current: f64,
        vibration: f64,
        door: f64,
        target_temp: f64,
        constraints: (f64, f64, f64),
        degradation_rate: f64,
        previous_control: f64,
    ) -> (
        f64,
        f64,
        f64,
        f64,
        f64,
        f64,
        f64,
        f64,
        f64,
    ) {
        let (min_temp, max_temp, max_current) =
            constraints;

        let mut rng =
            rand::thread_rng();

        let mut pop: Vec<f64> =
            (0..self.population_size)
                .map(|_| rng.gen_range(0.0..=1.0))
                .collect();

        // Seed population with previous action.
        pop[0] =
            previous_control.clamp(0.0, 1.0);

        // Seed population with a basic temperature-error heuristic.
        pop[1] =
            ((current_temp - target_temp) / 6.0)
                .clamp(0.0, 1.0);

        // ---------------------------------------------------------
        // Cost of the existing/previous controller action.
        // This becomes our reference cost for improvement telemetry.
        // ---------------------------------------------------------

        let initial_cost =
            self.objective(
                previous_control,
                current_temp,
                ambient_temp,
                current,
                vibration,
                door,
                target_temp,
                min_temp,
                max_temp,
                max_current,
                degradation_rate,
                previous_control,
            );

        // ---------------------------------------------------------
        // Evolutionary/global-search stage
        // ---------------------------------------------------------

        for _ in 0..self.generations {
            pop.sort_by(|a, b| {
                let cost_a =
                    self.objective(
                        *a,
                        current_temp,
                        ambient_temp,
                        current,
                        vibration,
                        door,
                        target_temp,
                        min_temp,
                        max_temp,
                        max_current,
                        degradation_rate,
                        previous_control,
                    );

                let cost_b =
                    self.objective(
                        *b,
                        current_temp,
                        ambient_temp,
                        current,
                        vibration,
                        door,
                        target_temp,
                        min_temp,
                        max_temp,
                        max_current,
                        degradation_rate,
                        previous_control,
                    );

                cost_a
                    .partial_cmp(&cost_b)
                    .unwrap_or(std::cmp::Ordering::Equal)
            });

            let elite_count =
                (self.population_size / 2).max(2);

            let elite =
                pop[..elite_count].to_vec();

            let mut next =
                elite.clone();

            while next.len() < self.population_size {
                let a =
                    elite[rng.gen_range(0..elite.len())];

                let b =
                    elite[rng.gen_range(0..elite.len())];

                let mut child =
                    0.5 * (a + b)
                        + rng.gen_range(-0.05..0.05);

                child =
                    child.clamp(0.0, 1.0);

                next.push(child);
            }

            pop =
                next;
        }

        // Sort one final time before taking the current best.
        pop.sort_by(|a, b| {
            let cost_a =
                self.objective(
                    *a,
                    current_temp,
                    ambient_temp,
                    current,
                    vibration,
                    door,
                    target_temp,
                    min_temp,
                    max_temp,
                    max_current,
                    degradation_rate,
                    previous_control,
                );

            let cost_b =
                self.objective(
                    *b,
                    current_temp,
                    ambient_temp,
                    current,
                    vibration,
                    door,
                    target_temp,
                    min_temp,
                    max_temp,
                    max_current,
                    degradation_rate,
                    previous_control,
                );

            cost_a
                .partial_cmp(&cost_b)
                .unwrap_or(std::cmp::Ordering::Equal)
        });

        let mut best =
            pop[0].clamp(0.0, 1.0);

        let mut best_cost =
            self.objective(
                best,
                current_temp,
                ambient_temp,
                current,
                vibration,
                door,
                target_temp,
                min_temp,
                max_temp,
                max_current,
                degradation_rate,
                previous_control,
            );

        // ---------------------------------------------------------
        // Simulated annealing/local refinement
        // ---------------------------------------------------------

        let mut temp =
            self.temperature.max(1e-6);

        for _ in 0..50 {
            let candidate =
                (best + rng.gen_range(-0.10..0.10))
                    .clamp(0.0, 1.0);

            let cost =
                self.objective(
                    candidate,
                    current_temp,
                    ambient_temp,
                    current,
                    vibration,
                    door,
                    target_temp,
                    min_temp,
                    max_temp,
                    max_current,
                    degradation_rate,
                    previous_control,
                );

            let delta =
                cost - best_cost;

            if delta < 0.0
                || rng.gen::<f64>()
                    < (-delta / temp).exp()
            {
                best =
                    candidate;

                best_cost =
                    cost;
            }

            temp =
                (temp * self.cooling_rate)
                    .max(1e-6);
        }

        best =
            best.clamp(0.0, 1.0);

        // ---------------------------------------------------------
        // Do not report a "refinement improvement" if stochastic
        // search ended worse than the original candidate.
        //
        // Fall back to previous_control in that case.
        // ---------------------------------------------------------

        if best_cost > initial_cost {
            best =
                previous_control.clamp(0.0, 1.0);

            best_cost =
                initial_cost;
        }

        let improvement =
            initial_cost - best_cost;

        let improvement_percent =
            if initial_cost.abs() > 1e-12 {
                (improvement / initial_cost) * 100.0
            } else {
                0.0
            };

        let (
            predicted_temperature,
            predicted_current,
            temperature_violation,
            current_violation,
        ) =
            self.evaluate_state(
                best,
                current_temp,
                ambient_temp,
                current,
                door,
                min_temp,
                max_temp,
                max_current,
            );

        (
            best,
            initial_cost,
            best_cost,
            improvement,
            improvement_percent,
            predicted_temperature,
            predicted_current,
            temperature_violation,
            current_violation,
        )
    }
}

#[pymethods]
impl NonConvexOptimizer {
    #[new]
    pub fn new(
        population_size: usize,
        generations: usize,
        temperature: f64,
        cooling_rate: f64,
    ) -> Self {
        Self {
            population_size:
                population_size.max(4),

            generations:
                generations.max(1),

            temperature,

            cooling_rate,
        }
    }

    // -------------------------------------------------------------
    // ORIGINAL API
    //
    // Keep this so existing Python code remains compatible.
    // It still returns only the optimized control value.
    // -------------------------------------------------------------

    #[allow(clippy::too_many_arguments)]
    pub fn optimize(
        &mut self,
        current_temp: f64,
        ambient_temp: f64,
        current: f64,
        vibration: f64,
        door: f64,
        target_temp: f64,
        constraints: (f64, f64, f64),
        degradation_rate: f64,
        previous_control: f64,
    ) -> PyResult<f64> {
        let (
            best,
            _initial_cost,
            _final_cost,
            _improvement,
            _improvement_percent,
            _predicted_temperature,
            _predicted_current,
            _temperature_violation,
            _current_violation,
        ) =
            self.run_optimization(
                current_temp,
                ambient_temp,
                current,
                vibration,
                door,
                target_temp,
                constraints,
                degradation_rate,
                previous_control,
            );

        Ok(best)
    }

    // -------------------------------------------------------------
    // NEW IEEE / DASHBOARD TELEMETRY API
    //
    // Use this method from HybridController.
    // -------------------------------------------------------------

    #[allow(clippy::too_many_arguments)]
    pub fn optimize_with_telemetry(
        &mut self,
        current_temp: f64,
        ambient_temp: f64,
        current: f64,
        vibration: f64,
        door: f64,
        target_temp: f64,
        constraints: (f64, f64, f64),
        degradation_rate: f64,
        previous_control: f64,
    ) -> PyResult<OptimizationResult> {
        let (
            control,
            initial_cost,
            final_cost,
            improvement,
            improvement_percent,
            predicted_temperature,
            predicted_current,
            temperature_violation,
            current_violation,
        ) =
            self.run_optimization(
                current_temp,
                ambient_temp,
                current,
                vibration,
                door,
                target_temp,
                constraints,
                degradation_rate,
                previous_control,
            );

        Ok(OptimizationResult {
            control,
            initial_cost,
            final_cost,
            improvement,
            improvement_percent,
            predicted_temperature,
            predicted_current,
            temperature_violation,
            current_violation,
        })
    }
}

#[pymodule]
fn non_convex_optimizer(
    _py: Python,
    m: &Bound<'_, PyModule>,
) -> PyResult<()> {
    m.add_class::<NonConvexOptimizer>()?;
    m.add_class::<OptimizationResult>()?;

    Ok(())
}