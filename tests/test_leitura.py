import pytest

from pipeline.dados import DOCS, ARQUIVOS, ler, linhas_fisicas


@pytest.mark.parametrize("nome", ARQUIVOS)
def test_um_registro_por_linha_fisica(nome):
    if not (DOCS / nome).exists():
        pytest.skip("CSV não baixado")
    df = ler(nome, ["IDENTIFICACAO_NOTIFICACAO"])
    assert len(df) == linhas_fisicas(nome)
    assert df.IDENTIFICACAO_NOTIFICACAO.str.startswith("BR-").all()
