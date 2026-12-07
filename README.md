# Relatório de Custos da Cozinha ACSF

Script em Python para registrar despesas mensais de almoço, calcular o total geral e o valor rateado por pessoa, e gerar automaticamente relatórios nos formatos **TXT** e **PDF** (com formatação em reais `R$`).

## Funcionalidades

- **Entrada interativa no terminal** com validação de mês (`MM-AAAA`), valor monetário (aceitando vírgula ou ponto, como `40,20` ou `40.20`) e data (`DD/MM/AAAA`).
- **Cálculo financeiro preciso** utilizando `Decimal` e arredondamento `ROUND_HALF_UP` para duas casas decimais.
- **Rateio por pessoa** dividindo o total das despesas pela quantidade informada de pessoas que almoçaram.
- **Exportação dupla**:
  - Gera `relatorio_MM-AAAA.txt` com o resumo em texto simples.
  - Gera `relatorio_MM-AAAA.pdf` em formato A4 usando `reportlab`, com tabela estilizada, repetição de cabeçalho entre páginas e resumo final.

## Pré-requisitos

- **Python 3.10+** (devido às anotações de tipo como `list[tuple[...]]` e `|`).
- Biblioteca [`reportlab`](https://www.reportlab.com/).

## Instalação

1. Clone o repositório e acesse a pasta do projeto:

   ```bash
   git clone <url-do-seu-repositorio>
   cd <nome-da-pasta>
   ```

2. Instale a dependência necessária:

   ```bash
   pip install reportlab
   ```

## Como usar

Execute o script no terminal (assumindo que o arquivo se chame `relatorio_cozinha.py`):

```bash
python relatorio_cozinha.py
```

Durante a execução, o programa solicitará:

1. **Mês do relatório (`MM-AAAA`)**: pressione `Enter` para usar o mês atual sugerido.
2. **Despesas**: informe **Descrição**, **Valor** e **Data** de cada item. Deixe a **descrição em branco** e pressione `Enter` para encerrar o cadastro de despesas.
3. **Quantidade de pessoas**: informe um número inteiro maior que zero.

Ao final, o relatório será exibido no terminal e os arquivos `relatorio_MM-AAAA.txt` e `relatorio_MM-AAAA.pdf` serão salvos na mesma pasta do script.

## Estrutura do código

- `ler_mes()`, `ler_valor()`, `ler_data()`: funções de leitura e validação das entradas do usuário.
- `formatar_reais()`: formata valores `Decimal` no padrão brasileiro (`R$ 1.234,56`).
- `calcular_totais()`: soma as despesas e calcula o valor por pessoa.
- `gerar_relatorio()`: monta o texto do relatório para exibição e salvamento em `.txt`.
- `gerar_pdf()`: constrói o documento A4 em `.pdf` com tabelas e estilos do `reportlab`.
- `main()`: coordena o fluxo completo de execução.

## Observações

- Se nenhuma despesa for cadastrada antes de deixar a descrição em branco, o total será `R$ 0,00` (desde que a quantidade de pessoas seja maior que zero).
- Arquivos gerados como `relatorio_*.txt` e `relatorio_*.pdf` podem ser adicionados ao `.gitignore` caso você não queira versionar os relatórios mensais no GitHub.