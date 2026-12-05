"""Medidas de desproporcionalidade sobre a tabela 2×2.

    a = medicamento com o evento        b = medicamento com outros eventos
    c = outros medicamentos com o evento d = outros medicamentos, outros eventos

Referências: PRR e critério de Evans (Evans; Waller; Davis, 2001), ROR (Rothman; Lanes; Sacks, 2004),
IC bayesiano/BCPNN (Bate et al., 1998) com encolhimento e IC025 analítico (Norén; Hopstadius; Bate, 2013).
"""
import numpy as np

Z = 1.96  # IC 95%


def signals(a, b, c, d):
    """PRR e ROR com IC 95% (log-normal), qui² com correção de Yates e IC bayesiano com IC025. Aceita escalares ou arrays."""
    a, b, c, d = (np.asarray(x, float) for x in (a, b, c, d))
    n = a + b + c + d
    prr = (a / (a + b)) / (c / (c + d))
    se_prr = np.sqrt(1 / a - 1 / (a + b) + 1 / c - 1 / (c + d))
    ror = (a * d) / (b * c)
    se_ror = np.sqrt(1 / a + 1 / b + 1 / c + 1 / d)
    chi2 = n * (np.abs(a * d - b * c) - n / 2).clip(0) ** 2 / ((a + b) * (c + d) * (a + c) * (b + d))
    e = (a + b) * (a + c) / n  # esperado sob independência
    ic = np.log2((a + 0.5) / (e + 0.5))
    ic025 = ic - 3.3 * (a + 0.5) ** -0.5 - 2 * (a + 0.5) ** -1.5
    return dict(prr=prr, prr_lo=prr * np.exp(-Z * se_prr), prr_hi=prr * np.exp(Z * se_prr),
                ror=ror, ror_lo=ror * np.exp(-Z * se_ror), ror_hi=ror * np.exp(Z * se_ror),
                chi2=chi2, esperado=e, ic=ic, ic025=ic025)


def criterios(prr, chi2, a, ror_lo, ic025):
    """Os três critérios de sinal e o consenso (0 a 3)."""
    evans = (prr >= 2) & (chi2 >= 4) & (a >= 3)
    ror_s = ror_lo > 1
    bcpnn = ic025 > 0
    return evans, ror_s, bcpnn, evans.astype(int) + ror_s.astype(int) + bcpnn.astype(int)
