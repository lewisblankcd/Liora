use ndarray::Array1;
use pyo3::prelude::*;

/// Online stochastic recursive-gradient estimator for degradation rate.
///
/// The estimator learns y_t ~= theta^T z_t, where z_t is a normalized
/// degradation/stress feature vector and y_t is an observed degradation-rate
/// target when ground truth is available (e.g. software-in-the-loop data).
#[pyclass]
pub struct SRGOptimizer {
    #[pyo3(get, set)]
    learning_rate: f64,
    #[pyo3(get, set)]
    momentum: f64,
    #[pyo3(get, set)]
    variance_reduction: bool,
    weights: Array1<f64>,
    previous_weights: Array1<f64>,
    recursive_gradient: Array1<f64>,
    velocity: Array1<f64>,
    gradient_square_sum: Array1<f64>,
    iteration: u32,
    lambda: f64,
}

impl SRGOptimizer {
    fn sample_gradient(&self, weights: &Array1<f64>, x: &Array1<f64>, target: f64) -> Array1<f64> {
        let error = weights.dot(x) - target;
        (2.0 * error * x) + (self.lambda * weights)
    }

    fn validate_features(&self, features: Vec<f64>) -> PyResult<Array1<f64>> {
        if features.len() != self.weights.len() {
            return Err(pyo3::exceptions::PyValueError::new_err(format!(
                "expected {} degradation features, got {}",
                self.weights.len(), features.len()
            )));
        }
        Ok(Array1::from_vec(features))
    }
}

#[pymethods]
impl SRGOptimizer {
    #[new]
    pub fn new(n_features: usize, learning_rate: f64, momentum: f64, variance_reduction: bool) -> Self {
        SRGOptimizer {
            learning_rate,
            momentum,
            variance_reduction,
            weights: Array1::zeros(n_features),
            previous_weights: Array1::zeros(n_features),
            recursive_gradient: Array1::zeros(n_features),
            velocity: Array1::zeros(n_features),
            gradient_square_sum: Array1::zeros(n_features),
            iteration: 0,
            lambda: 1e-6,
        }
    }

    /// Predict non-negative degradation per sample from normalized stress features.
    pub fn predict(&self, features: Vec<f64>) -> PyResult<f64> {
        let x = self.validate_features(features)?;
        Ok(self.weights.dot(&x).max(0.0))
    }

    /// Update the recursive gradient with an observed degradation-rate target.
    /// Uses v_t = grad(w_t; z_t) - grad(w_{t-1}; z_t) + v_{t-1}.
    pub fn update(&mut self, features: Vec<f64>, target_rate: f64) -> PyResult<f64> {
        let x = self.validate_features(features)?;
        let target = target_rate.max(0.0);
        let current_grad = self.sample_gradient(&self.weights, &x, target);

        if self.iteration == 0 {
            self.recursive_gradient = current_grad.clone();
        } else {
            let previous_grad_same_sample = self.sample_gradient(&self.previous_weights, &x, target);
            self.recursive_gradient = &self.recursive_gradient + &current_grad - &previous_grad_same_sample;
        }

        if self.variance_reduction {
            self.gradient_square_sum = &self.gradient_square_sum + &(&self.recursive_gradient * &self.recursive_gradient);
        }

        self.previous_weights = self.weights.clone();
        let mut step = self.recursive_gradient.clone();
        if self.variance_reduction {
            for i in 0..step.len() {
                let scale = self.learning_rate / (self.gradient_square_sum[i].sqrt() + 1e-8);
                step[i] *= scale;
            }
        } else {
            step *= self.learning_rate;
        }

        self.velocity = (self.momentum * &self.velocity) - step;
        self.weights = &self.weights + &self.velocity;
        self.iteration += 1;
        Ok(self.weights.dot(&x).max(0.0))
    }

    pub fn get_weights(&self) -> Vec<f64> { self.weights.to_vec() }
    pub fn get_iteration(&self) -> u32 { self.iteration }

    pub fn reset(&mut self) {
        self.weights.fill(0.0);
        self.previous_weights.fill(0.0);
        self.recursive_gradient.fill(0.0);
        self.velocity.fill(0.0);
        self.gradient_square_sum.fill(0.0);
        self.iteration = 0;
    }

    pub fn get_adaptive_lr(&self, feature_idx: usize) -> PyResult<f64> {
        if feature_idx >= self.gradient_square_sum.len() {
            return Err(pyo3::exceptions::PyIndexError::new_err("feature_idx out of bounds"));
        }
        if !self.variance_reduction || self.gradient_square_sum[feature_idx] == 0.0 {
            return Ok(self.learning_rate);
        }
        Ok(self.learning_rate / (self.gradient_square_sum[feature_idx].sqrt() + 1e-8))
    }
}

#[pymodule]
fn srg_optimizer(_py: Python, m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<SRGOptimizer>()?;
    Ok(())
}
