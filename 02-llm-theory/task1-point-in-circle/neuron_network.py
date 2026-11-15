import math
import random
from typing import List, Sequence, Tuple

from neuron.sigmoid_neuron import SigmoidNeuron
from neuron.tanh_neuron import TanhNeuron
from neuron_layer import NeuronLayer

CIRCLE_RADIUS = 5.0   # радиус круга из условия задачи
COORD_LIMIT = 7.0     # точки генерируем в квадрате [-7, 7] x [-7, 7]
HIDDEN_NEURONS = 8    # размер скрытого слоя
EPOCHS = 600
LEARNING_RATE = 0.1


class NeuronNetwork:
    """Сеть, которая отвечает: лежит ли точка (x, y) внутри круга радиуса 5."""

    def __init__(self):
        self.layers: List[NeuronLayer] = []

        # Фиксируем seed, чтобы обучение давало одинаковый результат при каждом запуске
        random.seed(42)

        # Скрытый слой: 2 входа (x, y) -> 8 нейронов tanh
        self.layers.append(NeuronLayer([TanhNeuron(2) for _ in range(HIDDEN_NEURONS)]))
        # Выходной слой: 1 нейрон с сигмоидой (ответ от 0 до 1)
        self.layers.append(NeuronLayer([SigmoidNeuron(HIDDEN_NEURONS)]))

        for layer in self.layers:
            self.initialize_weights(layer)

        # Сеть обучается прямо при создании (так сказано в шаблоне)
        self.train()

    # ------------------------------------------------------------------ данные
    @staticmethod
    def generate_data(count: int) -> Tuple[List[List[float]], List[List[float]]]:
        """Случайные точки и правильные ответы: 1 - внутри круга, 0 - снаружи."""
        inputs, outputs = [], []
        for _ in range(count):
            x = random.uniform(-COORD_LIMIT, COORD_LIMIT)
            y = random.uniform(-COORD_LIMIT, COORD_LIMIT)
            inputs.append([x, y])
            outputs.append([1.0 if x * x + y * y < CIRCLE_RADIUS ** 2 else 0.0])
        return inputs, outputs

    # ------------------------------------------------------------------- веса
    def initialize_weights(self, layer):
        """Небольшие случайные веса, зависящие от числа входов; смещение = 0."""
        for neuron in layer.neurons:
            limit = 1.0 / math.sqrt(len(neuron.weights))
            neuron.weights = [random.uniform(-limit, limit) for _ in neuron.weights]
            neuron.bias = 0.0

    # ------------------------------------------------------------- предсказание
    def predict(self, inputs: List[float]) -> List[float]:
        # Координаты сжимаем из [-7, 7] в [-1, 1], как и при обучении
        output = [v / COORD_LIMIT for v in inputs]
        for layer in self.layers:
            output = layer.activate(output)
        return output

    def is_inside(self, x: float, y: float) -> int:
        """Итоговый ответ задачи: 1 - внутри круга, 0 - снаружи."""
        return 1 if self.predict([x, y])[0] >= 0.5 else 0

    def evaluate(self, test_inputs, test_outputs) -> float:
        """Доля правильных ответов на данных, которых сеть не видела."""
        correct = sum(
            1 for point, answer in zip(test_inputs, test_outputs)
            if self.is_inside(point[0], point[1]) == int(answer[0])
        )
        return correct / len(test_inputs)

    # --------------------------------------------------------------- обучение
    def _forward(self, inputs: Sequence[float]):
        """Прямой проход. Запоминаем входы слоёв и суммы до активации - они нужны для обратного прохода."""
        layer_inputs, layer_totals, layer_outputs = [], [], []
        current = [v / COORD_LIMIT for v in inputs]
        for layer in self.layers:
            layer_inputs.append(current)
            totals = [
                n.bias + sum(w * v for w, v in zip(n.weights, current))
                for n in layer.neurons
            ]
            current = [n.activation_function(t) for n, t in zip(layer.neurons, totals)]
            layer_totals.append(totals)
            layer_outputs.append(current)
        return layer_inputs, layer_totals, layer_outputs

    def train(self, training_inputs=None, training_outputs=None,
              epochs=EPOCHS, learning_rate=LEARNING_RATE):
        # Без аргументов (как в тесте) - генерируем данные сами
        if training_inputs is None or training_outputs is None:
            training_inputs, training_outputs = self.generate_data(300)

        indexes = list(range(len(training_inputs)))
        last_layer = len(self.layers) - 1

        for epoch in range(1, epochs + 1):
            random.shuffle(indexes)  # новый порядок примеров в каждой эпохе
            total_error = 0.0

            for idx in indexes:
                expected = training_outputs[idx]
                layer_inputs, layer_totals, layer_outputs = self._forward(training_inputs[idx])

                # 1) Ошибка на выходе: error = expected - predicted
                errors = [e - p for e, p in zip(expected, layer_outputs[last_layer])]
                total_error += sum(err * err for err in errors)  # MSE считает квадраты ошибок

                # 2) Дельты всех слоёв (идём с конца), веса пока не трогаем
                deltas = [None] * len(self.layers)
                for l in range(last_layer, -1, -1):
                    layer = self.layers[l]
                    layer_delta = []
                    for j, neuron in enumerate(layer.neurons):
                        if l == last_layer:
                            err = errors[j]
                        else:
                            # Ошибка скрытого нейрона = сумма дельт следующего слоя * веса связей с ним
                            nxt = self.layers[l + 1]
                            err = sum(nxt.neurons[k].weights[j] * deltas[l + 1][k]
                                      for k in range(len(nxt.neurons)))
                        layer_delta.append(err * neuron.derivative(layer_totals[l][j]))
                    deltas[l] = layer_delta

                # 3) Обновление весов: w_new = w_old + lr * delta * input
                for l, layer in enumerate(self.layers):
                    for j, neuron in enumerate(layer.neurons):
                        d = deltas[l][j]
                        for i in range(len(neuron.weights)):
                            neuron.weights[i] += learning_rate * d * layer_inputs[l][i]
                        neuron.bias += learning_rate * d

            if epoch % 1000 == 0 or epoch == epochs:
                mse = total_error / len(training_inputs)
                print(f"epoch {epoch}/{epochs}, MSE: {mse:.5f}")