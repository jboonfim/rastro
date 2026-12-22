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

### [Acessar o Rastro → jaksonb.dev/rastro](https://jaksonb.dev/rastro)

[O que faz](#o-que-faz) · [Como funciona](#como-funciona) · [Validação](#validação) · [Como interpretar](#como-interpretar) · [Método completo](docs/METODO.md)

<br />

<a href="https://jaksonb.dev/rastro">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/inicio-escuro.png">
  <img src="docs/img/inicio-claro.png" alt="Página inicial do Rastro, com a busca por medicamento e as maiores desproporções" width="100%">
</picture>
</a>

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

Um clique abre o relatório com a tabela 2×2, as três medidas, cada critério calculado com os números do par, a gravidade e os casos por ano. Dá para salvar em PDF, em formato A4.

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

<div align="center">

**Um exemplo real: semaglutida e pancreatite**

| | Com pancreatite | Sem pancreatite |
|---|---:|---:|
| **Com semaglutida** | **72** | 2.544 |
| **Outros fármacos** | 418 | 360.786 |

Se não houvesse relação, seriam esperados cerca de 3,5 casos. Foram 72.

</div>

| Medida | Pergunta que responde | Vira sinal quando | Neste par |
|---|---|---|---:|
| **PRR** | O evento é proporcionalmente mais comum com este fármaco? | PRR ≥ 2, χ² ≥ 4 e 3 casos ou mais | 23,78 ✓ |
| **ROR** | A chance do evento é maior com este fármaco? | limite inferior do IC 95% > 1 | 24,43 (≥ 18,97) ✓ |
| **IC** | O evento continua acima do esperado no limite inferior do modelo estatístico? | IC025 > 0 | 4,17 (IC025 3,78) ✓ |

Três de três: **concordância 3/3**. Os três métodos analisam os mesmos dados, então não são três provas independentes. As fórmulas, os critérios e as referências estão em [docs/METODO.md](docs/METODO.md).

## Validação

| O que foi verificado | Resultado |
|---|---|
| **Sinais conhecidos** | 9 de 9 associações já descritas em bula ou na literatura aparecem com concordância 3/3, como varfarina e hemorragia, e clozapina e neutropenia |
| **Contagens** | refeitas de forma independente a partir dos arquivos originais da Anvisa, fármaco por fármaco |
| **Codificação** | 132 correções de marcas registradas com outro fármaco, todas publicadas na página [Método](https://jaksonb.dev/rastro/#/metodo) |
| **Painel da Anvisa** | 3.605 princípios ativos comparados, como registrados e antes dos agrupamentos: 90,57% com número idêntico, 97,84% com diferença de até 1% ou 2 notificações e divergência absoluta ponderada de 0,65% |
| **Testes** | fórmulas, leitura, agrupamento e dados publicados têm testes automáticos |

O Rastro conta notificações e reúne os nomes do mesmo fármaco. O painel da Anvisa conta casos únicos e lista cada princípio como foi registrado, por isso os totais podem diferir. Conferimos os 340 princípios com número diferente, notificação por notificação: em 326, a diferença vem inteiramente de casos com mais de uma notificação. A comparação completa está em [docs/METODO.md](docs/METODO.md#conferência-com-o-painel-da-anvisa).

## Como interpretar

- **Sinal não é risco.** Sem saber quantas pessoas usaram cada medicamento, os números não medem incidência nem comparam qual é mais seguro.
- **Nem toda reação é notificada.** Medicamentos novos ou em evidência tendem a ser mais notificados.
- **Um caso pode ter mais de uma notificação.** O arquivo aberto não traz a identificação mundial usada para juntá-las.

As limitações completas estão em [docs/METODO.md](docs/METODO.md#limitações).

## Créditos e licença

- **Dados:** [Notificações em Farmacovigilância](https://dados.gov.br/dados/conjuntos-dados/notificacoes-em-farmacovigilancia), VigiMed/Anvisa, publicados no Portal Brasileiro de Dados Abertos com licença Creative Commons Attribution. O Rastro agrupa nomes, corrige codificações e calcula as medidas a partir deles.
- **Reações:** termos do MedDRA®, como constam nos dados da Anvisa. MedDRA® é a terminologia médica internacional desenvolvida no âmbito do ICH, que detém o registro da marca.
- **Medicamentos:** codificados pela Anvisa com o WHODrug, do Uppsala Monitoring Centre.
- **Código:** [licença MIT](LICENSE). Ela vale para o código do projeto e não cobre os dados nem as terminologias. Para gerar os dados do zero, veja [Reproduzir](docs/METODO.md#reproduzir).

<div align="center">

## Autor

Feito por **Jakson Barros Bonfim** · [LinkedIn](https://www.linkedin.com/in/jaksonb/) · [GitHub](https://github.com/jboonfim)

<sub>Projeto independente e gratuito, sem vínculo com a Anvisa, o ICH ou o Uppsala Monitoring Centre.</sub>

</div>
