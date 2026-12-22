# Método

Como o Rastro transforma os arquivos abertos do VigiMed em sinais. Visão geral no [README](../README.md).

## Universo

Notificações únicas que têm ao menos um medicamento **suspeito** e uma reação. O papel de cada medicamento vem do `VigiMed_Medicamentos.csv`, uma linha por medicamento. Entra só o papel "Suspeito", o mesmo critério do painel de Farmacovigilância da Anvisa. Interação, concomitantes e medicamentos não administrados ficam de fora. Das 378.201 notificações do arquivo, ficam de fora 13.225 sem medicamento suspeito, 840 com suspeito sem nome nem princípio ativo e 316 sem reação registrada [6].

Os CSVs são lidos sem tratar aspas como delimitador (`csv.QUOTE_NONE`): nesta exportação as aspas fazem parte do texto, e lê-las como delimitador funde centenas de linhas de Medicamentos num registro só. Um teste confere que cada arquivo dá um registro por linha física.

## Agrupamentos

**Medicamentos por princípio ativo.** A unidade de análise é o princípio ativo. Cada linha de medicamento suspeito entra num grupo por uma destas regras, todas em `pipeline/agrupamento.py`:

| Regra | O que faz | Exemplo |
|---|---|---|
| Princípio ativo registrado | usa o princípio que o VigiMed codificou naquela linha (WHODrug, 99,5% das linhas suspeitas), ignorando maiúsculas, acentos, sais, hidratos, sufixos de biossimilar e língua | Vancomycin e Cloridrato de vancomicina → Vancomicina |
| Correção pela bula | marca codificada com outro fármaco no VigiMed; a lista completa está na página Método | Dotarem e Clariscan (registrados como gadobenato) → Gadoterato de meglumina; Noripurum EV (registrado como polimaltose) → Sacarato de óxido férrico |
| Sem princípio registrado | nome inequívoco da lista revisada; senão o nome fica como veio | Wegovy → Semaglutida |

Como o grupo vem da linha, um mesmo nome comercial usado para produtos diferentes não é forçado num grupo só (Dulcolax aparece como bisacodil e como picossulfato de sódio). Ésteres **não** são removidos, porque mudam a formulação: dipropionato de betametasona, acetato de betametasona e betametasona são grupos diferentes. Fosfato, succinato e outros só são unidos ao fármaco base quando estão na lista revisada `UNIR` (succinato de ribociclibe = ribociclibe; fosfato de clindamicina = clindamicina). Formulações lipossomais de doxorrubicina e anfotericina B ficam em grupos próprios. Quando o sal é o próprio fármaco (cloreto de sódio, carbonato de lítio, sulfato de magnésio), ele não é removido.

**Termos MedDRA (agrupamento analítico).** Termos que só diferem no nome do local (dor no local de aplicação, de injeção ou de vacinação) são somados como "no local de administração", para triagem de reações locais. Os PTs originais e a contagem de cada um ficam visíveis no relatório. Infusão, punção e incisão ficam separados.

O site mostra, em cada medicamento e em cada evento, quais nomes e termos foram agrupados, quantas notificações cada um tem e por qual regra entrou.

Quando a mesma marca existe em composições diferentes, a correção depende da apresentação informada: Flagyl registrado com nistatina só passa a metronidazol se a linha indicar forma oral ou injetável.

## Medidas e critérios de sinal

| Medida | Fórmula | Sinal quando |
|---|---|---|
| PRR | [a/(a+b)] ÷ [c/(c+d)] | PRR ≥ 2, χ² de Yates ≥ 4 e a ≥ 3 (Evans) [1] |
| ROR | (a·d) ÷ (b·c), IC 95% log-normal | limite inferior > 1 [2, 3] |
| IC | log₂[(a+0,5) ÷ (E+0,5)], E = (a+b)(a+c)/N | IC025 > 0, aproximação analítica [4, 5] |

Só entram medicamentos com 20 notificações ou mais e pares com 3 casos ou mais. Pares com c = 0 (o evento só aparece com aquele medicamento) ficam de fora, porque PRR e ROR não têm valor definido; na base atual são 109.

O consenso (0 a 3) é o número de métodos que apontam sinal. "Concordância 3/3" significa que os três métodos apontam sinal. Os três analisam os mesmos dados com critérios diferentes, então a concordância não equivale a três confirmações independentes. Continua sendo hipótese, não confirmação clínica.

O IC025 usa a aproximação analítica publicada [5]. Em 21/12/2026, trocá-la pelo quantil numérico do modelo gama-Poisson correspondente faria mais 485 dos 61.329 pares passarem do limiar, e nenhum deixaria de passar: nesta base, a aproximação é conservadora.

## Validação

O método foi testado com sinais já conhecidos na literatura e em bula:

| Medicamento | Evento | Casos | Métodos |
|---|---|---|---|
| Semaglutida | Pancreatite | 72 | 3/3 |
| Liraglutida | Pancreatite | 33 | 3/3 |
| Liraglutida | Colelitíase | 21 | 3/3 |
| Semaglutida | Náusea | 579 | 3/3 |
| Isotretinoína | Olho seco | 9 | 3/3 |
| Clozapina | Neutropenia | 8 | 3/3 |
| Varfarina | Hemorragia | 158 | 3/3 |
| Metformina | Diarreia | 124 | 3/3 |
| Dipirona | Agranulocitose | 14 | 3/3 |

Os nove fecham com 3/3. `tests/test_saida.py` confere que continuam aparecendo a cada geração.

## Conferência com o painel da Anvisa

Em 21/12/2026 comparamos os arquivos abertos de 16/12/2026 com o [painel de Farmacovigilância da Anvisa](https://www.gov.br/anvisa/pt-br/acessoainformacao/dadosabertos/informacoes-analiticas/notificacoes-de-farmacovigilancia), pela API pública de leitura do Power BI.

| | |
|---|---|
| Card de total do painel | 362.444 |
| Rastro | 363.820 (0,4% a mais) |
| Princípios ativos em comum (painel × arquivo de medicamentos) | 3.605 |
| Com número idêntico | 3.265 (90,57%) |
| Com diferença de até 1% do painel | 3.422 (94,92%) |
| Com diferença de até 1% ou 2 notificações | 3.527 (97,84%) |
| Divergência absoluta ponderada (soma das diferenças ÷ soma do painel) | 2.739 ÷ 421.970 = 0,65% |

A comparação usa os princípios como registrados, antes dos agrupamentos do Rastro, e as notificações com medicamento suspeito e linha no arquivo de notificações, as únicas que o Rastro aproveita. Contando também os IDs que só existem no arquivo de medicamentos, seriam 2.887 (80%) idênticos e 3.054 (85%) com até 1%.

A ausência do identificador mundial do caso nos arquivos abertos limita a reprodução das contagens do painel. Entre as estratégias avaliadas, preservar as notificações sem deduplicação automática produziu a maior concordância: quatro formas de juntar repetidas só com os campos abertos ficaram entre 81,61% e 86,91% de números idênticos.

### Os 340 princípios com número diferente

Cruzamos, notificação por notificação, os IDs de todos eles com os do painel. A diferença de cada um fecha exatamente com três parcelas: casos repetidos, casos que só o painel conta naquele princípio e notificações que só o arquivo aberto tem.

| O que explica a diferença | Princípios | Soma das diferenças |
|---|---|---|
| Só casos com mais de uma notificação | 326 | 2.373 |
| Casos repetidos, combinados ou não com codificação ou presença diferente entre as fontes (acima do painel) | 6 | 323 |
| Codificação diferente entre as fontes (abaixo do painel) | 8 | 43 |

- **Vacina COVID-19 (778 no arquivo, 813 no painel)**: o painel conta 41 casos que no arquivo aberto estão apenas como a vacina ChAdOx1 (AstraZeneca). Descontadas 6 repetições, restam os 35 de diferença.
- **Infliximabe (13.162 e 12.233)**: as 929 notificações de diferença são repetições. O painel lista outros 4 IDs, de casos que já estavam na conta, e por isso a diferença entre IDs e casos dentro do painel é 933.
- **Durvalumabe e Fluoruracila**: cada um tem uma notificação no arquivo aberto que não aparece na contagem do painel.

Em uma amostra aleatória de 200 princípios com número idêntico, 194 têm exatamente as mesmas notificações. Nos outros 6, o painel lista um ID a mais, de um caso que já estava na conta. O painel é uma referência de comparação, não um padrão de verdade: ele conta casos, e o Rastro conta notificações.

Para repetir a conferência:

1. No painel, filtre medicamentos suspeitos e notificações enviadas ao VigiLyze, sem os ensaios clínicos da COPEC, como na visão pública.
2. Para cada princípio, obtenha o ID da notificação e o ID mundial do caso.
3. No arquivo aberto, separe os IDs com o mesmo princípio como suspeito e linha no arquivo de notificações.
4. Compare os dois conjuntos. A diferença é igual às repetições nos IDs em comum, mais os IDs que só o arquivo aberto tem, menos os casos que só o painel conta.

Os identificadores individuais usados na conferência não são publicados.

Para dez princípios, a maioria entre os de maior diferença, cruzamos os IDs das notificações um a um:

| Princípio | IDs no arquivo de medicamentos | Sem linha no arquivo de notificações | IDs no painel | IDs mundiais distintos | Card do painel |
|---|---|---|---|---|---|
| Infliximabe | 13.224 | 62 | 13.166 | 12.233 | 12.233 |
| Dipirona | 5.682 | 12 | 5.671 | 5.665 | 5.665 |
| Golimumabe | 4.435 | 36 | 4.400 | 4.265 | 4.265 |
| Secuquinumabe | 2.230 | 295 | 1.936 | 1.913 | 1.913 |
| Succinato de ribociclibe | 2.104 | 332 | 1.776 | 1.725 | 1.725 |

Nos dez, a diferença tem duas causas:

1. **Casos repetidos.** O card é igual ao número de identificações mundiais distintas. Notificações diferentes do mesmo caso contam uma vez no painel. O arquivo aberto não traz esse campo, então o Rastro conta notificações.
2. **Notificações sem registro principal.** Todos os IDs que só existem no arquivo de medicamentos não têm linha no arquivo de notificações. O Rastro também os exclui.

Essa comparação usa o princípio como foi registrado. No site, o total de um fármaco também pode diferir do painel porque o Rastro reúne sais e nomes do mesmo fármaco e corrige marcas codificadas com outro princípio.

Fora isso, as notificações são as mesmas: só 19 IDs aparecem no painel e não no arquivo, somando os dez princípios. Nos demais princípios comparamos apenas as contagens.

## Limitações

- Notificação espontânea tem subnotificação e viés: medicamentos novos ou em evidência na mídia são mais notificados.
- O arquivo aberto não traz a identificação única mundial do caso, que o painel da Anvisa usa para juntar envios repetidos. Por isso o Rastro conta notificações, não casos, e fica acima do painel nos medicamentos com muitos reenvios das empresas (no Infliximabe, 13.166 notificações no painel correspondem a 12.233 casos). Não removemos duplicatas por semelhança, porque só a identificação mundial aponta o mesmo caso com segurança. A contagem informativa de notificações idênticas em UF, sexo, nascimento, início do evento, medicamentos e reações dá 1.014 (0,3%). Em 21/12/2026, retirá-las faria 104 dos 29.357 pares com concordância 3/3 deixarem de tê-la (0,35%). Essa medição não alcança as repetições que só a identificação mundial revela, então o efeito pode ser maior em alguns fármacos, como o infliximabe.
- Os números não servem para calcular taxas nem comparar a segurança de medicamentos, porque não se sabe quantas pessoas usaram cada um [6].
- O papel "suspeito" é a avaliação de quem notificou, não uma confirmação de causalidade.
- O agrupamento parte da codificação de princípio ativo do VigiMed. Corrigimos os erros identificados, listados na página Método. Quando a notificação diz só "Prednisolona", ela fica em Prednisolona, mesmo que o produto fosse um éster, como o acetato.
- Fora o local de administração, termos MedDRA parecidos continuam separados.
- Reações, gravidade e óbito vêm do `VigiMed_Reacoes.csv`, uma linha por reação. Das 338 notificações sem termo nessa tabela, 22 são aproveitadas pela lista de reações da própria notificação; nelas a gravidade e o óbito são da notificação inteira, não de cada reação. As outras ficam fora por falta de reação.

## Reproduzir

Testado com Python 3.9.

1. Instale as dependências: `pip install -r requirements-dev.txt`.
2. Baixe `VigiMed_Notificacoes.csv`, `VigiMed_Reacoes.csv` e `VigiMed_Medicamentos.csv` no [diretório de dados abertos da Anvisa](https://dados.anvisa.gov.br/dados/) e coloque em `documentos/`. Para ler de outra pasta, use a variável `VIGIMED_DIR`. Os arquivos não estão no repositório porque o de notificações passa do limite de 100 MB do GitHub.
3. Gere os dados com `python -m pipeline.gerar` e rode os testes com `python -m pytest`.
4. Para abrir o site localmente, rode `python -m http.server 8000` dentro de `site/`.

O pipeline para sem tocar nos dados publicados se a leitura não bater com o número de linhas dos arquivos, se as exclusões não fecharem com o total ou se um controle positivo cair abaixo de 2/3.

## Referências

1. EVANS, S. J. W.; WALLER, P. C.; DAVIS, S. Use of proportional reporting ratios (PRRs) for signal generation from spontaneous adverse drug reaction reports. **Pharmacoepidemiology and Drug Safety**, v. 10, n. 6, p. 483-486, 2001. DOI: https://doi.org/10.1002/pds.677.
2. ROTHMAN, K. J.; LANES, S.; SACKS, S. T. The reporting odds ratio and its advantages over the proportional reporting ratio. **Pharmacoepidemiology and Drug Safety**, v. 13, n. 8, p. 519-523, 2004. DOI: https://doi.org/10.1002/pds.1001.
3. VAN PUIJENBROEK, E. P. *et al.* A comparison of measures of disproportionality for signal detection in spontaneous reporting systems for adverse drug reactions. **Pharmacoepidemiology and Drug Safety**, v. 11, n. 1, p. 3-10, 2002. DOI: https://doi.org/10.1002/pds.668.
4. BATE, A. *et al.* A Bayesian neural network method for adverse drug reaction signal generation. **European Journal of Clinical Pharmacology**, v. 54, n. 4, p. 315-321, 1998. DOI: https://doi.org/10.1007/s002280050466.
5. NORÉN, G. N.; HOPSTADIUS, J.; BATE, A. Shrinkage observed-to-expected ratios for robust and transparent large-scale pattern discovery. **Statistical Methods in Medical Research**, v. 22, n. 1, p. 57-69, 2013. DOI: https://doi.org/10.1177/0962280211403604.
6. AGÊNCIA NACIONAL DE VIGILÂNCIA SANITÁRIA (Brasil). **Dados abertos: notificações em farmacovigilância**: documentação e dicionário de dados. Versão 1.00. Brasília: Anvisa, set. 2021. Disponível no Portal Brasileiro de Dados Abertos, junto aos arquivos do VigiMed.
