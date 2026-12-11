from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
import sqlite3
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image as PdfImage
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


CENTAVO = Decimal("0.01")
BANCO_DADOS = Path(__file__).with_name("custos_almoco.db")
LOGO_RELATORIO = Path(__file__).with_name("ACSF Logo.png")


# Valida o mês informado na interface gráfica.
def validar_mes(texto: str) -> str:
    mes = texto.strip()
    datetime.strptime(mes, "%m-%Y")
    return mes


# Converte um valor digitado na interface para Decimal no padrão brasileiro.
def converter_valor(texto: str) -> Decimal:
    texto = texto.strip().replace("R$", "").replace(" ", "")
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    valor = Decimal(texto)
    if valor < 0:
        raise ValueError("O valor não pode ser negativo.")
    return valor.quantize(CENTAVO, rounding=ROUND_HALF_UP)


def converter_quantidade(texto: str) -> int:
    texto_normalizado = texto.strip().replace(",", ".")
    try:
        quantidade = Decimal(texto_normalizado)
    except InvalidOperation as erro:
        raise ValueError("Informe uma quantidade inteira de pessoas.") from erro
    if not quantidade.is_finite() or quantidade != quantidade.to_integral_value():
        raise ValueError("Informe uma quantidade inteira de pessoas.")
    quantidade_inteira = int(quantidade)
    if quantidade_inteira <= 0:
        raise ValueError("A quantidade de pessoas precisa ser maior que zero.")
    return quantidade_inteira


# Converte e valida uma data, garantindo que pertença ao mês selecionado.
def converter_data(texto: str, mes: str) -> date:
    data_lancamento = datetime.strptime(texto.strip(), "%d/%m/%Y").date()
    if data_lancamento.strftime("%m-%Y") != mes:
        raise ValueError(f"A data precisa pertencer ao mês selecionado ({mes}).")
    return data_lancamento


# Converte um valor Decimal para o formato visual usado em reais no Brasil.
def formatar_reais(valor: Decimal) -> str:
    formatado = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {formatado}"


# Soma as despesas e calcula o custo médio por pessoa-almoço no mês.
def calcular_totais(
    despesas: list[tuple[str, date, Decimal]], total_pessoas_dia: int
) -> tuple[Decimal, Decimal | None]:
    total = sum((valor for _, _, valor in despesas), Decimal("0.00"))
    por_pessoa = (
        (total / total_pessoas_dia).quantize(CENTAVO, rounding=ROUND_HALF_UP)
        if total_pessoas_dia
        else None
    )
    return total, por_pessoa


# Cria as tabelas necessárias para guardar presenças diárias e despesas no SQLite.
def inicializar_banco(conexao: sqlite3.Connection) -> None:
    conexao.execute("PRAGMA foreign_keys = ON")
    definicao_dias = conexao.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'dias'"
    ).fetchone()
    if definicao_dias and "pessoas INTEGER NOT NULL" in definicao_dias[0]:
        conexao.execute("PRAGMA foreign_keys = OFF")
        with conexao:
            conexao.execute(
                """
                CREATE TABLE dias_nova (
                    data TEXT PRIMARY KEY,
                    pessoas INTEGER CHECK (pessoas IS NULL OR pessoas > 0)
                )
                """
            )
            conexao.execute(
                "INSERT INTO dias_nova (data, pessoas) SELECT data, pessoas FROM dias"
            )
            conexao.execute("DROP TABLE dias")
            conexao.execute("ALTER TABLE dias_nova RENAME TO dias")
        conexao.execute("PRAGMA foreign_keys = ON")
    conexao.executescript(
        """
        CREATE TABLE IF NOT EXISTS dias (
            data TEXT PRIMARY KEY,
            pessoas INTEGER CHECK (pessoas IS NULL OR pessoas > 0)
        );
        CREATE TABLE IF NOT EXISTS despesas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            data TEXT NOT NULL REFERENCES dias(data),
            descricao TEXT NOT NULL,
            valor_centavos INTEGER NOT NULL CHECK (valor_centavos >= 0)
        );
        """
    )
    conexao.commit()


# Registra ou atualiza a quantidade de pessoas do dia e acrescenta as novas despesas.
def salvar_dia(
    conexao: sqlite3.Connection,
    data_lancamento: date,
    pessoas: int | None,
    despesas: list[tuple[str, Decimal]],
) -> None:
    data_iso = data_lancamento.isoformat()
    with conexao:
        conexao.execute(
            """
            INSERT INTO dias (data, pessoas) VALUES (?, ?)
            ON CONFLICT(data) DO UPDATE SET pessoas = CASE
                WHEN excluded.pessoas IS NOT NULL THEN excluded.pessoas
                ELSE dias.pessoas
            END
            """,
            (data_iso, pessoas),
        )
        conexao.executemany(
            "INSERT INTO despesas (data, descricao, valor_centavos) VALUES (?, ?, ?)",
            [(data_iso, descricao, int(valor * 100)) for descricao, valor in despesas],
        )


# Lê do banco todas as presenças e despesas pertencentes ao mês solicitado.
def carregar_dados_mes(
    conexao: sqlite3.Connection, mes: str
) -> tuple[list[tuple[date, int]], list[tuple[str, date, Decimal]]]:
    mes_iso = datetime.strptime(mes, "%m-%Y").strftime("%Y-%m")
    dias = [
        (date.fromisoformat(data_iso), pessoas)
        for data_iso, pessoas in conexao.execute(
            """
            SELECT data, pessoas
            FROM dias
            WHERE substr(data, 1, 7) = ? AND pessoas IS NOT NULL
            ORDER BY data
            """,
            (mes_iso,),
        )
    ]
    despesas = [
        (descricao, date.fromisoformat(data_iso), Decimal(valor_centavos) / 100)
        for data_iso, descricao, valor_centavos in conexao.execute(
            """
            SELECT data, descricao, valor_centavos
            FROM despesas
            WHERE substr(data, 1, 7) = ?
            ORDER BY data, id
            """,
            (mes_iso,),
        )
    ]
    return dias, despesas


def carregar_dados_mes_com_ids(
    conexao: sqlite3.Connection, mes: str
) -> tuple[list[tuple[date, int]], list[tuple[int, str, date, Decimal]]]:
    dias, _ = carregar_dados_mes(conexao, mes)
    mes_iso = datetime.strptime(mes, "%m-%Y").strftime("%Y-%m")
    despesas_com_ids = [
        (
            identificador,
            descricao,
            date.fromisoformat(data_iso),
            Decimal(valor_centavos) / 100,
        )
        for identificador, descricao, data_iso, valor_centavos in conexao.execute(
            """
            SELECT id, descricao, data, valor_centavos
            FROM despesas
            WHERE substr(data, 1, 7) = ?
            ORDER BY data, id
            """,
            (mes_iso,),
        )
    ]
    return dias, despesas_com_ids


def excluir_pessoas_dia(conexao: sqlite3.Connection, data_lancamento: date) -> None:
    data_iso = data_lancamento.isoformat()
    with conexao:
        conexao.execute(
            "UPDATE dias SET pessoas = NULL WHERE data = ?",
            (data_iso,),
        )
        conexao.execute(
            """
            DELETE FROM dias
            WHERE data = ? AND NOT EXISTS (
                SELECT 1 FROM despesas WHERE despesas.data = dias.data
            )
            """,
            (data_iso,),
        )


def excluir_despesas(
    conexao: sqlite3.Connection, identificadores: list[int]
) -> None:
    with conexao:
        conexao.executemany(
            "DELETE FROM despesas WHERE id = ?",
            [(identificador,) for identificador in identificadores],
        )
        conexao.execute(
            """
            DELETE FROM dias
            WHERE pessoas IS NULL AND NOT EXISTS (
                SELECT 1 FROM despesas WHERE despesas.data = dias.data
            )
            """
        )


# Monta o conteúdo textual com presenças, despesas e totais mensais.
def gerar_relatorio(
    mes: str, dias: list[tuple[date, int]], despesas: list[tuple[str, date, Decimal]]
) -> str:
    total_pessoas_dia = sum(pessoas for _, pessoas in dias)
    total, por_pessoa = calcular_totais(despesas, total_pessoas_dia)
    largura_pessoas = max([7, *(len(str(pessoas)) for _, pessoas in dias)])
    largura_descricao = max([9, *(len(descricao) for descricao, _, _ in despesas)])
    valores_despesas = [formatar_reais(valor) for _, _, valor in despesas]
    largura_valor = max([5, *(len(valor) for valor in valores_despesas)])
    linhas = [
        f"RELATÓRIO DE CUSTOS DA COZINHA ACSF - {mes}",
        "=" * 36,
        "Almoços por dia:",
        f"{'Data':<10}  {'Pessoas':>{largura_pessoas}}",
    ]
    linhas.extend(
        f"{data_dia:%d/%m/%Y}  {pessoas:>{largura_pessoas}}"
        for data_dia, pessoas in dias
    )
    linhas.extend(
        [
            "",
            "Despesas:",
            f"{'Data':<10}  {'Descrição':<{largura_descricao}}  {'Valor':>{largura_valor}}",
        ]
    )
    linhas.extend(
        f"{data_despesa:%d/%m/%Y}  {descricao:<{largura_descricao}}  {valor_formatado:>{largura_valor}}"
        for (descricao, data_despesa, _), valor_formatado in zip(despesas, valores_despesas)
    )
    resumo = [
        ("Total geral:", formatar_reais(total)),
        ("Dias com almoço registrado:", str(len(dias))),
        ("Total de almoços (soma diária de pessoas):", str(total_pessoas_dia)),
        (
            "Custo por pessoa/almoço:",
            formatar_reais(por_pessoa) if por_pessoa is not None else "Não disponível",
        ),
    ]
    largura_resumo = max(len(rotulo) for rotulo, _ in resumo)
    largura_valor_resumo = max(len(valor) for _, valor in resumo)
    linhas.extend(["", *(f"{rotulo:<{largura_resumo}}  {valor:>{largura_valor_resumo}}" for rotulo, valor in resumo)])
    return "\n".join(linhas)


# Configura estilos, monta tabelas e cria o relatório em PDF com ReportLab.
def gerar_pdf(
    mes: str,
    dias: list[tuple[date, int]],
    despesas: list[tuple[str, date, Decimal]],
    caminho: Path,
) -> None:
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
    estilo_cabecalho_direita = ParagraphStyle(
        "CabecalhoTabelaDireita",
        parent=estilo_cabecalho,
        alignment=TA_RIGHT,
    )
    estilo_valor_direita = ParagraphStyle(
        "ValorTabelaDireita",
        parent=estilo_texto,
        alignment=TA_RIGHT,
    )
    total_pessoas_dia = sum(pessoas for _, pessoas in dias)
    total, por_pessoa = calcular_totais(despesas, total_pessoas_dia)

    dados_dias = [
        [
            Paragraph("Data", estilo_cabecalho),
            Paragraph("Pessoas", estilo_cabecalho_direita),
        ]
    ]
    dados_dias.extend(
        [
            Paragraph(data_dia.strftime("%d/%m/%Y"), estilo_texto),
            Paragraph(str(pessoas), estilo_valor_direita),
        ]
        for data_dia, pessoas in dias
    )
    tabela_dias = Table(dados_dias, colWidths=[110 * mm, 60 * mm], repeatRows=1)
    tabela_dias.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#356859")),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F3")]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D5DEDA")),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )

    dados_despesas = [[
        Paragraph("Data", estilo_cabecalho),
        Paragraph("Despesa", estilo_cabecalho),
        Paragraph("Valor", estilo_cabecalho_direita),
    ]]
    dados_despesas.extend(
        [
            Paragraph(data_despesa.strftime("%d/%m/%Y"), estilo_texto),
            Paragraph(escape(descricao), estilo_texto),
            Paragraph(formatar_reais(valor), estilo_valor_direita),
        ]
        for descricao, data_despesa, valor in despesas
    )
    tabela_despesas = Table(dados_despesas, colWidths=[28 * mm, 97 * mm, 45 * mm], repeatRows=1)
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

    resumo = Table(
        [
            ["Total geral", formatar_reais(total)],
            ["Dias com almoço registrado", str(len(dias))],
            ["Total de almoços (soma diária)", str(total_pessoas_dia)],
            [
                "Custo por pessoa/almoço",
                formatar_reais(por_pessoa) if por_pessoa is not None else "Não disponível",
            ],
        ],
        colWidths=[125 * mm, 45 * mm],
    )
    resumo.setStyle(
        TableStyle(
            [
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("TEXTCOLOR", (0, -1), (-1, -1), colors.HexColor("#356859")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LINEABOVE", (0, 0), (-1, 0), 0.8, colors.HexColor("#356859")),
            ]
        )
    )
    conteudo = [
        PdfImage(str(LOGO_RELATORIO), width=70 * mm, height=47.5 * mm),
        Spacer(1, 2 * mm),
        Paragraph("Relatório de custos da cozinha ACSF", estilo_titulo),
        Paragraph(f"Mês: {escape(mes)}", estilo_texto),
        Paragraph("Almoços por dia", estilo_titulo),
        tabela_dias,
        Spacer(1, 5 * mm),
        Paragraph("Despesas", estilo_titulo),
        tabela_despesas,
        Spacer(1, 5 * mm),
        resumo,
    ]
    SimpleDocTemplate(str(caminho), pagesize=A4, rightMargin=20 * mm, leftMargin=20 * mm).build(conteudo)