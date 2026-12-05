"""Confere os dados gerados antes de publicar. Roda depois de `python -m pipeline.gerar`; sem dados gerados, pula."""
import json

import pytest

from pipeline.dados import RAIZ

INDEX = RAIZ / "site" / "data" / "index.json"
pytestmark = pytest.mark.skipif(not INDEX.exists(), reason="rode python -m pipeline.gerar antes")


@pytest.fixture(scope="module")
def d():
    return json.loads(INDEX.read_text(encoding="utf-8"))


def test_base_nao_encolheu(d):
    # a base só cresce; menos que isso indica download cortado ou leitura quebrada
    assert d["N"] > 340_000
    assert len(d["drugs"]) > 1_000


def test_recortes_somam_o_total(d):
    for campo in ("sexo", "idade", "uf", "entrada"):
        assert sum(d[campo].values()) == d["N"], campo


def test_sinais_conhecidos_continuam_aparecendo(d):
    # controle positivo: se um sinal consolidado some, o método ou os dados quebraram
    fracos = [f"{v['drug']} × {v['pt']}: {v['consenso']}/3" for v in d["validacao"] if v["consenso"] < 2]
    assert not fracos, fracos


def test_todo_medicamento_tem_arquivo(d):
    faltando = [x["slug"] for x in d["drugs"] if not (INDEX.parent / f"{x['slug']}.json").exists()]
    assert not faltando, faltando[:5]
