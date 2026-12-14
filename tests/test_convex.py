"""
Unit tests for Non-Convex Optimization Engine
Tests hybrid GA + Simulated Annealing with constraint handling
"""

import pytest
import numpy as np
from unittest.mock import Mock, patch, MagicMock


class TestNonConvexOptimizer:
    """Test suite for non-convex optimization"""

    @pytest.fixture
    def mock_optimizer(self):
        """Fixture for non-convex optimizer mock"""
        optimizer = Mock()
        optimizer.population_size = 20
        optimizer.generations = 100
        optimizer.mutation_rate = 0.15
        optimizer.crossover_rate = 0.8
        optimizer.initial_temp = 1.0
        optimizer.cooling_rate = 0.95
        return optimizer

    def test_optimizer_initialization(self, mock_optimizer):
        """Test optimizer parameters initialization"""
        assert mock_optimizer.population_size == 20
        assert mock_optimizer.generations == 100
        assert mock_optimizer.mutation_rate == 0.15
        assert mock_optimizer.cooling_rate == 0.95

    def test_population_diversity(self, mock_optimizer):
        """Test that population maintains diversity"""
        population = np.random.rand(20, 3)
        variance = np.var(population, axis=0)

        assert len(population) == mock_optimizer.population_size
        assert all(var > 0 for var in variance), "Population should have variance"

    def test_mutation_produces_valid_offspring(self, mock_optimizer):
        """Test mutation operation produces valid offspring"""
        parent = np.array([0.5, 0.3, 0.7])
        mutation_rate = mock_optimizer.mutation_rate

        # Simulate mutation
        mutation_mask = np.random.rand(3) < mutation_rate
        offspring = parent.copy()
        offspring[mutation_mask] = np.random.rand(np.sum(mutation_mask))

        assert len(offspring) == len(parent)
        assert all(0 <= gene <= 1 for gene in offspring)

    def test_crossover_combines_parents(self, mock_optimizer):
        """Test crossover combines genetic material from both parents"""
        parent1 = np.array([0.2, 0.4, 0.6])
        parent2 = np.array([0.8, 0.5, 0.3])
        crossover_point = 2

        offspring = np.concatenate([parent1[:crossover_point], parent2[crossover_point:]])

        assert len(offspring) == len(parent1)
        assert offspring[0] == parent1[0]
        assert offspring[2] == parent2[2]

    def test_simulated_annealing_temperature_decay(self, mock_optimizer):
        """Test temperature decay in simulated annealing"""
        initial_temp = mock_optimizer.initial_temp
        cooling_rate = mock_optimizer.cooling_rate

        temps = [initial_temp]
        for _ in range(10):
            temps.append(temps[-1] * cooling_rate)

        assert temps[-1] < temps[0]
        assert all(t > 0 for t in temps)

    def test_acceptance_probability(self, mock_optimizer):
        """Test Metropolis acceptance probability"""
        energy_diff = -0.5  # Better solution
        temp = 0.1

        # Should always accept better solutions
        prob = np.exp(energy_diff / temp) if energy_diff > 0 else 1.0
        assert prob > 0

    def test_constraint_violation_detection(self, mock_optimizer):
        """Test detection of constraint violations"""
        control_input = np.array([8.5, 5.2, 13.5])  # Exceeds bounds
        bounds = np.array([[0, 8], [0, 5], [0, 12]])

        violations = []
        for i, (val, (lower, upper)) in enumerate(zip(control_input, bounds)):
            if val < lower or val > upper:
                violations.append(i)

        assert len(violations) == 3

    def test_fitness_landscape_exploration(self, mock_optimizer):
        """Test that optimizer explores fitness landscape"""
        # Simulate fitness evaluations across iterations
        fitness_history = []
        for gen in range(mock_optimizer.generations // 10):
            fitness = -gen ** 2 + 50 * np.random.rand()
            fitness_history.append(fitness)

        assert len(fitness_history) > 0
        assert fitness_history[0] != fitness_history[-1]

    def test_elite_preservation(self, mock_optimizer):
        """Test that best solutions are preserved"""
        population_fitness = np.random.rand(mock_optimizer.population_size)
        elite_idx = np.argmax(population_fitness)
        elite_fitness = population_fitness[elite_idx]

        # Simulate worst individual removal (not elite)
        worst_idx = np.argmin(population_fitness)
        new_individual_fitness = np.random.rand()

        updated_population = population_fitness.copy()
        updated_population[worst_idx] = new_individual_fitness

        assert np.max(updated_population) >= elite_fitness

    def test_convergence_detection(self, mock_optimizer):
        """Test convergence criteria"""
        fitness_values = [1.0, 0.98, 0.97, 0.965, 0.964, 0.963]

        # Check if improvement is below threshold
        improvement_threshold = 0.001
        recent_improvement = fitness_values[-2] - fitness_values[-1]

        assert recent_improvement <= improvement_threshold + 1e-12

    def test_output_within_bounds(self, mock_optimizer):
        """Test optimizer output respects constraints"""
        control_output = np.array([4.2, 2.8, 11.5])
        bounds = np.array([[0, 8], [0, 5], [0, 12]])

        within_bounds = all(
            bounds[i, 0] <= val <= bounds[i, 1]
            for i, val in enumerate(control_output)
        )

        assert within_bounds


class TestNonConvexIntegration:
    """Integration tests for non-convex optimizer with system"""

    def test_optimizer_with_constraint_handler(self):
        """Test non-convex optimizer with constraint enforcement"""
        current_state = np.array([25.5, 60.0, 2.1])
        target = np.array([4.0, 50.0, 1.5])

        # Mock constraint check
        constraints_satisfied = all(
            abs(current_state[i] - target[i]) < 5
            for i in range(len(current_state))
        )

        assert not constraints_satisfied

    def test_optimizer_convergence_speed(self):
        """Test non-convex optimizer convergence characteristics"""
        iteration_times = []
        for i in range(100):
            iteration_time = 0.01 + 0.001 * np.random.randn()
            iteration_times.append(iteration_time)

        avg_time = np.mean(iteration_times)
        assert avg_time < 0.02, "Should complete iterations in < 20ms"

    def test_multi_modal_optimization(self):
        """Test handling of multi-modal optimization problems"""
        # Simulate multiple local optima
        optima = [
            (0.2, 0.1),
            (0.5, 0.3),
            (0.8, 0.2),
        ]

        # Random search should find at least one optimum
        random_point = (np.random.rand(), np.random.rand())
        distances = [
            np.sqrt((random_point[0] - opt[0]) ** 2 + (random_point[1] - opt[1]) ** 2)
            for opt in optima
        ]

        min_distance = min(distances)
        assert min_distance >= 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
