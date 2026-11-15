from neuron.neuron import Neuron


class ReluNeuron(Neuron):
    """Нейрон ReLU: f(x) = max(0, x)."""

    def __init__(self, input_count: int) -> None:
        super().__init__(input_count)

    def activation_function(self, x: float) -> float:
        return x if x > 0 else 0.0

    def derivative(self, x: float) -> float:
        # x - сумма на входе нейрона (до активации)
        return 1.0 if x > 0 else 0.0