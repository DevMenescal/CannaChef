from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


# Precisa ter duas casas decimais para representar corretamente os valores em reais.
CENTAVO = Decimal("0.01")


# Solicita e valida o mês que será usado no nome e no conteúdo do relatório.
def ler_mes() -> str:
    mes_atual = date.today().strftime("%m-%Y")
    while True:
        mes = input(f"Mês do relatório (MM-AAAA) [{mes_atual}]: ").strip()
        mes = mes or mes_atual
        try:
            datetime.strptime(mes, "%m-%Y")
            return mes
        except ValueError:
            print("Mês inválido. Use o formato MM-AAAA, por exemplo 2026-12.")


# Solicita e valida um valor monetário, aceitando vírgula ou ponto como separador decimal.
def ler_valor(mensagem: str) -> Decimal:
    while True:
        texto = input(mensagem).strip().replace("R$", "").replace(" ", "")
        if "," in texto:
            texto = texto.replace(".", "").replace(",", ".")
        try:
            valor = Decimal(texto)
            if valor < 0:
                raise ValueError
            return valor.quantize(CENTAVO, rounding=ROUND_HALF_UP)
        except (InvalidOperation, ValueError):
            print("Valor inválido. Digite um valor positivo, como 40,20.")


# Solicita e valida a data de realização de uma despesa.
def ler_data() -> date:
    while True:
        texto = input("Data da despesa (DD/MM/AAAA): ").strip()
        try:
            return datetime.strptime(texto, "%d/%m/%Y").date()
        except ValueError:
            print("Data inválida. Use o formato DD/MM/AAAA, por exemplo 11/12/2026.")


# Converte um valor Decimal para o formato visual usado em reais no Brasil.
def formatar_reais(valor: Decimal) -> str:
    formatado = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {formatado}"


# Soma todas as despesas e divide o total pelo número de pessoas.
def calcular_totais(despesas: list[tuple[str, date, Decimal]], pessoas: int) -> tuple[Decimal, Decimal]:
    total = sum((valor for _, _, valor in despesas), Decimal("0.00"))
    por_pessoa = (total / pessoas).quantize(CENTAVO, rounding=ROUND_HALF_UP)
    return total, por_pessoa


# Monta o conteúdo textual que será exibido no terminal e salvo no arquivo TXT.
def gerar_relatorio(mes: str, despesas: list[tuple[str, date, Decimal]], pessoas: int) -> str:
    total, por_pessoa = calcular_totais(despesas, pessoas)
    linhas = [
        f"RELATÓRIO DE CUSTOS DA COZINHA ACSF - {mes}",
        "=" * 36,
        "Despesas:",
    ]
    linhas.extend(
        f"- {data_despesa:%d/%m/%Y} | {descricao}: {formatar_reais(valor)}"
        for descricao, data_despesa, valor in despesas
    )
    linhas.extend(
        [
            "",
            f"Total geral: {formatar_reais(total)}",
            f"Pessoas que almoçaram: {pessoas}",
            f"Valor por pessoa: {formatar_reais(por_pessoa)}",
        ]
    )
    return "\n".join(linhas)


# Configura estilos, monta tabelas e cria o relatório em PDF com ReportLab.
def gerar_pdf(mes: str, despesas: list[tuple[str, date, Decimal]], pessoas: int, caminho: Path) -> None:
    # Obtém estilos padrão e cria estilos personalizados para título e cabeçalho.
    estilos = getSampleStyleSheet()
    estilo_titulo = ParagraphStyle(
        "TituloRelatorio",
        parent=estilos["Title"],
        alignment=TA_LEFT,
        fontSize=18,
        textColor=colors.HexColor("#263238"),
        spaceAfter=4 * mm,
    )
    estilo_texto = estilos["BodyText"]
    estilo_cabecalho = ParagraphStyle(
        "CabecalhoTabela",
        parent=estilo_texto,
        fontName="Helvetica-Bold",
        textColor=colors.white,
    )
    # Recalcula o resumo para garantir que o PDF use os mesmos totais do relatório TXT.
    total, por_pessoa = calcular_totais(despesas, pessoas)

    # Cria o cabeçalho e as linhas da tabela de despesas.
    dados = [[
        Paragraph("Data", estilo_cabecalho),
        Paragraph("Despesa", estilo_cabecalho),
        Paragraph("Valor", estilo_cabecalho),
    ]]
    dados.extend(
        [
            Paragraph(data_despesa.strftime("%d/%m/%Y"), estilo_texto),
            Paragraph(escape(descricao), estilo_texto),
            Paragraph(formatar_reais(valor), estilo_texto),
        ]
        for descricao, data_despesa, valor in despesas
    )
    # Define as larguras das colunas e faz o cabeçalho repetir em outras páginas.
    tabela_despesas = Table(dados, colWidths=[28 * mm, 97 * mm, 45 * mm], repeatRows=1)
    # Aplica cores, bordas, alinhamento e espaçamento à tabela de despesas.
    tabela_despesas.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#356859")),
                ("ALIGN", (2, 0), (2, -1), "RIGHT"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F3")]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D5DEDA")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    # Organiza o total geral, a quantidade de pessoas e o valor por pessoa.
    resumo = Table(
        [
            ["Total geral", formatar_reais(total)],
            ["Pessoas que almoçaram", str(pessoas)],
            ["Valor por pessoa", formatar_reais(por_pessoa)],
        ],
        colWidths=[125 * mm, 45 * mm],
    )
    resumo.setStyle(
        TableStyle(
            [
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTNAME", (0, 2), (-1, 2), "Helvetica-Bold"),
                ("TEXTCOLOR", (0, 2), (-1, 2), colors.HexColor("#356859")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LINEABOVE", (0, 0), (-1, 0), 0.8, colors.HexColor("#356859")),
            ]
        )
    )
    # Monta na ordem os elementos que serão desenhados na página do PDF.
    conteudo = [
        Paragraph("Relatório de custos da cozinha ACSF", estilo_titulo),
        Paragraph(f"Mês: {escape(mes)}", estilo_texto),
        Spacer(1, 6 * mm),
        tabela_despesas,
        Spacer(1, 5 * mm),
        resumo,
    ]
    # Cria o documento A4 e renderiza todos os elementos preparados anteriormente.
    SimpleDocTemplate(str(caminho), pagesize=A4, rightMargin=20 * mm, leftMargin=20 * mm).build(conteudo)


# Coordena a entrada de dados, os cálculos e a criação dos arquivos TXT e PDF.
def main() -> None:
    print("Cálculo mensal dos custos do almoço\n")
    # Solicita o mês e inicia uma lista vazia para armazenar as despesas.
    mes = ler_mes()
    despesas: list[tuple[str, date, Decimal]] = []

    # Repetidamente coleta descrição, valor e data até o usuário encerrar.
    print("\nInforme as despesas. Deixe a descrição vazia para terminar.")
    while True:
        descricao = input("Descrição da despesa: ").strip()
        if not descricao:
            break
        valor = ler_valor(f"Valor de '{descricao}': R$ ")
        data_despesa = ler_data()
        despesas.append((descricao, data_despesa, valor))

    # Solicita uma quantidade válida de pessoas maior que zero.
    while True:
        try:
            pessoas = int(input("Quantidade de pessoas que almoçaram: ").strip())
            if pessoas > 0:
                break
        except ValueError:
            pass
        print("Informe um número inteiro maior que zero.")

    # Gera o texto compartilhado pelos dois relatórios.
    relatorio = gerar_relatorio(mes, despesas, pessoas)
    caminho_txt = Path(f"relatorio_{mes}.txt")
    caminho_pdf = Path(f"relatorio_{mes}.pdf")
    # Grava o arquivo TXT e cria o arquivo PDF na mesma pasta do script.
    caminho_txt.write_text(relatorio + "\n", encoding="utf-8")
    gerar_pdf(mes, despesas, pessoas, caminho_pdf)
    print(f"\n{relatorio}")
    print(f"\nRelatório TXT salvo em: {caminho_txt.resolve()}")
    print(f"Relatório PDF salvo em: {caminho_pdf.resolve()}")


# Executa o programa principal somente quando este arquivo for iniciado diretamente.
if __name__ == "__main__":
    main()