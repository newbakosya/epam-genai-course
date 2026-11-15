import math

from neuron.neuron import Neuron


class SigmoidNeuron(Neuron):
    """Нейрон с сигмоидой: сжимает любое число в диапазон (0, 1)."""

    def __init__(self, input_count: int) -> None:
        super().__init__(input_count)

    def activation_function(self, x: float) -> float:
        # Две ветки нужны, чтобы math.exp не переполнялся на больших |x|
        if x >= 0:
            return 1.0 / (1.0 + math.exp(-x))
        e = math.exp(x)
        return e / (1.0 + e)

    def derivative(self, x: float) -> float:
        # x - сумма на входе нейрона (до активации); формула: f(x) * (1 - f(x))
        s = self.activation_function(x)
        return s * (1.0 - s)