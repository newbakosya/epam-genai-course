"""Нейросеть для поиска максимума из трёх чисел из диапазона [-1, 1].

Это задача РЕГРЕССИИ (ответ - любое число из [-1, 1]), а не классификации,
поэтому используем линейный выход, функцию потерь MSE и метрику MAE.
Бинарная кросс-энтропия и accuracy здесь не подходят: нет двух классов.
Вместо accuracy считаем долю ответов, попавших в допуск (accuracy_within).
"""

import math
import random
from typing import List, Sequence, Tuple

from neuron.linear_neuron import LinearNeuron
from neuron.relu_neuron import ReluNeuron
from neuron_layer import NeuronLayer

HIDDEN_NEURONS = 12     # размер скрытого слоя
EPOCHS = 300            # эпох обучения (один проход по всем примерам = эпоха)
LEARNING_RATE = 0.01    # размер шага при обновлении весов
CORNER_REPEATS = 10     # сколько раз повторяем каждую угловую точку в дообучении


class NeuronNetwork:
    """Сеть, которая находит максимум из трёх чисел в диапазоне [-1, 1]."""

    def __init__(self):
        self.layers: List[NeuronLayer] = []

        # Фиксируем seed, чтобы обучение давало одинаковый результат при каждом запуске
        random.seed(42)

        # Скрытый слой: 3 входа -> 12 нейронов ReLU
        self.layers.append(NeuronLayer([ReluNeuron(3) for _ in range(HIDDEN_NEURONS)]))
        # Выходной слой: 1 линейный нейрон (на выходе само число, без сжатия)
        self.layers.append(NeuronLayer([LinearNeuron(HIDDEN_NEURONS)]))

        for layer in self.layers:
            self.initialize_weights(layer)

        # Сеть обучается прямо при создании (так сказано в шаблоне)
        start_inputs, start_outputs = self.generate_data(300)
        self.train(start_inputs, start_outputs, EPOCHS, LEARNING_RATE)

        # Проверка на НОВЫХ данных, которых сеть при обучении не видела
        check_inputs, check_outputs = self.generate_data(200)
        print(f"MAE на новых данных: {self.evaluate(check_inputs, check_outputs):.4f}, "
              f"доля ответов с ошибкой < 0.1: {self.accuracy_within(check_inputs, check_outputs):.3f}")

    # ------------------------------------------------------------------ данные
    @staticmethod
    def generate_data(count: int) -> Tuple[List[List[float]], List[List[float]]]:
        """Случайные тройки чисел из [-1, 1] и правильный ответ - их максимум."""
        inputs, outputs = [], []
        for _ in range(count):
            numbers = [random.uniform(-1.0, 1.0) for _ in range(3)]
            inputs.append(numbers)
            outputs.append([max(numbers)])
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
        output = list(inputs)
        for layer in self.layers:
            output = layer.activate(output)
        return output

    def evaluate(self, test_inputs, test_outputs) -> float:
        """Средняя ошибка |ответ сети - правильный ответ| на данных, которых сеть не видела."""
        total = sum(abs(self.predict(x)[0] - y[0]) for x, y in zip(test_inputs, test_outputs))
        return total / len(test_inputs)

    def accuracy_within(self, test_inputs, test_outputs, tolerance: float = 0.1) -> float:
        """Доля примеров, где ответ сети отличается от правильного меньше чем на tolerance."""
        good = sum(1 for x, y in zip(test_inputs, test_outputs)
                   if abs(self.predict(x)[0] - y[0]) < tolerance)
        return good / len(test_inputs)

    # --------------------------------------------------------------- обучение
    def _forward(self, inputs: Sequence[float]):
        """Прямой проход. Запоминаем входы слоёв и суммы до активации - они нужны для обратного прохода."""
        layer_inputs, layer_totals, layer_outputs = [], [], []
        current = list(inputs)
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
        # Без аргументов (как в тесте) - дообучаем на новых данных по умолчанию
        if training_inputs is None or training_outputs is None:
            training_inputs, training_outputs = self.generate_data(300)
            # Добавляем угловые точки куба: все сочетания -1 и 1 (например, [1, 1, 1] -> 1).
            # Случайные точки редко попадают на границы, а сеть должна уметь отвечать и там
            for a in (-1.0, 1.0):
                for b in (-1.0, 1.0):
                    for c in (-1.0, 1.0):
                        for _ in range(CORNER_REPEATS):
                            training_inputs.append([a, b, c])
                            training_outputs.append([max(a, b, c)])
            epochs = min(epochs, 100)  # дообучение короче первого обучения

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