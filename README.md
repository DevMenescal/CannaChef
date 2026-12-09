# Relatório de Custos da Cozinha ACSF

Script em Python para registrar despesas e quantidade de pessoas por dia, armazenar os lançamentos em um banco SQLite e gerar relatórios mensais em **TXT** e **PDF**.

## Funcionalidades

- **Interface gráfica Tkinter** para escolher o mês, registrar despesas e pessoas por dia, consultar o histórico e gerar relatórios.
- **Armazenamento persistente** no arquivo `custos_almoco.db`, criado ao lado do script. Os dados continuam disponíveis após fechar o programa.
- **Lançamento por dia**: cada data pode ter várias despesas e uma quantidade de pessoas que almoçaram naquele dia.
- **Atualização segura do dia**: ao lançar uma data existente, novas despesas são acrescentadas e a quantidade de pessoas daquele dia é atualizada, não somada novamente.
- **Cálculo financeiro preciso** utilizando `Decimal` e arredondamento `ROUND_HALF_UP` para duas casas decimais.
- **Rateio mensal por pessoa-almoço** dividindo o total de despesas pela soma das pessoas registradas em cada dia.
- **Exportação dupla**:
   - Gera `relatorio_MM-AAAA.txt` com presenças diárias, despesas e totais.
   - Gera `relatorio_MM-AAAA.pdf` em formato A4, com a logo ACSF, tabelas de presenças e despesas e resumo final.

## Pré-requisitos

- **Python 3.10+** (devido às anotações de tipo como `list[tuple[...]]` e `|`).
- Biblioteca [`reportlab`](https://www.reportlab.com/).

## Instalação

1. Clone o repositório e acesse a pasta do projeto:

   ```bash
   git clone <url-do-seu-repositorio>
   cd <nome-da-pasta>
   ```

2. Instale as dependências do projeto:

   ```bash
   python -m pip install -r requirements.txt
   ```

## Como usar

No Windows, clique duas vezes em `iniciar_custos.pyw` para abrir a interface sem uma janela de terminal. Também é possível iniciar pelo terminal:

```bash
python custos_mensais.py
```

Na janela do programa:

1. Informe o mês (`MM-AAAA`) e clique em **Abrir mês**.
2. No lançamento diário, informe a data e quantas pessoas almoçaram. Se não houver despesas naquele dia, clique em **Registrar somente pessoas**. Se houver despesas, adicione-as à lista e clique em **Salvar dia no banco**.
3. Use o histórico para consultar os dias e despesas registrados naquele mês.
4. Clique em **Gerar relatórios TXT e PDF** para criar os relatórios acumulados.

As datas dos lançamentos precisam pertencer ao mês selecionado. Para continuar em outro momento, execute o script novamente e abra o mesmo mês; os dados ficam no banco `custos_almoco.db` na pasta do programa.

## Estrutura do código

- `custos_mensais.py`: ponto de entrada pequeno que chama a interface gráfica.
- `interface_custos.py`: janela Tkinter, formulários, histórico e ações da aplicação.
- `custos_dados.py`: validações, banco SQLite, cálculos e geração dos relatórios TXT/PDF.
- `iniciar_custos.pyw`: inicializador do Windows sem janela de terminal.
- `ACSF Logo.png`: logo completa exibida no cabeçalho da janela.
- `acsf_icon.png`: recorte quadrado da marca usado como ícone da janela.
- `validar_mes()`, `converter_data()`, `converter_valor()`: validam as entradas da interface gráfica.
- `formatar_reais()`: formata valores `Decimal` no padrão brasileiro (`R$ 1.234,56`).
- `inicializar_banco()`, `salvar_dia()`, `carregar_dados_mes()`: funções de persistência no módulo de dados.
- `calcular_totais()`, `gerar_relatorio()`, `gerar_pdf()`: cálculos e relatórios mensais.
- `AplicacaoCustos`: coordena a interface, usando as funções do módulo de dados.

## Observações

- O rateio mensal considera cada presença diária como um almoço. Por exemplo, uma pessoa registrada em cinco dias conta como cinco pessoa-almoços.
- Arquivos gerados como `relatorio_*.txt` e `relatorio_*.pdf` podem ser adicionados ao `.gitignore` caso você não queira versionar os relatórios mensais no GitHub.