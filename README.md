# Rastro

Detecção de sinais de segurança de medicamentos com os dados abertos do **VigiMed**, o sistema de notificação de eventos adversos da Anvisa.

Para cada par medicamento × evento adverso, o Rastro monta uma tabela 2×2 sobre todas as notificações e calcula três medidas de desproporcionalidade usadas por agências reguladoras: **PRR**, **ROR** e **IC bayesiano (BCPNN)**. O resultado é um site estático onde é possível buscar um medicamento, ver quais eventos aparecem mais do que o esperado e abrir o cálculo de cada sinal.

> Um sinal estatístico é uma hipótese a investigar. Não prova causalidade e não substitui a avaliação da Anvisa.

## Números da base atual

| | |
|---|---|
| Notificações analisadas | 349.774 |
| Medicamentos (agrupados por princípio ativo) | 1.051 |
| Pares com sinal pelo critério de Evans | 33.912 |
| Pares com concordância dos três métodos (3/3) | 28.797 |

Base: arquivos abertos do VigiMed com notificações incluídas até 13/09/2026. Para atualizar, baixe os CSVs novos e rode o pipeline (abaixo). Se a leitura de algum arquivo não bater com o número de linhas, o pipeline para sem tocar nos dados publicados.

## Como rodar

Testado com Python 3.9.

```bash
pip install -r requirements-dev.txt
```

**1. Dados.** Baixe os três arquivos do VigiMed no [diretório oficial de dados abertos da Anvisa](https://dados.anvisa.gov.br/dados/) e coloque em `documentos/`:

```
documentos/VigiMed_Notificacoes.csv
documentos/VigiMed_Reacoes.csv
documentos/VigiMed_Medicamentos.csv
```

Os CSVs não estão no repositório: o de notificações passa de 100 MB, o limite do GitHub.

**2. Testes.**

```bash
python -m pytest
```

**3. Gerar os dados do site** (leva alguns minutos):

```bash
python -m pipeline.gerar
```

Os arquivos saem em `site/data/`.

**4. Abrir o site.** Ele lê os JSON por `fetch`, então precisa de um servidor local:

```bash
cd site
python -m http.server 8000
```

Depois abra http://localhost:8000.

## Estrutura

```
pipeline/
  medidas.py       PRR, ROR, qui-quadrado e IC bayesiano: as fórmulas, isoladas
  agrupamento.py   princípio ativo registrado -> grupo, sais e termos MedDRA equivalentes
  dados.py         leitura dos CSVs do VigiMed
  gerar.py         monta os JSON do site (ponto de entrada)
tests/             testes das fórmulas e dos agrupamentos
site/              front estático (HTML, CSS e JS, sem build)
logo/              marca em SVG, PNG, PDF e ícones
```

## Método

### Universo

Notificações únicas que têm ao menos um medicamento **suspeito** e uma reação. O papel de cada medicamento vem do `VigiMed_Medicamentos.csv`, uma linha por medicamento. Entra só o papel "Suspeito", o mesmo critério do painel de Farmacovigilância da Anvisa. Interação, concomitantes e medicamentos não administrados ficam de fora. Das 363.249 notificações do arquivo, ficam de fora 12.359 sem medicamento suspeito, 815 com suspeito sem nome nem princípio ativo e 301 sem reação registrada [6].

Os CSVs são lidos sem tratar aspas como delimitador (`csv.QUOTE_NONE`): nesta exportação as aspas fazem parte do texto, e lê-las como delimitador funde centenas de linhas de Medicamentos num registro só. Um teste confere que cada arquivo dá um registro por linha física.

### Agrupamentos

**Medicamentos por princípio ativo.** A unidade de análise é o princípio ativo. Cada linha de medicamento suspeito entra num grupo por uma destas regras, todas em `pipeline/agrupamento.py`:

| Regra | O que faz | Exemplo |
|---|---|---|
| Princípio ativo registrado | usa o princípio que o VigiMed codificou naquela linha (WHODrug, 99,5% das linhas suspeitas), ignorando maiúsculas, acentos, sais, hidratos, sufixos de biossimilar e língua | Vancomycin e Cloridrato de vancomicina → Vancomicina |
| Correção pela bula | codificação comprovadamente errada no VigiMed | Dotarem e Clariscan (registrados como gadobenato) → Gadoterato de meglumina |
| Sem princípio registrado | nome inequívoco da lista revisada; senão o nome fica como veio | Wegovy → Semaglutida |

Como o grupo vem da linha, um mesmo nome comercial usado para fármacos diferentes não é forçado num grupo só (Taxilan aparece como paclitaxel e como perazina). Ésteres **não** são removidos, porque mudam a formulação: dipropionato de betametasona, acetato de betametasona e betametasona são grupos diferentes. Fosfato e succinato também ficam. Quando o sal é o próprio fármaco (cloreto de sódio, carbonato de lítio, sulfato de magnésio), ele não é removido.

**Termos MedDRA (agrupamento analítico).** Termos que só diferem no nome do local (dor no local de aplicação, de injeção ou de vacinação) são somados como "no local de administração", para triagem de reações locais. Os PTs originais e a contagem de cada um ficam visíveis no relatório. Infusão, punção e incisão ficam separados.

O site mostra, em cada medicamento e em cada evento, quais nomes e termos foram agrupados, quantas notificações cada um tem e por qual regra entrou.

### Medidas e critérios de sinal

| Medida | Fórmula | Sinal quando |
|---|---|---|
| PRR | [a/(a+b)] ÷ [c/(c+d)] | PRR ≥ 2, χ² de Yates ≥ 4 e a ≥ 3 (Evans) [1] |
| ROR | (a·d) ÷ (b·c), IC 95% log-normal | limite inferior > 1 [2, 3] |
| IC | log₂[(a+0,5) ÷ (E+0,5)], E = (a+b)(a+c)/N | IC025 > 0, aproximação analítica [4, 5] |

Só entram medicamentos com 20 notificações ou mais e pares com 3 casos ou mais. Pares com c = 0 (o evento só aparece com aquele medicamento) ficam de fora, porque PRR e ROR não têm valor definido; na base atual são 106.

O consenso (0 a 3) é o número de métodos que apontam sinal. "Concordância 3/3" significa que os três métodos apontam sinal. Continua sendo hipótese, não confirmação clínica.

### Validação

Antes de confiar no método, testamos sinais já conhecidos na literatura e em bula:

| Medicamento | Evento | Casos | Métodos |
|---|---|---|---|
| Semaglutida | Pancreatite | 72 | 3/3 |
| Liraglutida | Pancreatite | 33 | 3/3 |
| Liraglutida | Colelitíase | 21 | 3/3 |
| Semaglutida | Náusea | 419 | 3/3 |
| Isotretinoína | Olho seco | 9 | 3/3 |
| Clozapina | Neutropenia | 8 | 3/3 |
| Varfarina | Hemorragia | 156 | 3/3 |
| Metformina | Diarreia | 121 | 3/3 |
| Dipirona | Agranulocitose | 13 | 3/3 |

Os nove fecham com 3/3. `tests/test_saida.py` confere que continuam aparecendo a cada geração.

### Conferência com o painel da Anvisa

O [painel de Farmacovigilância da Anvisa](https://www.gov.br/anvisa/pt-br/acessoainformacao/dadosabertos/informacoes-analiticas/notificacoes-de-farmacovigilancia) (Power BI) foi conferido pela API pública de leitura do Power BI em 05/12/2026. Ele aplica três filtros fixos: medicamento com papel "Suspeito", notificação enviada ao VigiLyze e exclusão de ensaios clínicos (COPEC). Os arquivos abertos já vêm com os dois últimos aplicados; o Rastro aplica o primeiro.

A diferença que sobra tem duas causas, ambas medidas no próprio modelo do painel:

1. **Casos repetidos.** O card de total conta casos distintos pela "Identificação única no mundo". Quando uma empresa envia o mesmo caso mais de uma vez, as notificações têm IDs diferentes no VigiMed e o mesmo ID mundial. O painel conta uma vez; o arquivo aberto **não traz esse campo**, então o Rastro não tem como juntar.
2. **Data.** O painel foi atualizado em 16/11/2026; o arquivo aberto vai até 13/09/2026.

| | Notificações |
|---|---|
| Painel, sem descontar repetidas | 357.278 |
| Painel, casos repetidos pelo ID mundial | − 6.929 |
| Painel, card de total | 348.373 |
| Arquivo aberto com ao menos um suspeito | 350.890 |
| Rastro (suspeito identificado e reação registrada) | 349.774 |

Por princípio ativo (mesmo princípio exatamente como codificado):

| Princípio | Card do painel | Medida do painel sem juntar repetidas | Arquivo aberto |
|---|---|---|---|
| Infliximabe | 11.878 | 12.867 | 12.867 |
| Golimumabe | 4.154 | 4.297 | 4.322 |

Dos 38 princípios consultados (infliximabe, golimumabe, dipirona, semaglutida, morfina, varfarina, vancomicina e combinações), 29 dão exatamente o mesmo número no card do painel e no arquivo, e outros 7 diferem em 1 a 17 notificações. O Infliximabe e o Golimumabe, da Janssen, concentram os envios repetidos pela empresa. As fórmulas internas das medidas do painel não são públicas, e elas não somam exatamente entre si, então a conta acima é uma conferência, não uma reconstrução do painel.

Os números do Rastro também foram recalculados por um script independente, só com o módulo `csv` do Python, direto dos arquivos: o N, as exclusões e o par Morfina × Miose (324 casos, 80 graves, 2 fatais) bateram exatamente.

## Limitações

- Notificação espontânea tem subnotificação e viés: medicamentos novos ou em evidência na mídia são mais notificados.
- O arquivo aberto não traz a identificação única mundial do caso, que o painel da Anvisa usa para juntar envios repetidos. Por isso o Rastro conta notificações, não casos, e fica acima do painel nos medicamentos com muitos reenvios das empresas (Infliximabe: 12.853 no Rastro contra 11.878 casos no painel). Não removemos duplicatas por semelhança, porque não há como provar que duas notificações são o mesmo caso. A contagem informativa de notificações idênticas em UF, sexo, nascimento, início do evento, medicamentos e reações dá 1.002 (0,3%).
- Os números não servem para calcular taxas nem comparar a segurança de medicamentos, porque não se sabe quantas pessoas usaram cada um [6].
- O papel "suspeito" é a avaliação de quem notificou, não uma confirmação de causalidade.
- O agrupamento confia na codificação de princípio ativo do VigiMed. Quando a notificação diz só "Prednisolona", não dá para saber se era acetato de prednisolona, e erros de codificação ainda não conhecidos continuam nos dados.
- Fora o local de administração, termos MedDRA parecidos continuam separados.
- Reações, gravidade e óbito vêm do `VigiMed_Reacoes.csv`, uma linha por reação. As 322 notificações ausentes dele usam a lista de reações e a gravidade da própria notificação.

## Referências

1. EVANS, S. J. W.; WALLER, P. C.; DAVIS, S. Use of proportional reporting ratios (PRRs) for signal generation from spontaneous adverse drug reaction reports. **Pharmacoepidemiology and Drug Safety**, v. 10, n. 6, p. 483-486, 2001. DOI: https://doi.org/10.1002/pds.677.
2. ROTHMAN, K. J.; LANES, S.; SACKS, S. T. The reporting odds ratio and its advantages over the proportional reporting ratio. **Pharmacoepidemiology and Drug Safety**, v. 13, n. 8, p. 519-523, 2004. DOI: https://doi.org/10.1002/pds.1001.
3. VAN PUIJENBROEK, E. P. *et al.* A comparison of measures of disproportionality for signal detection in spontaneous reporting systems for adverse drug reactions. **Pharmacoepidemiology and Drug Safety**, v. 11, n. 1, p. 3-10, 2002. DOI: https://doi.org/10.1002/pds.668.
4. BATE, A. *et al.* A Bayesian neural network method for adverse drug reaction signal generation. **European Journal of Clinical Pharmacology**, v. 54, n. 4, p. 315-321, 1998. DOI: https://doi.org/10.1007/s002280050466.
5. NORÉN, G. N.; HOPSTADIUS, J.; BATE, A. Shrinkage observed-to-expected ratios for robust and transparent large-scale pattern discovery. **Statistical Methods in Medical Research**, v. 22, n. 1, p. 57-69, 2013. DOI: https://doi.org/10.1177/0962280211403604.
6. AGÊNCIA NACIONAL DE VIGILÂNCIA SANITÁRIA (Brasil). **Dados abertos: notificações em farmacovigilância**: documentação e dicionário de dados. Versão 1.00. Brasília: Anvisa, set. 2021. Disponível no Portal Brasileiro de Dados Abertos, junto aos arquivos do VigiMed.

## Licença

A definir.
