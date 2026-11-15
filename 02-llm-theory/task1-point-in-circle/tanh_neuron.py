import math

from neuron.neuron import Neuron


class TanhNeuron(Neuron):
    """Нейрон с гиперболическим тангенсом: выход в диапазоне (-1, 1)."""

    def __init__(self, input_count: int) -> None:
        super().__init__(input_count)

    def activation_function(self, x: float) -> float:
        return math.tanh(x)

    def derivative(self, x: float) -> float:
        # x - сумма на входе нейрона (до активации); формула: 1 - f(x)^2
        t = math.tanh(x)
        return 1.0 - t * t