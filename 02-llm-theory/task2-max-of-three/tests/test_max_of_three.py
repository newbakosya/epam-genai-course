import os
import sys

sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
from neuron_network import NeuronNetwork


def test_known_cases():
    # Заранее известные тройки и их максимум
    network = NeuronNetwork()
    cases = [
        ([0.5, 0.3, 0.1], 0.5),
        ([-0.5, -0.3, -0.1], -0.1),
        ([1.0, -1.0, 0.0], 1.0),
        ([-0.9, 0.8, -0.2], 0.8),
    ]
    for numbers, expected in cases:
        prediction = network.predict(numbers)[0]
        assert abs(prediction - expected) < 0.15, f"Неверный ответ для {numbers}: {prediction}"


def test_error_on_unseen_data():
    # Проверка на новых данных, которых сеть при обучении не видела
    network = NeuronNetwork()
    test_inputs, test_outputs = network.generate_data(500)
    assert network.evaluate(test_inputs, test_outputs) < 0.1


def test_max_does_not_depend_on_position():
    # Максимум не должен зависеть от того, на каком месте стоит число
    network = NeuronNetwork()
    answers = [
        network.predict([0.7, -0.4, 0.1])[0],
        network.predict([-0.4, 0.7, 0.1])[0],
        network.predict([0.1, -0.4, 0.7])[0],
    ]
    assert max(answers) - min(answers) < 0.15


def test_most_answers_are_within_tolerance():
    # Не меньше 90% ответов на новых данных ошибаются меньше чем на 0.1
    network = NeuronNetwork()
    test_inputs, test_outputs = network.generate_data(500)
    assert network.accuracy_within(test_inputs, test_outputs, 0.1) >= 0.9