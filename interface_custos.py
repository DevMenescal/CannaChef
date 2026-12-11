from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
import sqlite3
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Literal

from custos_dados import (
    BANCO_DADOS,
    calcular_totais,
    carregar_dados_mes,
    carregar_dados_mes_com_ids,
    converter_data,
    converter_quantidade,
    converter_valor,
    excluir_despesas,
    excluir_pessoas_dia,
    formatar_reais,
    gerar_pdf,
    gerar_relatorio,
    inicializar_banco,
    salvar_dia,
    validar_mes,
)

LOGO_CAMINHO = Path(__file__).with_name("ACSF Logo.png")
ICONE_CAMINHO = Path(__file__).with_name("acsf_icon.png")


# Janela principal para cadastro diário, consulta mensal e geração de relatórios.
class AplicacaoCustos:
    def __init__(self, janela: tk.Tk) -> None:
        self.janela = janela
        self.janela.title("CannaChef - Custos da Alimentação | Cozinha ACSF")
        largura_tela = self.janela.winfo_screenwidth()
        altura_tela = self.janela.winfo_screenheight()
        largura_minima = min(760, largura_tela - 40)
        altura_minima = min(520, altura_tela - 80)
        largura_inicial = min(1080, max(largura_minima, largura_tela - 80))
        altura_inicial = min(800, max(altura_minima, altura_tela - 100))
        self.janela.minsize(largura_minima, altura_minima)
        self.janela.geometry(f"{largura_inicial}x{altura_inicial}")
        self.janela.configure(bg="#edf2ef")

        self.mes = date.today().strftime("%m-%Y")
        self.conexao = sqlite3.connect(BANCO_DADOS)
        inicializar_banco(self.conexao)
        self.despesas_pendentes: list[tuple[str, Decimal]] = []
        self.despesa_pendente_selecionada: str | None = None

        self._configurar_estilos()
        self.logo_original = tk.PhotoImage(file=str(LOGO_CAMINHO))
        self.logo_cabecalho = self.logo_original.subsample(5, 5)
        self.icone_janela = tk.PhotoImage(file=str(ICONE_CAMINHO))
        self.janela.iconphoto(True, self.icone_janela)
        self._criar_interface()
        self.atualizar_historico()
        self.janela.protocol("WM_DELETE_WINDOW", self.fechar)

    # Define a aparência básica dos controles nativos da janela.
    def _configurar_estilos(self) -> None:
        estilo = ttk.Style(self.janela)
        estilo.theme_use("clam")
        estilo.configure("TFrame", background="#edf2ef")
        estilo.configure("TLabelframe", background="#edf2ef", bordercolor="#cbd7d1")
        estilo.configure("TLabelframe.Label", background="#edf2ef", foreground="#263832")
        estilo.configure("TLabel", background="#edf2ef", foreground="#263832")
        estilo.configure("Titulo.TLabel", font=("Segoe UI", 19, "bold"), foreground="#263832")
        estilo.configure("Resumo.TLabel", font=("Segoe UI", 11, "bold"), foreground="#356859")
        estilo.configure("TButton", padding=(10, 7))
        estilo.configure("Destaque.TButton", background="#356859", foreground="#ffffff")
        estilo.map("Destaque.TButton", background=[("active", "#284f43")])
        estilo.configure("Treeview", rowheight=27, background="#ffffff", fieldbackground="#ffffff")
        estilo.configure("Treeview.Heading", background="#dce7e1", foreground="#263832")

    # Monta cabeçalho, formulário, tabelas de histórico e ações do mês.
    def _criar_interface(self) -> None:
        conteudo = ttk.Frame(self.janela, padding=10)
        conteudo.pack(fill="both", expand=True)
        conteudo.columnconfigure(0, weight=1)
        conteudo.rowconfigure(4, weight=1)

        topo = ttk.Frame(conteudo)
        topo.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        topo.columnconfigure(1, weight=1)
        marca = tk.Label(
            topo,
            image=self.logo_cabecalho,
            background="#ffffff",
            borderwidth=0,
        )
        marca.grid(row=0, column=0, rowspan=2, sticky="w", padx=(0, 10))
        ttk.Label(topo, text="Custos da Alimentação", style="Titulo.TLabel").grid(
            row=0, column=1, sticky="w"
        )
        ttk.Label(topo, text="Feito por Gustavo Menescal").grid(row=1, column=1, sticky="w")

        self.mes_var = tk.StringVar(value=self.mes)
        ttk.Label(topo, text="Mês (MM-AAAA)").grid(row=0, column=2, sticky="w", padx=(12, 6))
        ttk.Entry(topo, textvariable=self.mes_var, width=12).grid(row=0, column=3, padx=4)
        ttk.Button(topo, text="Abrir mês", command=self.abrir_mes).grid(row=0, column=4, padx=(4, 0))

        resumo = ttk.LabelFrame(conteudo, text="Resumo do mês", padding=8)
        resumo.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        for coluna in range(4):
            resumo.columnconfigure(coluna, weight=1)
            resumo.columnconfigure(coluna, minsize=150)
        self.total_var = tk.StringVar(value="R$ 0,00")
        self.dias_var = tk.StringVar(value="0")
        self.pessoas_var = tk.StringVar(value="0")
        self.media_var = tk.StringVar(value="Não disponível")
        for coluna, (rotulo, variavel) in enumerate(
            [
                ("Total de despesas", self.total_var),
                ("Dias registrados", self.dias_var),
                ("Total de almoços", self.pessoas_var),
                ("Custo por pessoa/almoço", self.media_var),
            ]
        ):
            ttk.Label(resumo, text=rotulo, anchor="center", justify="center").grid(
                row=0, column=coluna, sticky="ew", padx=8
            )
            ttk.Label(
                resumo,
                textvariable=variavel,
                style="Resumo.TLabel",
                anchor="center",
                justify="center",
            ).grid(
                row=1, column=coluna, sticky="ew", padx=8, pady=(4, 0)
            )

        formulario = ttk.LabelFrame(conteudo, text="Lançamento do dia", padding=8)
        formulario.grid(row=2, column=0, sticky="ew", pady=(0, 8))
        formulario.columnconfigure(1, weight=1)
        formulario.columnconfigure(3, weight=1)
        formulario.columnconfigure(4, weight=0)
        self.data_var = tk.StringVar(value=date.today().strftime("%d/%m/%Y"))
        self.quantidade_var = tk.StringVar()
        self.descricao_var = tk.StringVar()
        self.valor_var = tk.StringVar()

        ttk.Label(formulario, text="Data").grid(row=0, column=0, sticky="w", padx=(0, 6))
        ttk.Entry(formulario, textvariable=self.data_var, width=16).grid(
            row=0, column=1, sticky="ew", padx=(0, 16)
        )
        ttk.Label(formulario, text="Pessoas que almoçaram").grid(
            row=0, column=2, sticky="w", padx=(0, 6)
        )
        ttk.Entry(formulario, textvariable=self.quantidade_var, width=12, justify="right").grid(
            row=0, column=3, sticky="ew"
        )

        ttk.Label(formulario, text="Despesa").grid(row=1, column=0, sticky="w", pady=(6, 0), padx=(0, 6))
        ttk.Entry(formulario, textvariable=self.descricao_var).grid(
            row=1, column=1, sticky="ew", pady=(6, 0), padx=(0, 12)
        )
        ttk.Label(formulario, text="Valor (R$)").grid(row=1, column=2, sticky="w", pady=(6, 0), padx=(0, 6))
        ttk.Entry(formulario, textvariable=self.valor_var, width=12, justify="right").grid(
            row=1, column=3, sticky="ew", pady=(6, 0), padx=(0, 8)
        )

        ttk.Button(formulario, text="Adicionar", command=self.adicionar_despesa).grid(
            row=1, column=4, sticky="e", pady=(6, 0)
        )
        area_pendentes, self.tabela_pendentes = self._criar_tabela(
            formulario,
            ("descricao", "valor"),
            ("Despesa pendente", "Valor"),
            (340, 140),
            height=2,
            alinhamentos=("w", "e"),
        )
        self.area_pendentes = area_pendentes
        area_pendentes.grid(row=2, column=0, columnspan=5, sticky="ew", pady=(2, 4))
        area_pendentes.grid_remove()
        self.tabela_pendentes.bind(
            "<<TreeviewSelect>>", self._registrar_despesa_pendente_selecionada
        )
        botoes_formulario = ttk.Frame(formulario)
        botoes_formulario.grid(row=3, column=0, columnspan=5, sticky="ew", pady=(4, 0))
        ttk.Button(
            botoes_formulario,
            text="Remover selecionada",
            command=self.remover_despesa_pendente,
        ).pack(side="left")
        ttk.Button(
            botoes_formulario,
            text="Registrar somente pessoas",
            command=self.salvar_somente_pessoas,
        ).pack(side="right", padx=(0, 8))
        ttk.Button(
            botoes_formulario,
            text="Salvar dia no banco",
            style="Destaque.TButton",
            command=self.salvar_lancamento,
        ).pack(side="right")

        historico = ttk.Panedwindow(conteudo, orient=tk.HORIZONTAL)
        historico.grid(row=4, column=0, sticky="nsew", pady=(0, 8))
        dias_frame = ttk.LabelFrame(historico, text="Dias do mês", padding=8)
        despesas_frame = ttk.LabelFrame(historico, text="Despesas do mês", padding=8)
        historico.add(dias_frame, weight=1)
        historico.add(despesas_frame, weight=2)
        area_dias, self.tabela_dias = self._criar_tabela(
            dias_frame,
            ("data", "pessoas", "total"),
            ("Data", "Pessoas", "Total do dia"),
            (100, 80, 120),
            alinhamentos=("w", "e", "e"),
        )
        area_dias.pack(fill="both", expand=True)
        ttk.Button(
            dias_frame,
            text="Excluir pessoas selecionadas",
            command=self.excluir_pessoas_selecionadas,
        ).pack(anchor="e", pady=(6, 0))
        area_despesas, self.tabela_despesas = self._criar_tabela(
            despesas_frame,
            ("data", "descricao", "valor"),
            ("Data", "Despesa", "Valor"),
            (100, 250, 110),
            alinhamentos=("w", "w", "e"),
        )
        area_despesas.pack(fill="both", expand=True)
        ttk.Button(
            despesas_frame,
            text="Excluir despesas selecionadas",
            command=self.excluir_despesas_selecionadas,
        ).pack(anchor="e", pady=(6, 0))

        rodape = ttk.Frame(conteudo)
        rodape.grid(row=5, column=0, sticky="ew")
        self.status_var = tk.StringVar(value=f"Banco de dados: {BANCO_DADOS}")
        ttk.Label(rodape, textvariable=self.status_var).pack(side="left", fill="x", expand=True)
        ttk.Button(
            rodape,
            text="Gerar relatórios TXT e PDF",
            style="Destaque.TButton",
            command=self.gerar_relatorios,
        ).pack(side="right")

    # Cria uma tabela com cabeçalhos, larguras definidas e barra de rolagem.
    def _criar_tabela(
        self,
        pai: tk.Misc,
        colunas: tuple[str, ...],
        titulos: tuple[str, ...],
        larguras: tuple[int, ...],
        height: int = 5,
        alinhamentos: tuple[Literal["w", "e"], ...] | None = None,
    ) -> tuple[ttk.Frame, ttk.Treeview]:
        area = ttk.Frame(pai)
        tabela = ttk.Treeview(
            area,
            columns=colunas,
            show="headings",
            height=height,
            selectmode="extended",
        )
        for indice, (coluna, titulo, largura) in enumerate(zip(colunas, titulos, larguras)):
            alinhamento: Literal["w", "e"] = alinhamentos[indice] if alinhamentos else "w"
            tabela.heading(coluna, text=titulo, anchor=alinhamento)
            tabela.column(coluna, width=largura, anchor=alinhamento)
        rolagem = ttk.Scrollbar(area, orient="vertical", command=tabela.yview)
        tabela.configure(yscrollcommand=rolagem.set)
        tabela.grid(row=0, column=0, sticky="nsew")
        rolagem.grid(row=0, column=1, sticky="ns")
        area.rowconfigure(0, weight=1)
        area.columnconfigure(0, weight=1)
        return area, tabela

    # Confirma o mês, ajusta a data inicial do formulário e carrega os registros.
    def abrir_mes(self) -> None:
        try:
            novo_mes = validar_mes(self.mes_var.get())
        except ValueError:
            messagebox.showerror("Mês inválido", "Informe o mês no formato MM-AAAA.", parent=self.janela)
            return
        if self.despesas_pendentes and not messagebox.askyesno(
            "Despesas não salvas",
            "Trocar o mês descarta as despesas ainda não salvas. Continuar?",
            parent=self.janela,
        ):
            return
        self.mes = novo_mes
        self.despesas_pendentes.clear()
        self.atualizar_tabela_pendentes()
        primeiro_dia = datetime.strptime(self.mes, "%m-%Y").date().replace(day=1)
        self.data_var.set(primeiro_dia.strftime("%d/%m/%Y"))
        self.atualizar_historico()

    # Valida e inclui temporariamente uma despesa no lançamento do dia.
    def adicionar_despesa(self) -> None:
        descricao = self.descricao_var.get().strip()
        if not descricao:
            messagebox.showerror("Descrição necessária", "Informe a descrição da despesa.", parent=self.janela)
            return
        try:
            valor = converter_valor(self.valor_var.get())
        except (InvalidOperation, ValueError):
            messagebox.showerror("Valor inválido", "Informe um valor válido, como 45,90.", parent=self.janela)
            return
        self.despesas_pendentes.append((descricao, valor))
        self.descricao_var.set("")
        self.valor_var.set("")
        self.atualizar_tabela_pendentes()

    # Atualiza as linhas da lista temporária de despesas do dia.
    def atualizar_tabela_pendentes(self) -> None:
        self.tabela_pendentes.delete(*self.tabela_pendentes.get_children())
        self.despesa_pendente_selecionada = None
        if self.despesas_pendentes:
            self.area_pendentes.grid()
        else:
            self.area_pendentes.grid_remove()
        for indice, (descricao, valor) in enumerate(self.despesas_pendentes):
            self.tabela_pendentes.insert(
                "", "end", iid=str(indice), values=(descricao, formatar_reais(valor))
            )

    # Guarda a seleção antes que o clique no botão mova o foco para fora da tabela.
    def _registrar_despesa_pendente_selecionada(self, _evento: tk.Event) -> None:
        selecao = self.tabela_pendentes.selection()
        self.despesa_pendente_selecionada = selecao[0] if selecao else None

    # Remove da lista temporária as despesas selecionadas pelo usuário.
    def remover_despesa_pendente(self) -> None:
        selecionadas = self.tabela_pendentes.selection()
        if not selecionadas and self.despesa_pendente_selecionada is not None:
            selecionadas = (self.despesa_pendente_selecionada,)
        indices = sorted((int(item) for item in selecionadas), reverse=True)
        for indice in indices:
            if 0 <= indice < len(self.despesas_pendentes):
                del self.despesas_pendentes[indice]
        self.atualizar_tabela_pendentes()

    # Valida e salva presenças e despesas do dia selecionado no SQLite.
    def salvar_lancamento(self) -> None:
        try:
            data_lancamento = converter_data(self.data_var.get(), self.mes)
            pessoas = (
                converter_quantidade(self.quantidade_var.get())
                if self.quantidade_var.get().strip()
                else None
            )
            if pessoas is None and not self.despesas_pendentes:
                raise ValueError(
                    "Informe a quantidade de pessoas ou adicione uma despesa."
                )
        except ValueError as erro:
            messagebox.showerror("Dados inválidos", str(erro), parent=self.janela)
            return

        try:
            salvar_dia(self.conexao, data_lancamento, pessoas, self.despesas_pendentes)
        except sqlite3.Error as erro:
            messagebox.showerror("Erro ao salvar", str(erro), parent=self.janela)
            return

        self.despesas_pendentes.clear()
        self.quantidade_var.set("")
        self.atualizar_tabela_pendentes()
        self.atualizar_historico()
        self.status_var.set(f"Dados de {data_lancamento:%d/%m/%Y} salvos no banco de dados.")

    # Salva apenas a presença diária e mantém separadas as despesas pendentes.
    def salvar_somente_pessoas(self) -> None:
        if self.despesas_pendentes:
            messagebox.showwarning(
                "Despesas pendentes",
                "Salve ou remova as despesas pendentes antes de registrar somente as pessoas.",
                parent=self.janela,
            )
            return
        self.salvar_lancamento()

    # Atualiza as tabelas e os indicadores com os dados persistidos do mês.
    def atualizar_historico(self) -> None:
        dias, despesas_com_ids = carregar_dados_mes_com_ids(self.conexao, self.mes)
        despesas = [
            (descricao, data_despesa, valor)
            for _, descricao, data_despesa, valor in despesas_com_ids
        ]
        totais_por_dia: dict[date, Decimal] = defaultdict(lambda: Decimal("0.00"))
        for _, data_despesa, valor in despesas:
            totais_por_dia[data_despesa] += valor

        self.tabela_dias.delete(*self.tabela_dias.get_children())
        for data_dia, pessoas in dias:
            self.tabela_dias.insert(
                "",
                "end",
                values=(
                    data_dia.strftime("%d/%m/%Y"),
                    pessoas,
                    formatar_reais(totais_por_dia[data_dia]),
                ),
            )

        self.tabela_despesas.delete(*self.tabela_despesas.get_children())
        for identificador, descricao, data_despesa, valor in despesas_com_ids:
            self.tabela_despesas.insert(
                "",
                "end",
                iid=str(identificador),
                values=(data_despesa.strftime("%d/%m/%Y"), descricao, formatar_reais(valor)),
            )

        total_pessoas = sum(pessoas for _, pessoas in dias)
        total, media = calcular_totais(despesas, total_pessoas)
        self.total_var.set(formatar_reais(total))
        self.dias_var.set(str(len(dias)))
        self.pessoas_var.set(str(total_pessoas))
        self.media_var.set(formatar_reais(media) if media is not None else "Não disponível")

    # Remove somente a quantidade de pessoas do dia selecionado.
    def excluir_pessoas_selecionadas(self) -> None:
        selecionadas = self.tabela_dias.selection()
        if not selecionadas:
            messagebox.showwarning(
                "Seleção necessária",
                "Selecione um dia para excluir apenas as pessoas.",
                parent=self.janela,
            )
            return
        datas_selecionadas = [
            datetime.strptime(
                self.tabela_dias.item(identificador, "values")[0], "%d/%m/%Y"
            ).date()
            for identificador in selecionadas
        ]
        if not messagebox.askyesno(
            "Excluir pessoas",
            f"Excluir apenas as pessoas de {len(datas_selecionadas)} dia(s) selecionado(s)?",
            parent=self.janela,
        ):
            return
        try:
            for data_selecionada in datas_selecionadas:
                excluir_pessoas_dia(self.conexao, data_selecionada)
        except sqlite3.Error as erro:
            messagebox.showerror("Erro ao excluir", str(erro), parent=self.janela)
            return
        self.atualizar_historico()
        self.status_var.set("Pessoas selecionadas excluídas; despesas preservadas.")

    # Remove apenas as despesas selecionadas, mantendo os registros de pessoas.
    def excluir_despesas_selecionadas(self) -> None:
        selecionadas = self.tabela_despesas.selection()
        if not selecionadas:
            messagebox.showwarning(
                "Seleção necessária",
                "Selecione uma ou mais despesas para excluir.",
                parent=self.janela,
            )
            return
        if not messagebox.askyesno(
            "Excluir despesas",
            f"Excluir {len(selecionadas)} despesa(s) selecionada(s)?",
            parent=self.janela,
        ):
            return
        try:
            excluir_despesas(
                self.conexao,
                [int(identificador) for identificador in selecionadas],
            )
        except sqlite3.Error as erro:
            messagebox.showerror("Erro ao excluir", str(erro), parent=self.janela)
            return
        self.atualizar_historico()
        self.status_var.set("Despesas selecionadas excluídas; pessoas preservadas.")

    # Gera os arquivos TXT e PDF do mês selecionado e informa onde foram salvos.
    def gerar_relatorios(self) -> None:
        if self.despesas_pendentes:
            messagebox.showwarning(
                "Lançamento pendente",
                "Salve o dia antes de gerar os relatórios.",
                parent=self.janela,
            )
            return
        dias, despesas = carregar_dados_mes(self.conexao, self.mes)
        if not dias:
            messagebox.showinfo(
                "Sem lançamentos",
                f"Ainda não há dias registrados para {self.mes}.",
                parent=self.janela,
            )
            return

        pasta_padrao = Path(__file__).parent
        try:
            caminho_txt, caminho_pdf = self._salvar_relatorios_em(
                pasta_padrao, dias, despesas
            )
        except PermissionError as erro:
            pasta_escolhida = filedialog.askdirectory(
                title="Escolha onde salvar os relatórios",
                initialdir=str(Path.home()),
                parent=self.janela,
            )
            if not pasta_escolhida:
                self.status_var.set(f"Salvamento cancelado. Acesso negado em: {erro.filename or pasta_padrao}")
                return
            try:
                caminho_txt, caminho_pdf = self._salvar_relatorios_em(
                    Path(pasta_escolhida), dias, despesas
                )
            except (OSError, sqlite3.Error, ValueError) as erro_destino:
                messagebox.showerror(
                    "Erro ao salvar relatórios",
                    f"Não foi possível salvar na pasta escolhida:\n{erro_destino}",
                    parent=self.janela,
                )
                return
        except (OSError, sqlite3.Error, ValueError) as erro:
            messagebox.showerror("Erro ao gerar relatório", str(erro), parent=self.janela)
            return
        messagebox.showinfo(
            "Relatórios gerados",
            f"TXT: {caminho_txt}\nPDF: {caminho_pdf}",
            parent=self.janela,
        )

    # Salva o par de relatórios no diretório indicado.
    def _salvar_relatorios_em(
        self,
        pasta: Path,
        dias: list[tuple[date, int]],
        despesas: list[tuple[str, date, Decimal]],
    ) -> tuple[Path, Path]:
        caminho_txt = pasta / f"relatorio_{self.mes}.txt"
        caminho_pdf = pasta / f"relatorio_{self.mes}.pdf"
        relatorio = gerar_relatorio(self.mes, dias, despesas)
        caminho_txt.write_text(relatorio + "\n", encoding="utf-8")
        gerar_pdf(self.mes, dias, despesas, caminho_pdf)
        return caminho_txt, caminho_pdf

    # Fecha o banco e a janela ao encerrar o programa.
    def fechar(self) -> None:
        self.conexao.close()
        self.janela.destroy()


# Inicia a interface gráfica quando o módulo for executado diretamente.
def main() -> None:
    janela = tk.Tk()
    AplicacaoCustos(janela)
    janela.mainloop()