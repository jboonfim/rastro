import json

import pytest

from pipeline.gerar import validar


def _idx(tmp_path, **mud):
    idx = {"N": 10, "exclusoes": {"total_arquivo": 15, "sem_suspeito": 3, "suspeito_sem_identificacao": 1, "sem_reacao": 1},
           "drugs": [{"slug": "x"}], "validacao": [{"drug": "A", "pt": "B", "consenso": 3}], **mud}
    (tmp_path / "index.json").write_text(json.dumps(idx), encoding="utf-8")
    (tmp_path / "x.json").write_text("{}", encoding="utf-8")


def test_saida_valida_passa(tmp_path):
    _idx(tmp_path)
    validar(tmp_path)


@pytest.mark.parametrize("mud", [{"N": 11}, {"validacao": [{"drug": "A", "pt": "B", "consenso": 1}]}, {"drugs": [{"slug": "y"}]}])
def test_saida_invalida_nao_publica(tmp_path, mud):
    _idx(tmp_path, **mud)
    with pytest.raises(SystemExit):
        validar(tmp_path)
