import flet as ft
import sqlite3
from datetime import datetime, timedelta
from PIL import Image, ImageDraw, ImageFont, ImageOps
import os
import tempfile
import math
import openpyxl

# --- CAMINHO SEGURO PARA O BANCO DE DADOS NO ANDROID ---
DIRETORIO_DADOS = os.getenv("FLET_APP_STORAGE_DATA") or os.path.dirname(os.path.abspath(__file__))
os.makedirs(DIRETORIO_DADOS, exist_ok=True)
DB_PATH = os.path.join(DIRETORIO_DADOS, "eventos_ala_v4.db")

PALETA_CORES_DISPONIVEIS = {
    "Azul Marinho": "#1E3A8A",
    "Cinza Ardósia": "#334155",
    "Rosa Escuro": "#9D174D",
    "Verde Petróleo": "#0F766E",
    "Roxo": "#7E22CE",
    "Azul Celeste": "#0284C7",
    "Verde Oliva": "#4D7C0F",
    "Laranja Queimado": "#C2410C",
    "Âmbar": "#D97706",
    "Índigo": "#4338CA",
    "Vermelho": "#B91C1C",
    "Verde Esmeralda": "#047857",
}

def hex_para_rgb(cor_hex):
    cor_hex = cor_hex.lstrip("#")
    return tuple(int(cor_hex[i:i+2], 16) for i in (0, 2, 4))

TEMAS_CARD = {
    "Azul Institucional": {"bg": (241, 245, 249), "header": (30, 58, 138), "accent": (59, 130, 246), "card": (255, 255, 255), "texto": (15, 23, 42)},
    "Noite Dourada": {"bg": (24, 24, 27), "header": (161, 98, 7), "accent": (234, 179, 8), "card": (39, 39, 42), "texto": (244, 244, 245)},
    "Verde Esmeralda": {"bg": (236, 253, 245), "header": (6, 95, 70), "accent": (16, 185, 129), "card": (255, 255, 255), "texto": (6, 78, 59)},
    "Roxo Juventude": {"bg": (245, 243, 255), "header": (88, 28, 135), "accent": (168, 85, 247), "card": (255, 255, 255), "texto": (46, 16, 101)},
}

ARTE_CAPA_OPCOES = [
    "Geométrico Moderno",
    "Silhueta de Capela / Pináculo",
    "Silhueta de Templo",
    "Ondas de Luz",
]

DIAS_SEMANA_PT = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]

# --- BANCO DE DADOS (TEMAS DINÂMICOS + EVENTOS + RECORRÊNCIAS) ---
def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS organizacoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT UNIQUE NOT NULL,
            sigla TEXT NOT NULL,
            cor_hex TEXT NOT NULL,
            emoji TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS eventos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            titulo TEXT NOT NULL,
            organizacao TEXT NOT NULL,
            data TEXT NOT NULL,
            horario TEXT NOT NULL,
            local TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS recorrencias (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            titulo TEXT NOT NULL,
            organizacao TEXT NOT NULL,
            horario TEXT NOT NULL,
            local TEXT,
            domingos_mes TEXT NOT NULL
        )
    """)

    cursor.execute("SELECT COUNT(*) FROM organizacoes")
    if cursor.fetchone()[0] == 0:
        iniciais = [
            ("Reunião Sacramental / Ala", "SACRAMENTAL / ALA", "#1E3A8A", "🏛️"),
            ("Conselho da Ala", "CONSELHO", "#334155", "📋"),
            ("Sociedade de Socorro", "SOC. SOCORRO", "#9D174D", "🌸"),
            ("Quórum de Élderes", "ÉLDERES", "#0F766E", "🛡️"),
            ("Atividade dos Jovens", "JOVENS", "#7E22CE", "🔥"),
            ("Seminário", "SEMINÁRIO", "#0284C7", "📖"),
            ("Autossuficiência", "AUTOSSUFICIÊNCIA", "#4D7C0F", "🌱"),
            ("Reunião Familiar da Ala", "REUNIÃO FAMILIAR", "#C2410C", "🏡"),
            ("Primária", "PRIMÁRIA", "#D97706", "☀️"),
            ("Templo e História da Família", "TEMPLO", "#4338CA", "⛪"),
        ]
        cursor.executemany(
            "INSERT OR IGNORE INTO organizacoes (nome, sigla, cor_hex, emoji) VALUES (?, ?, ?, ?)",
            iniciais
        )

    cursor.execute("SELECT COUNT(*) FROM recorrencias")
    if cursor.fetchone()[0] == 0:
        cursor.executemany(
            "INSERT INTO recorrencias (titulo, organizacao, horario, local, domingos_mes) VALUES (?, ?, ?, ?, ?)",
            [
                ("Reunião Sacramental", "Reunião Sacramental / Ala", "08:30", "Salão Sacramental", "1,2,3,4,5"),
                ("Reunião de Conselho", "Conselho da Ala", "10:40 às 11:40", "Sala do Bispado / Conselho", "2,4,5"),
            ]
        )

    conn.commit()
    conn.close()

def carregar_organizacoes():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT id, nome, sigla, cor_hex, emoji FROM organizacoes ORDER BY nome ASC")
    rows = cursor.fetchall()
    conn.close()
    orgs = {}
    for org_id, nome, sigla, cor_hex, emoji in rows:
        orgs[nome] = {
            "id": org_id,
            "sigla": sigla,
            "cor_hex": cor_hex,
            "cor_rgb": hex_para_rgb(cor_hex),
            "emoji": emoji,
        }
    return orgs

def adicionar_organizacao_db(nome, sigla, cor_hex, emoji):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    sigla_final = (sigla.strip() or nome.strip()[:16]).upper()
    emoji_final = emoji.strip() or "📌"
    cursor.execute(
        "INSERT OR IGNORE INTO organizacoes (nome, sigla, cor_hex, emoji) VALUES (?, ?, ?, ?)",
        (nome.strip(), sigla_final, cor_hex, emoji_final)
    )
    conn.commit()
    conn.close()

def deletar_organizacao_db(org_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM organizacoes WHERE id = ?", (org_id,))
    conn.commit()
    conn.close()

def adicionar_evento_db(titulo, org, data, horario, local):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO eventos (titulo, organizacao, data, horario, local) VALUES (?, ?, ?, ?, ?)",
        (titulo, org, data, horario, local)
    )
    conn.commit()
    conn.close()

def adicionar_recorrencia_db(titulo, org, horario, local, domingos_str):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO recorrencias (titulo, organizacao, horario, local, domingos_mes) VALUES (?, ?, ?, ?, ?)",
        (titulo, org, horario, local, domingos_str)
    )
    conn.commit()
    conn.close()

def deletar_evento_db(evento_id, eh_recorrente=False):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    if eh_recorrente:
        cursor.execute("DELETE FROM recorrencias WHERE id = ?", (evento_id,))
    else:
        cursor.execute("DELETE FROM eventos WHERE id = ?", (evento_id,))
    conn.commit()
    conn.close()

# --- EXCEL: IMPORTAR, MODELO E EXPORTAR ---
def importar_planilha_excel(caminho_arquivo):
    wb = openpyxl.load_workbook(caminho_arquivo, data_only=True)
    ws = wb.active
    inseridos = 0
    erros = 0
    orgs_existentes = carregar_organizacoes()
    cores_lista = list(PALETA_CORES_DISPONIVEIS.values())

    for row in ws.iter_rows(min_row=2, values_only=True):
        if not row or not row[0]:
            continue
        try:
            titulo = str(row[0]).strip()
            org = str(row[1]).strip() if len(row) > 1 and row[1] else "Geral"
            tipo = str(row[2]).strip().lower() if len(row) > 2 and row[2] else "unico"
            data_ou_dom = row[3] if len(row) > 3 else ""
            horario = str(row[4]).strip() if len(row) > 4 and row[4] else "A definir"
            local = str(row[5]).strip() if len(row) > 5 and row[5] else ""

            if org not in orgs_existentes:
                cor_auto = cores_lista[len(orgs_existentes) % len(cores_lista)]
                adicionar_organizacao_db(org, org[:14], cor_auto, "📌")
                orgs_existentes = carregar_organizacoes()

            if "recorrente" in tipo or "dom" in tipo:
                dom_str = str(data_ou_dom).replace(" ", "").replace(";", ",")
                if not dom_str:
                    dom_str = "1,2,3,4,5"
                adicionar_recorrencia_db(titulo, org, horario, local, dom_str)
                inseridos += 1
            else:
                if isinstance(data_ou_dom, datetime):
                    dt_str = data_ou_dom.strftime("%d/%m/%Y")
                else:
                    dt_str = str(data_ou_dom).strip()
                    datetime.strptime(dt_str, "%d/%m/%Y")
                adicionar_evento_db(titulo, org, dt_str, horario, local)
                inseridos += 1
        except Exception:
            erros += 1

    return inseridos, erros

def gerar_modelo_excel():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Agenda"
    ws.append(["Titulo", "Organizacao", "Tipo", "Data_ou_Domingos", "Horario", "Local"])
    ws.append(["Reunião Sacramental", "Reunião Sacramental / Ala", "recorrente", "1,2,3,4,5", "08:30", "Salão Sacramental"])
    ws.append(["Noite de Talentos", "Atividade dos Jovens", "unico", "28/12/2026", "19:30", "Salão Cultural"])
    ws.append(["Aula de Finanças", "Autossuficiência", "recorrente", "1,3", "18:00", "Sala 3"])
    caminho = os.path.join(tempfile.gettempdir(), "modelo_agenda_ala.xlsx")
    wb.save(caminho)
    return caminho

def exportar_agenda_excel():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("SELECT titulo, organizacao, data, horario, local FROM eventos ORDER BY data ASC")
    unicos = cursor.fetchall()

    cursor.execute("SELECT titulo, organizacao, domingos_mes, horario, local FROM recorrencias ORDER BY organizacao ASC")
    regras = cursor.fetchall()
    conn.close()

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Agenda"
    ws.append(["Titulo", "Organizacao", "Tipo", "Data_ou_Domingos", "Horario", "Local"])

    for tit, org, dt, hr, loc in unicos:
        ws.append([tit, org, "unico", dt, hr, loc or ""])

    for tit, org, dom_mes, hr, loc in regras:
        ws.append([tit, org, "recorrente", dom_mes, hr, loc or ""])

    data_hoje = datetime.now().strftime("%Y-%m-%d")
    caminho = os.path.join(tempfile.gettempdir(), f"agenda_ala_taruma_{data_hoje}.xlsx")
    wb.save(caminho)
    return caminho, len(unicos) + len(regras)

# --- RECORRÊNCIAS E CONSULTA ---
def obter_ordinal_domingo(data_obj):
    return (data_obj.day - 1) // 7 + 1

def buscar_eventos_combinados(dias=30, filtro_org="Todas"):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    hoje = datetime.now().date()
    limite = hoje + timedelta(days=dias)

    cursor.execute("SELECT id, titulo, organizacao, data, horario, local FROM eventos")
    unicos = cursor.fetchall()

    cursor.execute("SELECT id, titulo, organizacao, horario, local, domingos_mes FROM recorrencias")
    regras = cursor.fetchall()
    conn.close()

    lista_final = []

    for ev_id, tit, org, dt_str, hr, loc in unicos:
        try:
            data_ev = datetime.strptime(dt_str, "%d/%m/%Y").date()
            if hoje <= data_ev <= limite:
                if filtro_org == "Todas" or org == filtro_org:
                    lista_final.append((data_ev, hr, ev_id, tit, org, dt_str, loc, False))
        except ValueError:
            pass

    dia_atual = hoje
    while dia_atual <= limite:
        if dia_atual.weekday() == 6:  # Domingo
            num_domingo = str(obter_ordinal_domingo(dia_atual))
            for reg_id, tit, org, hr, loc, dom_mes in regras:
                if num_domingo in dom_mes.split(","):
                    if filtro_org == "Todas" or org == filtro_org:
                        dt_str = dia_atual.strftime("%d/%m/%Y")
                        lista_final.append((dia_atual, hr, reg_id, f"{tit} ({num_domingo}º Dom)", org, dt_str, loc, True))
        dia_atual += timedelta(days=1)

    lista_final.sort(key=lambda x: (x[0], x[1]))
    return lista_final

# --- DESENHO VETORIAL LEVE PARA O CABEÇALHO DO CARD ---
def desenhar_ilustracao_header(header_rgba, largura, altura_header, tema, estilo_arte):
    draw_h = ImageDraw.Draw(header_rgba, "RGBA")
    cor_luz = tema["accent"] + (65,)
    cor_brilho = (255, 255, 255, 35)

    if estilo_arte == "Silhueta de Capela / Pináculo":
        cx = largura - 150
        draw_h.rectangle([cx - 28, 120, cx + 28, altura_header], fill=cor_brilho)
        draw_h.rectangle([cx - 95, 175, cx + 95, altura_header], fill=cor_luz)
        draw_h.polygon([(cx - 105, 175), (cx, 130), (cx + 105, 175)], fill=cor_brilho)
        draw_h.polygon([(cx - 18, 120), (cx, 25), (cx + 18, 120)], fill=(255, 255, 255, 55))

    elif estilo_arte == "Silhueta de Templo":
        cx = largura - 160
        draw_h.rectangle([cx - 65, 130, cx + 65, altura_header], fill=cor_luz)
        draw_h.rectangle([cx - 16, 75, cx + 16, 130], fill=cor_brilho)
        draw_h.polygon([(cx - 16, 75), (cx, 25), (cx + 16, 75)], fill=(255, 255, 255, 60))
        draw_h.polygon([(cx - 55, 130), (cx - 43, 65), (cx - 31, 130)], fill=cor_brilho)
        draw_h.polygon([(cx + 31, 130), (cx + 43, 65), (cx + 55, 130)], fill=cor_brilho)

    elif estilo_arte == "Ondas de Luz":
        pontos = [(0, altura_header)]
        for x in range(0, largura + 20, 20):
            y_onda = int(170 + 35 * math.sin(x / 130.0))
            pontos.append((x, y_onda))
        pontos.append((largura, altura_header))
        draw_h.polygon(pontos, fill=cor_brilho)

    else:
        draw_h.ellipse([largura - 260, -80, largura + 60, 240], fill=cor_luz)
        draw_h.ellipse([largura - 180, 60, largura + 40, 280], fill=cor_brilho)

# --- GERADOR DE CARD VISUAL PARA WHATSAPP ---
def gerar_card_dinamico(dias, titulo_periodo, filtro_org, nome_tema, nome_ala, estilo_arte, caminho_capa=None):
    eventos = buscar_eventos_combinados(dias, filtro_org)
    orgs_db = carregar_organizacoes()
    tema = TEMAS_CARD[nome_tema]

    largura = 920
    altura_header = 260
    altura_footer = 80
    altura_item = 135
    altura = max(550, altura_header + (len(eventos) * altura_item) + altura_footer + 40)

    img = Image.new("RGB", (largura, altura), tema["bg"])
    draw = ImageDraw.Draw(img)

    def carregar_fonte(tamanho, negrito=False):
        caminhos = [
            f"/system/fonts/Roboto-{'Bold' if negrito else 'Regular'}.ttf",
            f"/system/fonts/NotoSans-{'Bold' if negrito else 'Regular'}.ttf",
            f"/system/fonts/DroidSans{'-Bold' if negrito else ''}.ttf"
        ]
        for c in caminhos:
            if os.path.exists(c):
                try:
                    return ImageFont.truetype(c, tamanho)
                except Exception:
                    pass
        return ImageFont.load_default()

    f_ala = carregar_fonte(24, True)
    f_titulo = carregar_fonte(44, True)
    f_sub = carregar_fonte(24, False)
    f_badge = carregar_fonte(17, True)
    f_ev_titulo = carregar_fonte(27, True)
    f_ev_det = carregar_fonte(21, False)

    header_img = Image.new("RGBA", (largura, altura_header), tema["header"] + (255,))
    if caminho_capa and os.path.exists(caminho_capa):
        try:
            foto = Image.open(caminho_capa).convert("RGBA")
            foto = ImageOps.fit(foto, (largura, altura_header), method=Image.Resampling.LANCZOS)
            overlay = Image.new("RGBA", (largura, altura_header), tema["header"] + (195,))
            header_img = Image.alpha_composite(foto, overlay)
        except Exception:
            desenhar_ilustracao_header(header_img, largura, altura_header, tema, estilo_arte)
    else:
        desenhar_ilustracao_header(header_img, largura, altura_header, tema, estilo_arte)

    img.paste(header_img.convert("RGB"), (0, 0))

    sub_org = filtro_org.upper() if filtro_org != "Todas" else "PROGRAMAÇÃO GERAL"
    draw.text((45, 40), f"{nome_ala.upper()} • {sub_org}", fill=(255, 255, 255), font=f_ala)
    draw.text((45, 85), "CALENDÁRIO DE EVENTOS", fill=(255, 255, 255), font=f_titulo)

    draw.rounded_rectangle([45, 155, 400, 200], radius=20, fill=(255, 255, 255))
    draw.text((68, 164), f"{titulo_periodo}", fill=tema["header"], font=f_sub)

    y = altura_header + 25
    if not eventos:
        draw.text((45, y + 40), "Nenhum evento programado para este período.", fill=tema["texto"], font=f_ev_det)
    else:
        for _, horario, _, titulo, org, data, local, _ in eventos:
            info_org = orgs_db.get(org, {"cor_rgb": (30, 58, 138), "sigla": org.upper()[:16]})
            cor_org = info_org["cor_rgb"]
            sigla_org = info_org["sigla"]

            draw.rounded_rectangle([40, y, largura - 40, y + 115], radius=16, fill=tema["card"])
            draw.rounded_rectangle([40, y, 215, y + 115], radius=16, fill=cor_org)
            dia_mes = data[:5]
            draw.text((75, y + 22), dia_mes, fill=(255, 255, 255), font=carregar_fonte(32, True))
            tam_hr = 18 if len(horario) > 6 else 22
            draw.text((55 if len(horario) > 6 else 82, y + 68), horario, fill=(245, 245, 245), font=carregar_fonte(tam_hr, False))

            largura_badge = len(sigla_org) * 12 + 30
            draw.rounded_rectangle([235, y + 15, 235 + largura_badge, y + 43], radius=8, fill=cor_org)
            draw.text((248, y + 19), sigla_org, fill=(255, 255, 255), font=f_badge)

            draw.text((235, y + 50), titulo[:40], fill=tema["texto"], font=f_ev_titulo)
            if local:
                draw.text((235, y + 83), f"Local: {local[:45]}", fill=(130, 140, 155), font=f_ev_det)

            y += altura_item

    draw.text((45, altura - 50), "Agenda Oficial da Ala • Compartilhe nos grupos", fill=(130, 140, 155), font=f_badge)

    pasta_segura = tempfile.gettempdir()
    caminho_saida = os.path.join(pasta_segura, "card_ala_dinamico.png")
    img.save(caminho_saida, format="PNG")
    return caminho_saida, eventos

# --- INTERFACE MOBILE (FLET 1.0+) ---
def main(page: ft.Page):
    init_db()
    page.title = "Agenda da Ala Tarumã"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.bgcolor = "#F1F5F9"
    page.padding = 0

    caminho_imagem_capa = {"path": None}
    ultimo_card_gerado = {"path": None, "texto": ""}

    def mostrar_aviso(texto):
        page.show_dialog(ft.SnackBar(ft.Text(texto)))

    # DatePicker
    txt_data_selecionada = ft.Text(datetime.now().strftime("%d/%m/%Y"), weight=ft.FontWeight.BOLD, size=16)
    def ao_escolher_data(e):
        if date_picker.value:
            txt_data_selecionada.value = date_picker.value.strftime("%d/%m/%Y")
            page.update()

    date_picker = ft.DatePicker(on_change=ao_escolher_data)
    page.overlay.append(date_picker)

    # FilePicker (Serviço no Flet 1.0+ — NÃO adicionar em page.overlay)
    file_picker = ft.FilePicker()
    txt_capa_status = ft.Text("Usando arte vetorial leve", size=12, color=ft.Colors.GREY_600)

    async def selecionar_foto_capa(e):
        arquivos = await file_picker.pick_files(allow_multiple=False, file_type=ft.FileType.IMAGE)
        if arquivos:
            caminho_imagem_capa["path"] = arquivos[0].path
            txt_capa_status.value = f"Foto: {arquivos[0].name}"
            txt_capa_status.color = ft.Colors.GREEN_700
            page.update()

    def limpar_foto_capa(e):
        caminho_imagem_capa["path"] = None
        txt_capa_status.value = "Usando arte vetorial leve"
        txt_capa_status.color = ft.Colors.GREY_600
        page.update()

    # Controles dinâmicos de temas/organizações
    filtro_lista_org = ft.Dropdown(
        label="Filtrar Tema / Organização",
        value="Todas",
        bgcolor=ft.Colors.WHITE,
        border_radius=12,
        on_select=lambda _: atualizar_lista()
    )
    inp_org = ft.Dropdown(
        label="Tema / Organização",
        bgcolor=ft.Colors.WHITE
    )
    dd_filtro_card = ft.Dropdown(
        label="Incluir eventos de:",
        value="Todas",
        bgcolor=ft.Colors.WHITE
    )
    lista_temas_col = ft.Column(spacing=8)

    def atualizar_dropdowns_orgs():
        orgs_db = carregar_organizacoes()
        nomes = list(orgs_db.keys())

        filtro_lista_org.options = [ft.dropdown.Option("Todas")] + [ft.dropdown.Option(n) for n in nomes]
        if filtro_lista_org.value not in ["Todas"] + nomes:
            filtro_lista_org.value = "Todas"

        inp_org.options = [ft.dropdown.Option(n) for n in nomes]
        if nomes and inp_org.value not in nomes:
            inp_org.value = nomes[0]

        dd_filtro_card.options = [ft.dropdown.Option("Todas")] + [ft.dropdown.Option(n) for n in nomes]
        if dd_filtro_card.value not in ["Todas"] + nomes:
            dd_filtro_card.value = "Todas"

        lista_temas_col.controls.clear()
        for nome, info in orgs_db.items():
            lista_temas_col.controls.append(
                ft.Container(
                    bgcolor=ft.Colors.WHITE,
                    border_radius=10,
                    padding=ft.Padding.symmetric(horizontal=12, vertical=8),
                    border=ft.Border.only(left=ft.BorderSide(5, info["cor_hex"])),
                    content=ft.Row([
                        ft.Text(f"{info['emoji']}  {nome}", expand=True, weight=ft.FontWeight.W_600, size=14),
                        ft.IconButton(
                            icon=ft.Icons.DELETE_OUTLINE,
                            icon_color=ft.Colors.RED_400,
                            tooltip="Remover tema",
                            on_click=lambda _, oid=info["id"]: remover_tema(oid)
                        )
                    ])
                )
            )
        page.update()

    def remover_tema(org_id):
        deletar_organizacao_db(org_id)
        atualizar_dropdowns_orgs()
        atualizar_lista()
        mostrar_aviso("Tema removido.")

    # --- ABA 1: LINHA DO TEMPO INTERATIVA ---
    lista_eventos_col = ft.Column(spacing=0, scroll=ft.ScrollMode.AUTO, expand=True)
    lbl_resumo_timeline = ft.Text("", size=12, color=ft.Colors.BLUE_GREY_600, weight=ft.FontWeight.W_500)

    def excluir_item(ev_id, eh_rec):
        deletar_evento_db(ev_id, eh_rec)
        atualizar_lista()
        mostrar_aviso("Regra recorrente removida." if eh_rec else "Evento removido.")

    def formatar_contagem_dias(data_ev):
        hoje = datetime.now().date()
        diff = (data_ev - hoje).days
        if diff == 0:
            return "HOJE", "#DC2626"
        elif diff == 1:
            return "AMANHÃ", "#D97706"
        elif diff <= 7:
            return f"EM {diff} DIAS", "#0284C7"
        else:
            return f"EM {diff} DIAS", "#64748B"

    def atualizar_lista():
        lista_eventos_col.controls.clear()
        orgs_db = carregar_organizacoes()
        eventos = buscar_eventos_combinados(60, filtro_lista_org.value)
        lbl_resumo_timeline.value = f"Exibindo {len(eventos)} atividades nos próximos 60 dias"

        if not eventos:
            lista_eventos_col.controls.append(
                ft.Container(
                    padding=30,
                    alignment=ft.Alignment(0, 0),
                    content=ft.Column([
                        ft.Icon(ft.Icons.EVENT_BUSY, size=48, color=ft.Colors.GREY_400),
                        ft.Text("Nenhuma atividade encontrada.", color=ft.Colors.GREY_600, size=15)
                    ], horizontal_alignment=ft.CrossAxisAlignment.CENTER)
                )
            )
            page.update()
            return

        for idx, (data_ev, hr, ev_id, tit, org, dt, loc, eh_rec) in enumerate(eventos):
            info_org = orgs_db.get(org, {"cor_hex": "#1E3A8A", "sigla": org.upper()[:16]})
            cor_hex = info_org["cor_hex"]
            sigla_org = info_org["sigla"]
            dia_semana = DIAS_SEMANA_PT[data_ev.weekday()]
            dia_mes = dt[:5]
            texto_contagem, cor_contagem = formatar_contagem_dias(data_ev)
            eh_ultimo = (idx == len(eventos) - 1)

            coluna_data = ft.Container(
                width=58,
                padding=ft.Padding.only(top=6),
                content=ft.Column([
                    ft.Text(dia_mes, size=14, weight=ft.FontWeight.BOLD, color="#0F172A"),
                    ft.Text(dia_semana.upper(), size=11, weight=ft.FontWeight.W_600, color="#64748B"),
                ], spacing=1, horizontal_alignment=ft.CrossAxisAlignment.END)
            )

            coluna_trilho = ft.Column([
                ft.Container(
                    width=16,
                    height=16,
                    margin=ft.Margin.only(top=8),
                    border_radius=8,
                    bgcolor=cor_hex,
                    border=ft.Border.all(3, ft.Colors.WHITE),
                    shadow=ft.BoxShadow(blur_radius=4, color=ft.Colors.BLACK_26)
                ),
                ft.Container(
                    width=2.5,
                    height=95 if not eh_ultimo else 20,
                    bgcolor="#CBD5E1" if not eh_ultimo else ft.Colors.TRANSPARENT,
                )
            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=0)

            card_evento = ft.Container(
                expand=True,
                margin=ft.Margin.only(bottom=12, left=6),
                bgcolor=ft.Colors.WHITE,
                border_radius=14,
                padding=12,
                shadow=ft.BoxShadow(blur_radius=8, color=ft.Colors.BLACK_12),
                border=ft.Border.only(left=ft.BorderSide(5, cor_hex)),
                content=ft.Row([
                    ft.Column([
                        ft.Row([
                            ft.Container(
                                content=ft.Text(sigla_org, size=10, color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD),
                                bgcolor=cor_hex,
                                padding=ft.Padding.symmetric(horizontal=8, vertical=2),
                                border_radius=6
                            ),
                            ft.Container(
                                content=ft.Text(texto_contagem, size=9, color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD),
                                bgcolor=cor_contagem,
                                padding=ft.Padding.symmetric(horizontal=6, vertical=2),
                                border_radius=6
                            ),
                            ft.Icon(ft.Icons.REPEAT, size=14, color="#64748B") if eh_rec else ft.Container()
                        ], spacing=6),
                        ft.Text(tit, size=15, weight=ft.FontWeight.BOLD, color="#0F172A"),
                        ft.Row([
                            ft.Icon(ft.Icons.ACCESS_TIME, size=14, color="#475569"),
                            ft.Text(hr, size=12, weight=ft.FontWeight.W_600, color="#334155"),
                            ft.Icon(ft.Icons.LOCATION_ON, size=14, color="#475569") if loc else ft.Container(),
                            ft.Text(loc, size=12, color="#475569", expand=True) if loc else ft.Container(),
                        ], spacing=4)
                    ], expand=True, spacing=5),
                    ft.IconButton(
                        icon=ft.Icons.DELETE_OUTLINE,
                        icon_color=ft.Colors.RED_400,
                        icon_size=20,
                        tooltip="Remover",
                        on_click=lambda _, id_del=ev_id, rec=eh_rec: excluir_item(id_del, rec)
                    )
                ], vertical_alignment=ft.CrossAxisAlignment.CENTER)
            )

            lista_eventos_col.controls.append(
                ft.Row([coluna_data, coluna_trilho, card_evento], vertical_alignment=ft.CrossAxisAlignment.START, spacing=6)
            )
        page.update()

    aba_agenda = ft.Container(
        padding=ft.Padding.only(left=14, right=14, top=12),
        expand=True,
        content=ft.Column([
            filtro_lista_org,
            lbl_resumo_timeline,
            lista_eventos_col
        ], spacing=8, expand=True)
    )

    # --- ABA 2: CADASTRAR NOVO / RECORRENTE ---
    inp_titulo = ft.TextField(label="Título do Evento", prefix_icon=ft.Icons.EVENT, bgcolor=ft.Colors.WHITE)
    inp_hora = ft.TextField(label="Horário", hint_text="Ex: 19:30 ou 10:40 às 11:40", prefix_icon=ft.Icons.ACCESS_TIME, bgcolor=ft.Colors.WHITE)
    inp_local = ft.TextField(label="Local", hint_text="Ex: Capela / Salão Cultural", prefix_icon=ft.Icons.LOCATION_ON, bgcolor=ft.Colors.WHITE)

    tipo_evento_radio = ft.RadioGroup(
        value="unico",
        content=ft.Row([
            ft.Radio(value="unico", label="Data Única"),
            ft.Radio(value="recorrente", label="Repetir aos Domingos"),
        ])
    )

    box_data_unica = ft.Row([
        ft.Button("Escolher Data", icon=ft.Icons.CALENDAR_MONTH, on_click=lambda _: page.show_dialog(date_picker)),
        txt_data_selecionada
    ], visible=True)

    chk_dom1 = ft.Checkbox(label="1º Dom", value=True)
    chk_dom2 = ft.Checkbox(label="2º Dom", value=True)
    chk_dom3 = ft.Checkbox(label="3º Dom", value=True)
    chk_dom4 = ft.Checkbox(label="4º Dom", value=True)
    chk_dom5 = ft.Checkbox(label="5º Dom", value=True)

    box_recorrencia = ft.Column([
        ft.Text("Selecione em quais domingos do mês ocorre:", size=13, weight=ft.FontWeight.BOLD),
        ft.Row([chk_dom1, chk_dom2, chk_dom3, chk_dom4, chk_dom5], wrap=True)
    ], visible=False)

    def alternar_tipo_evento(e):
        eh_rec = (tipo_evento_radio.value == "recorrente")
        box_data_unica.visible = not eh_rec
        box_recorrencia.visible = eh_rec
        page.update()

    tipo_evento_radio.on_change = alternar_tipo_evento

    def salvar_novo(e):
        if not inp_titulo.value or not inp_hora.value or not inp_org.value:
            mostrar_aviso("Preencha o título, tema e horário!")
            return

        if tipo_evento_radio.value == "unico":
            adicionar_evento_db(inp_titulo.value.strip(), inp_org.value, txt_data_selecionada.value, inp_hora.value.strip(), inp_local.value.strip())
        else:
            selecionados = []
            if chk_dom1.value: selecionados.append("1")
            if chk_dom2.value: selecionados.append("2")
            if chk_dom3.value: selecionados.append("3")
            if chk_dom4.value: selecionados.append("4")
            if chk_dom5.value: selecionados.append("5")
            if not selecionados:
                mostrar_aviso("Marque pelo menos um domingo do mês!")
                return
            adicionar_recorrencia_db(inp_titulo.value.strip(), inp_org.value, inp_hora.value.strip(), inp_local.value.strip(), ",".join(selecionados))

        inp_titulo.value = ""
        inp_local.value = ""
        atualizar_lista()
        mudar_aba(0)
        mostrar_aviso("Salvo com sucesso na agenda!")

    aba_novo = ft.Container(
        padding=20,
        expand=True,
        content=ft.Column([
            ft.Text("Novo Evento ou Reunião", size=20, weight=ft.FontWeight.BOLD),
            inp_titulo,
            inp_org,
            tipo_evento_radio,
            box_data_unica,
            box_recorrencia,
            inp_hora,
            inp_local,
            ft.Container(height=10),
            ft.Button(
                "Salvar na Agenda",
                icon=ft.Icons.CHECK_CIRCLE,
                bgcolor=ft.Colors.BLUE_900,
                color=ft.Colors.WHITE,
                height=50,
                width=400,
                on_click=salvar_novo
            )
        ], spacing=12, scroll=ft.ScrollMode.AUTO)
    )

    # --- ABA 3: TEMAS & IMPORTAR/EXPORTAR EXCEL ---
    inp_tema_nome = ft.TextField(label="Nome do novo Tema / Agenda", hint_text="Ex: Escola Dominical", bgcolor=ft.Colors.WHITE)
    inp_tema_sigla = ft.TextField(label="Sigla curta (para o card)", hint_text="Ex: ESC. DOM.", bgcolor=ft.Colors.WHITE)
    inp_tema_emoji = ft.TextField(label="Emoji", value="📌", width=100, bgcolor=ft.Colors.WHITE)
    dd_tema_cor = ft.Dropdown(
        label="Cor",
        options=[ft.dropdown.Option(key=v, text=k) for k, v in PALETA_CORES_DISPONIVEIS.items()],
        value="#1E3A8A",
        expand=True,
        bgcolor=ft.Colors.WHITE
    )
    lbl_import_status = ft.Text("", size=13, color=ft.Colors.BLUE_900, weight=ft.FontWeight.BOLD)

    def criar_novo_tema(e):
        if not inp_tema_nome.value:
            mostrar_aviso("Digite o nome do tema!")
            return
        adicionar_organizacao_db(inp_tema_nome.value, inp_tema_sigla.value or "", dd_tema_cor.value, inp_tema_emoji.value)
        inp_tema_nome.value = ""
        inp_tema_sigla.value = ""
        atualizar_dropdowns_orgs()
        mostrar_aviso("Novo tema adicionado! Já está disponível em 'Novo' e no filtro.")

    async def importar_excel_clique(e):
        arquivos = await file_picker.pick_files(allow_multiple=False, allowed_extensions=["xlsx"])
        if arquivos:
            try:
                qtd, errs = importar_planilha_excel(arquivos[0].path)
                atualizar_dropdowns_orgs()
                atualizar_lista()
                lbl_import_status.value = f"✅ {qtd} eventos importados ({errs} ignorados)."
                page.update()
            except Exception as ex:
                lbl_import_status.value = f"Erro ao ler planilha: {ex}"
                page.update()

    async def exportar_excel_clique(e):
        try:
            caminho, total = exportar_agenda_excel()
            lbl_import_status.value = f"📤 Planilha gerada com {total} registros!"
            page.update()
            await ft.Share().share_files(
                files=[ft.ShareFile(path=caminho)],
                text=f"Agenda completa da Ala Tarumã ({total} eventos/regras)."
            )
        except Exception as ex:
            lbl_import_status.value = f"Erro ao exportar: {ex}"
            page.update()

    async def compartilhar_modelo_excel(e):
        caminho = gerar_modelo_excel()
        await ft.Share().share_files(
            files=[ft.ShareFile(path=caminho)],
            text="Modelo de planilha Excel para importar na Agenda da Ala Tarumã."
        )

    aba_temas_excel = ft.Container(
        padding=16,
        expand=True,
        content=ft.Column([
            ft.Text("Planilha Excel (.xlsx)", size=18, weight=ft.FontWeight.BOLD),
            ft.Text("Colunas: Titulo | Organizacao | Tipo (unico/recorrente) | Data_ou_Domingos | Horario | Local", size=12, color=ft.Colors.GREY_700),
            ft.Row([
                ft.Button("Importar Excel (.xlsx)", icon=ft.Icons.UPLOAD_FILE, bgcolor=ft.Colors.GREEN_700, color=ft.Colors.WHITE, on_click=importar_excel_clique),
                ft.Button("Exportar Agenda (.xlsx)", icon=ft.Icons.SAVE_ALT, bgcolor=ft.Colors.BLUE_800, color=ft.Colors.WHITE, on_click=exportar_excel_clique),
                ft.OutlinedButton("Baixar/Enviar Modelo", icon=ft.Icons.DOWNLOAD, on_click=compartilhar_modelo_excel),
            ], wrap=True),
            lbl_import_status,
            ft.Divider(height=20),
            ft.Text("Gerenciar Temas / Agendas", size=18, weight=ft.FontWeight.BOLD),
            inp_tema_nome,
            inp_tema_sigla,
            ft.Row([inp_tema_emoji, dd_tema_cor]),
            ft.Button("Adicionar Tema", icon=ft.Icons.ADD, bgcolor=ft.Colors.BLUE_900, color=ft.Colors.WHITE, on_click=criar_novo_tema),
            ft.Container(height=6),
            lista_temas_col
        ], spacing=10, scroll=ft.ScrollMode.AUTO)
    )

    # --- ABA 4: GERAR E COMPARTILHAR CARD ---
    inp_nome_ala = ft.TextField(label="Nome da Ala / Estaca", value="Ala Tarumã", bgcolor=ft.Colors.WHITE)
    dd_tema_card = ft.Dropdown(
        label="Paleta de Cores do Card",
        options=[ft.dropdown.Option(t) for t in TEMAS_CARD.keys()],
        value="Azul Institucional",
        bgcolor=ft.Colors.WHITE
    )
    dd_arte_card = ft.Dropdown(
        label="Ilustração do Topo (Leve)",
        options=[ft.dropdown.Option(a) for a in ARTE_CAPA_OPCOES],
        value="Silhueta de Capela / Pináculo",
        bgcolor=ft.Colors.WHITE
    )
    img_preview = ft.Image(src="", visible=False, width=360, border_radius=12)
    lbl_feedback_card = ft.Text("", size=13, color=ft.Colors.GREEN_800, weight=ft.FontWeight.BOLD)

    async def compartilhar_agora(e):
        if ultimo_card_gerado["path"] and os.path.exists(ultimo_card_gerado["path"]):
            await ft.Share().share_files(
                files=[ft.ShareFile(path=ultimo_card_gerado["path"])],
                text=ultimo_card_gerado["texto"]
            )

    btn_compartilhar_nativo = ft.Button(
        "Compartilhar Card no WhatsApp",
        icon=ft.Icons.SHARE,
        bgcolor=ft.Colors.GREEN_700,
        color=ft.Colors.WHITE,
        height=48,
        width=360,
        visible=False,
        on_click=compartilhar_agora
    )

    async def executar_geracao_card(dias, titulo_p):
        orgs_db = carregar_organizacoes()
        caminho, evs = gerar_card_dinamico(
            dias, titulo_p, dd_filtro_card.value, dd_tema_card.value,
            inp_nome_ala.value, dd_arte_card.value, caminho_imagem_capa["path"]
        )

        texto_wpp = (
            f"⛪ *{inp_nome_ala.value.upper()} — {titulo_p.upper()}* ⛪\n"
            f"_Confira nossa programação e participe conosco:_\n\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
        )

        if not evs:
            texto_wpp += "📭 _Nenhum evento programado para este período._\n\n"
        else:
            for data_ev, hr, _, tit, org, dt, loc, _ in evs:
                dia_sem = DIAS_SEMANA_PT[data_ev.weekday()]
                icone_org = orgs_db.get(org, {"emoji": "📌"})["emoji"]
                texto_wpp += f"🗓️ *{dt} ({dia_sem})* • ⏰ *{hr}*\n"
                texto_wpp += f"{icone_org} _{org}_\n"
                texto_wpp += f"✨ *{tit}*\n"
                if loc:
                    texto_wpp += f"📍 Local: {loc}\n"
                texto_wpp += "\n"

        texto_wpp += (
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"🤝 _Compartilhe nos grupos da ala e convide sua família!_"
        )

        ultimo_card_gerado["path"] = caminho
        ultimo_card_gerado["texto"] = texto_wpp
        await ft.Clipboard().set(texto_wpp)

        img_preview.src = caminho
        img_preview.visible = True
        btn_compartilhar_nativo.visible = True
        lbl_feedback_card.value = "Card e texto com emojis prontos! Toque no botão verde abaixo."
        page.update()

    aba_card = ft.Container(
        padding=16,
        expand=True,
        content=ft.Column([
            ft.Text("Estúdio de Card WhatsApp", size=20, weight=ft.FontWeight.BOLD),
            inp_nome_ala,
            dd_filtro_card,
            dd_tema_card,
            dd_arte_card,
            ft.Row([
                ft.OutlinedButton("Foto da Galeria (Opcional)", icon=ft.Icons.IMAGE, on_click=selecionar_foto_capa),
                ft.IconButton(icon=ft.Icons.CLEAR, tooltip="Voltar para arte leve", on_click=limpar_foto_capa),
                txt_capa_status
            ], wrap=True),
            ft.Text("1. Escolha o período para gerar:", weight=ft.FontWeight.BOLD),
            ft.Row([
                ft.Button("Semana (7d)", bgcolor=ft.Colors.BLUE_800, color=ft.Colors.WHITE, on_click=lambda _: page.run_task(executar_geracao_card, 7, "Próximos 7 Dias")),
                ft.Button("Quinzena (15d)", bgcolor=ft.Colors.TEAL_700, color=ft.Colors.WHITE, on_click=lambda _: page.run_task(executar_geracao_card, 15, "Próximos 15 Dias")),
                ft.Button("Mês (30d)", bgcolor=ft.Colors.INDIGO_800, color=ft.Colors.WHITE, on_click=lambda _: page.run_task(executar_geracao_card, 30, "Próximos 30 Dias")),
            ], wrap=True),
            lbl_feedback_card,
            btn_compartilhar_nativo,
            img_preview
        ], spacing=12, scroll=ft.ScrollMode.AUTO)
    )

    # Navegação Inferior Nativa (4 abas)
    area_conteudo = ft.Container(content=aba_agenda, expand=True)

    def mudar_aba(indice):
        nav_bar.selected_index = indice
        if indice == 0:
            area_conteudo.content = aba_agenda
        elif indice == 1:
            area_conteudo.content = aba_novo
        elif indice == 2:
            area_conteudo.content = aba_temas_excel
        else:
            area_conteudo.content = aba_card
        page.update()

    nav_bar = ft.NavigationBar(
        selected_index=0,
        bgcolor=ft.Colors.WHITE,
        on_change=lambda e: mudar_aba(e.control.selected_index),
        destinations=[
            ft.NavigationBarDestination(icon=ft.Icons.TIMELINE, label="Agenda"),
            ft.NavigationBarDestination(icon=ft.Icons.ADD_CIRCLE_OUTLINE, label="Novo"),
            ft.NavigationBarDestination(icon=ft.Icons.TABLE_VIEW, label="Excel/Temas"),
            ft.NavigationBarDestination(icon=ft.Icons.SHARE, label="Card"),
        ]
    )
    page.navigation_bar = nav_bar

    page.add(
        ft.Container(
            bgcolor="#0F172A",
            padding=ft.Padding.only(left=20, top=18, bottom=14, right=20),
            content=ft.Row([
                ft.Container(
                    bgcolor="#1E3A8A",
                    padding=8,
                    border_radius=10,
                    content=ft.Icon(ft.Icons.EVENT_AVAILABLE, color=ft.Colors.WHITE, size=24)
                ),
                ft.Column([
                    ft.Text("Agenda da Ala Tarumã", color=ft.Colors.WHITE, size=20, weight=ft.FontWeight.BOLD),
                    ft.Text("Linha do tempo, Excel & cards", color="#94A3B8", size=12)
                ], spacing=1)
            ], spacing=12)
        ),
        area_conteudo
    )

    atualizar_dropdowns_orgs()
    atualizar_lista()

ft.run(main)
