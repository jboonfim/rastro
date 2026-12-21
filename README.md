<div align="center">

<br />

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo/svg/rastro-horizontal-escuro.svg">
  <img src="logo/svg/rastro-horizontal-claro.svg" alt="Rastro" width="380">
</picture>

<br />
<br />

**O que o VigiMed revela sobre cada fármaco.**

Detecção de sinais de segurança de medicamentos com os dados abertos da Anvisa.

![Python](https://img.shields.io/badge/python-3.9+-0F1B2A?style=flat-square&logo=python&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-2.2+-0F1B2A?style=flat-square&logo=pandas&logoColor=white)
![JavaScript](https://img.shields.io/badge/site-JS_puro,_sem_build-0F1B2A?style=flat-square&logo=javascript&logoColor=white)
![Dados](https://img.shields.io/badge/dados-VigiMed_|_dez_2026-D92D3A?style=flat-square)

[O que faz](#o-que-faz) · [Como funciona](#como-funciona) · [Rodar](#rodar) · [Dá para confiar?](#dá-para-confiar) · [Limites](#limites) · [Método completo](docs/METODO.md)

<br />

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/inicio-escuro.png">
  <img src="docs/img/inicio-claro.png" alt="Página inicial do Rastro, com a busca por medicamento e os sinais mais fortes" width="100%">
</picture>

</div>

<br />

Todo ano, milhares de reações a medicamentos são notificadas à Anvisa. Uma notificação sozinha diz pouco. Centenas, comparadas com o resto da base, podem mostrar um padrão.

O **Rastro** cruza cada fármaco com cada evento adverso do VigiMed e mede o que aparece **mais do que o esperado**, com três métodos usados em farmacovigilância no mundo todo. Cada número abre a própria conta.

<div align="center">

| 363.820 | 1.007 | 34.580 | 29.357 |
|:---:|:---:|:---:|:---:|
| notificações analisadas | fármacos | pares com sinal (Evans) | com concordância 3/3 |

<sub>Notificações incluídas até 06/12/2026. Arquivos publicados pela Anvisa em 16/12/2026.</sub>

</div>

> [!IMPORTANT]
> Um sinal estatístico é uma hipótese a investigar. Não prova que o medicamento causou o evento e não substitui a avaliação da Anvisa nem de um profissional de saúde.

## O que faz

### Busca pela marca ou pelo princípio ativo

Ozempic, Wegovy e Rybelsus levam à mesma página: semaglutida. Ela mostra quantas notificações existem, quantas são graves e **de onde veio cada número**.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/farmaco-escuro.png">
  <img src="docs/img/farmaco-claro.png" alt="Página da semaglutida, com 2.616 notificações e a origem do número" width="100%">
</picture>

### Mostra o que se destaca

Os eventos com 3 casos ou mais, com filtro por concordância entre os métodos e por classe de órgão, e exportação em CSV.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/sinais-escuro.png">
  <img src="docs/img/sinais-claro.png" alt="Lista de sinais da semaglutida, com casos e medidas de cada evento" width="100%">
</picture>

### Abre a conta de cada sinal

Um clique abre o relatório com a tabela 2×2, as três medidas, cada critério calculado com os números do par, a gravidade e os casos por ano. Dá para imprimir ou salvar em PDF.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/relatorio-escuro.png">
  <img src="docs/img/relatorio-claro.png" alt="Relatório do sinal semaglutida e pancreatite, com a tabela 2×2 e as medidas" width="100%">
</picture>

## Como funciona

```mermaid
flowchart LR
    A[("VigiMed<br/>3 CSVs abertos")] --> B["Leitura<br/>conferida linha a linha"]
    B --> C["Agrupamento<br/>por princípio ativo"]
    C --> D["Tabela 2×2<br/>fármaco × evento"]
    D --> E["PRR"]
    D --> F["ROR"]
    D --> G["IC"]
    E & F & G --> H(["Concordância<br/>0 a 3"])
    H --> I["Site estático<br/>1 JSON por fármaco"]
```

**Um exemplo real: semaglutida e pancreatite.**

| | Com pancreatite | Sem pancreatite |
|---|---:|---:|
| **Com semaglutida** | **72** | 2.544 |
| **Outros fármacos** | 418 | 360.786 |

Se não houvesse relação, seriam esperados cerca de 3,5 casos. Foram 72.

| Medida | Pergunta que responde | Vira sinal quando | Neste par |
|---|---|---|---:|
| **PRR** | O evento é proporcionalmente mais comum com este fármaco? | PRR ≥ 2, χ² ≥ 4 e 3 casos ou mais | 23,78 ✓ |
| **ROR** | A chance do evento é maior com este fármaco? | limite inferior do IC 95% > 1 | 24,43 (≥ 18,97) ✓ |
| **IC** | Continua alto mesmo descontando a incerteza de poucos casos? | IC025 > 0 | 4,17 (IC025 3,78) ✓ |

Três de três: **concordância 3/3**. As fórmulas, os critérios e as referências estão em [docs/METODO.md](docs/METODO.md).

## Rodar

Só quer ver o site? Os dados já vêm gerados no repositório. Basta um servidor local:

```bash
cd site
python -m http.server 8000
```

Abra <http://localhost:8000>.

<details>
<summary><b>Gerar os dados do zero ou atualizar com arquivos novos da Anvisa</b></summary>

<br />

**1.** Instale as dependências (testado com Python 3.9):

```bash
pip install -r requirements-dev.txt
```

**2.** Baixe os três arquivos do VigiMed no [diretório de dados abertos da Anvisa](https://dados.anvisa.gov.br/dados/) e coloque em `documentos/`. Eles não estão no repositório porque o de notificações passa do limite de 100 MB do GitHub.

```
documentos/VigiMed_Notificacoes.csv
documentos/VigiMed_Reacoes.csv
documentos/VigiMed_Medicamentos.csv
```

**3.** Gere e teste (alguns minutos):

```bash
python -m pipeline.gerar
python -m pytest
```

Para ler de outra pasta, use `VIGIMED_DIR=caminho/da/pasta` antes dos dois comandos.

O pipeline para **sem tocar nos dados publicados** se a leitura não bater com o número de linhas dos arquivos, se as exclusões não fecharem com o total ou se um sinal conhecido deixar de aparecer.

</details>

<details>
<summary><b>Estrutura do projeto</b></summary>

<br />

```
pipeline/
  dados.py         leitura dos CSVs do VigiMed
  agrupamento.py   nomes e princípios -> fármaco; correções de codificação
  medidas.py       PRR, ROR, qui-quadrado e IC: as fórmulas, isoladas
  gerar.py         monta os JSON do site (ponto de entrada)
site/              front estático (HTML, CSS e JS, sem build)
tests/             fórmulas, leitura, agrupamento e JSON gerados
docs/              método completo e imagens
evidencias/        comparação com o painel da Anvisa: respostas e scripts
logo/              marca em SVG, PNG, PDF e ícones
```

</details>

## Dá para confiar?

A resposta não deve depender da palavra do autor. O que foi conferido:

- **Encontra o que já se sabe.** Nove associações conhecidas, como varfarina e hemorragia ou clozapina e neutropenia, aparecem com concordância 3/3.
- **Bate com o arquivo original.** As contagens dos fármacos foram refeitas a partir dos CSVs crus. As diferenças vêm das correções de codificação, todas publicadas.
- **As correções são públicas.** Algumas marcas estão codificadas com outro fármaco no VigiMed (Tridil, que é nitroglicerina, aparece também como trifluoperazina). São 132 correções em 4.731 notificações (1,3%), listadas uma a uma na página Método do site.
- **Foi comparado com o painel da Anvisa.** Em 21/12/2026, 2.887 de 3.605 princípios ativos tinham número idêntico e 3.054 ficavam a até 1%. Pedidos, respostas e scripts estão em [`evidencias/`](evidencias/).

<details>
<summary><b>Por que alguns números diferem do painel da Anvisa?</b></summary>

<br />

- **O painel conta casos, o Rastro conta notificações.** O painel junta notificações com a mesma identificação mundial. Esse campo não vem no arquivo aberto. No infliximabe, 13.166 notificações viram 12.233 casos.
- **O Rastro agrupa.** No painel, "Ribociclibe" e "Succinato de ribociclibe" são itens separados. Aqui são um só.
- **O Rastro corrige codificação.** O painel mostra o dado como foi registrado.

A comparação completa está em [docs/METODO.md](docs/METODO.md#conferência-com-o-painel-da-anvisa).

</details>

## Limites

- **Não mede risco.** Não se sabe quantas pessoas usaram cada medicamento, então os números não servem para calcular taxas nem para comparar qual é mais seguro.
- **Notificação tem viés.** Muita reação nunca é notificada, e medicamentos novos ou na mídia são mais notificados.
- **Pode haver caso repetido.** Sem a identificação mundial, não dá para juntar com segurança duas notificações do mesmo caso, e isso pode inflar alguns sinais.
- **"Suspeito" é a opinião de quem notificou**, não uma confirmação.
- **Ainda pode haver erro de codificação** na origem que não foi identificado.

## Autor

Feito por **Jakson Barros Bonfim** · [LinkedIn](https://www.linkedin.com/in/jaksonb/) · [GitHub](https://github.com/jboonfim)

Achou um número estranho? Conte qual fármaco e qual evento. Erro apontado é erro corrigido.

<sub>Projeto independente, sem vínculo com a Anvisa. Dados: VigiMed, Portal Brasileiro de Dados Abertos. Licença do código: a definir.</sub>
