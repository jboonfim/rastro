import math

import numpy as np

from pipeline.medidas import criterios, signals


def test_exemplo_de_livro():
    # a=20, b=80, c=100, d=9800: PRR = (20/100)/(100/9900) = 19,8; ROR = 20·9800/(80·100) = 24,5
    s = signals(20, 80, 100, 9800)
    assert math.isclose(s["prr"], 19.8)
    assert math.isclose(s["ror"], 24.5)
    assert s["chi2"] > 4 and s["ic025"] > 0


def test_sem_desproporcao():
    s = signals(5, 995, 500, 98500)
    assert abs(s["prr"] - 0.99) < 0.02
    assert s["ic025"] < 0


def test_ic95_do_ror_pela_formula():
    a, b, c, d = 12, 300, 400, 50000
    s = signals(a, b, c, d)
    se = math.sqrt(1 / a + 1 / b + 1 / c + 1 / d)
    assert math.isclose(s["ror_lo"], s["ror"] * math.exp(-1.96 * se))
    assert math.isclose(s["ror_hi"], s["ror"] * math.exp(1.96 * se))


def test_yates_e_ic_bayesiano():
    a, b, c, d = 8, 92, 40, 9860
    n = a + b + c + d
    s = signals(a, b, c, d)
    yates = n * (abs(a * d - b * c) - n / 2) ** 2 / ((a + b) * (c + d) * (a + c) * (b + d))
    e = (a + b) * (a + c) / n
    ic = math.log2((a + 0.5) / (e + 0.5))
    assert math.isclose(s["chi2"], yates)
    assert math.isclose(s["esperado"], e)
    assert math.isclose(s["ic"], ic)
    # IC025 analítico de Norén et al. (2013)
    assert math.isclose(s["ic025"], ic - 3.3 * (a + 0.5) ** -0.5 - 2 * (a + 0.5) ** -1.5)


def test_criterios_de_sinal():
    # Evans exige os três: PRR ≥ 2, χ² ≥ 4 e 3 casos
    evans, ror_s, bcpnn, consenso = criterios(np.array([3.0, 3.0, 1.5]), np.array([10.0, 10.0, 10.0]),
                                              np.array([5, 2, 5]), np.array([1.2, 1.2, 0.8]), np.array([0.5, -0.1, -0.3]))
    assert list(evans) == [True, False, False]
    assert list(consenso) == [3, 1, 0]  # 2ª linha: só o ROR passa (2 casos reprova Evans; IC025 negativo)
