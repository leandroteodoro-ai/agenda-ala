import flet as ft
import sqlite3
from datetime import datetime, timedelta
from PIL import Image, ImageDraw, ImageFont, ImageOps
import os
import tempfile

# --- CAMINHO SEGURO PARA O BANCO DE DADOS NO ANDROID ---
DIRETORIO_DADOS = os.path.expanduser("~")
DB_PATH = os.path.join(DIRETORIO_DADOS, "eventos_ala_v3.db")

# --- CORES E METADADOS DAS ORGANIZAÇÕES ---
ORGANIZACOES = {
    "Reunião Sacramental / Ala": {"cor_hex": "#1E3A8A", "cor_rgb": (30, 58, 138), "sigla": "SACRAMENTAL / ALA"},
    "Conselho da Ala": {"cor_hex": "#334155", "cor_rgb": (51, 65, 85), "sigla": "CONSELHO"},
    "Sociedade de Socorro": {"cor_hex": "#9D174D", "cor_rgb": (157, 23, 77), "sigla": "SOC. SOCORRO"},
    "Quórum de Élderes": {"cor_hex": "#0F766E", "cor_rgb": (15, 118, 110), "sigla": "ÉLDERES"},
    "Atividade dos Jovens": {"cor_hex": "#7E22CE", "cor_rgb": (126, 34, 206), "sigla": "JOVENS"},
    "Seminário": {"cor_hex": "#0284C7", "cor_rgb": (2, 132, 199), "sigla": "SEMINÁRIO"},
    "Autossuficiência": {"cor_hex": "#4D7C0F", "cor_rgb": (77, 124, 15), "sigla": "AUTOSSUFICIÊNCIA"},
    "Reunião Familiar da Ala": {"cor_hex": "#C2410C", "cor_rgb": (194, 65, 12), "sigla": "REUNIÃO FAMILIAR"},
    "Primária": {"cor_hex": "#D97706", "cor_rgb": (217, 119, 6), "sigla": "PRIMÁRIA"},
    "Templo e História da Família": {"cor_hex": "#4338CA", "cor_rgb": (67, 56, 202), "sigla": "TEMPLO"},
}

TEMAS_CARD = {
    "Azul Institucional": {"bg": (241, 245, 249), "header": (30, 58, 138), "card": (255, 255, 255), "texto": (15, 23, 42)},
    "Noite Dourada": {"bg": (24, 24, 27), "header": (180, 130, 40), "card": (39, 39, 42), "texto": (244, 244, 245)},
    "Verde Esmeralda": {"bg": (236, 253, 245), "header": (6, 95, 70), "card": (255, 255, 255), "texto": (6, 78, 59)},
}

# --- BANCO DE DADOS E RECORRÊNCIAS ---
def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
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

# --- GERADOR DE CARD VISUAL PARA WHATSAPP ---
def gerar_card_dinamico(dias, titulo_periodo, filtro_org, nome_tema, nome_ala, caminho_capa=None):
    eventos = buscar_eventos_combinados(dias, filtro_org)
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

    # Cabeçalho com imagem opcional
    header_img = Image.new("RGBA", (largura, altura_header), tema["header"] + (255,))
    if caminho_capa and os.path.exists(caminho_capa):
        try:
            foto = Image.open(caminho_capa).convert("RGBA")
            foto = ImageOps.fit(foto, (largura, altura_header), method=Image.Resampling.LANCZOS)
            overlay = Image.new("RGBA", (largura, altura_header), tema["header"] + (195,))
            header_img = Image.alpha_composite(foto, overlay)
        except Exception:
            pass

    img.paste(header_img.convert("RGB"), (0, 0))
    
    sub_org = filtro_org.upper() if filtro_org != "Todas" else "PROGRAMAÇÃO GERAL"
    draw.text((45, 40), f"{nome_ala.upper()} • {sub_org}", fill=(255, 255, 255), font=f_ala)
    draw.text((45, 85), "CALENDÁRIO DE EVENTOS", fill=(255, 255, 255), font=f_titulo)
    
    draw.rounded_rectangle([45, 155, 400, 200], radius=20, fill=(255, 255, 255))
    draw.text((68, 164), f"📅 {titulo_periodo}", fill=tema["header"], font=f_sub)

    y = altura_header + 25
    if not eventos:
        draw.text((45, y + 40), "Nenhum evento programado para este período.", fill=tema["texto"], font=f_ev_det)
    else:
        for _, horario, _, titulo, org, data, local, _ in eventos:
            cor_org = ORGANIZACOES.get(org, {"cor_rgb": (30, 58, 138)})["cor_rgb"]
            sigla_org = ORGANIZACOES.get(org, {"sigla": org.upper()})["sigla"]
            
            draw.rounded_rectangle([40, y, largura - 40, y + 115], radius=16, fill=tema["card"])
            
            # Bloco lateral de Data e Horário
            draw.rounded_rectangle([40, y, 215, y + 115], radius=16, fill=cor_org)
            dia_mes = data[:5]
            draw.text((75, y + 22), dia_mes, fill=(255, 255, 255), font=carregar_fonte(32, True))
            tam_hr = 18 if len(horario) > 6 else 22
            draw.text((55 if len(horario) > 6 else 82, y + 68), horario, fill=(245, 245, 245), font=carregar_fonte(tam_hr, False))
            
            # Badge da Organização
            largura_badge = len(sigla_org) * 12 + 30
            draw.rounded_rectangle([235, y + 15, 235 + largura_badge, y + 43], radius=8, fill=cor_org)
            draw.text((248, y + 19), sigla_org, fill=(255, 255, 255), font=f_badge)
            
            # Título e Local
            draw.text((235, y + 50), titulo[:40], fill=tema["texto"], font=f_ev_titulo)
            if local:
                draw.text((235, y + 83), f"📍 {local[:45]}", fill=(130, 140, 155), font=f_ev_det)
            
            y += altura_item

    draw.text((45, altura - 50), "Agenda Oficial da Ala • Compartilhe nos grupos", fill=(130, 140, 155), font=f_badge)

    # Salva no diretório temporário seguro do Android
    pasta_segura = tempfile.gettempdir()
    caminho_saida = os.path.join(pasta_segura, "card_ala_dinamico.png")
    img.save(caminho_saida, format="PNG")
    return caminho_saida, eventos

# --- INTERFACE MOBILE ---
def main(page: ft.Page):
    init_db()
    page.title = "Agenda da Ala"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.padding = 0

    caminho_imagem_capa = {"path": None}
    ultimo_card_gerado = {"path": None, "texto": ""}

    # Serviço de Compartilhamento Nativo do Android
    share_service = ft.Share()
    page.overlay.append(share_service)

    # DatePicker
    txt_data_selecionada = ft.Text(datetime.now().strftime("%d/%m/%Y"), weight=ft.FontWeight.BOLD, size=16)
    def ao_escolher_data(e):
        if date_picker.value:
            txt_data_selecionada.value = date_picker.value.strftime("%d/%m/%Y")
            page.update()

    date_picker = ft.DatePicker(on_change=ao_escolher_data)
    page.overlay.append(date_picker)

    # FilePicker
    txt_capa_status = ft.Text("Nenhuma foto selecionada", size=12, color=ft.Colors.GREY_600)
    def ao_escolher_arquivo(e: ft.FilePickerResultEvent):
        if e.files:
            caminho_imagem_capa["path"] = e.files[0].path
            txt_capa_status.value = f"Capa: {e.files[0].name}"
            txt_capa_status.color = ft.Colors.GREEN_700
            page.update()

    file_picker = ft.FilePicker(on_result=ao_escolher_arquivo)
    page.overlay.append(file_picker)

    # --- ABA 1: AGENDA VISUAL ---
    lista_eventos_col = ft.Column(spacing=10, scroll=ft.ScrollMode.AUTO, expand=True)
    filtro_lista_org = ft.Dropdown(
        label="Filtrar Organização",
        options=[ft.dropdown.Option("Todas")] + [ft.dropdown.Option(o) for o in ORGANIZACOES.keys()],
        value="Todas",
        on_change=lambda _: atualizar_lista()
    )

    def excluir_item(ev_id, eh_rec):
        deletar_evento_db(ev_id, eh_rec)
        atualizar_lista()
        msg = "Regra recorrente removida." if eh_rec else "Evento removido."
        page.snack_bar = ft.SnackBar(ft.Text(msg))
        page.snack_bar.open = True
        page.update()

    def atualizar_lista():
        lista_eventos_col.controls.clear()
        eventos = buscar_eventos_combinados(45, filtro_lista_org.value)
        
        for _, hr, ev_id, tit, org, dt, loc, eh_rec in eventos:
            cor_hex = ORGANIZACOES.get(org, {"cor_hex": "#1E3A8A"})["cor_hex"]
            tag_rec = " 🔁" if eh_rec else ""
            
            card = ft.Container(
                bgcolor=ft.Colors.WHITE,
                border_radius=12,
                padding=12,
                shadow=ft.BoxShadow(blur_radius=5, color=ft.Colors.BLACK12),
                border=ft.border.only(left=ft.BorderSide(6, cor_hex)),
                content=ft.Row([
                    ft.Column([
                        ft.Row([
                            ft.Container(
                                content=ft.Text(org.upper(), size=10, color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD),
                                bgcolor=cor_hex, padding=ft.padding.symmetric(horizontal=8, vertical=2), border_radius=6
                            ),
                            ft.Text("Recorrente" if eh_rec else "", size=11, color=ft.Colors.BLUE_GREY_400, italic=True)
                        ]),
                        ft.Text(f"{tit}{tag_rec}", size=15, weight=ft.FontWeight.BOLD),
                        ft.Text(f"🗓️ {dt} • ⏰ {hr} {f'• 📍 {loc}' if loc else ''}", size=12, color=ft.Colors.GREY_700),
                    ], expand=True, spacing=4),
                    ft.IconButton(
                        icon=ft.Icons.DELETE_OUTLINE,
                        icon_color=ft.Colors.RED_400,
                        tooltip="Remover",
                        on_click=lambda _, id_del=ev_id, rec=eh_rec: excluir_item(id_del, rec)
                    )
                ])
            )
            lista_eventos_col.controls.append(card)
        page.update()

    aba_agenda = ft.Container(
        padding=16,
        content=ft.Column([
            filtro_lista_org,
            lista_eventos_col
        ], expand=True)
    )

    # --- ABA 2: CADASTRAR NOVO / RECORRENTE ---
    inp_titulo = ft.TextField(label="Título do Evento", prefix_icon=ft.Icons.EVENT)
    inp_org = ft.Dropdown(
        label="Organização / Categoria",
        options=[ft.dropdown.Option(o) for o in ORGANIZACOES.keys()],
        value="Reunião Sacramental / Ala"
    )
    inp_hora = ft.TextField(label="Horário", hint_text="Ex: 19:30 ou 10:40 às 11:40", prefix_icon=ft.Icons.ACCESS_TIME)
    inp_local = ft.TextField(label="Local", hint_text="Ex: Capela / Salão Cultural", prefix_icon=ft.Icons.LOCATION_ON)

    tipo_evento_radio = ft.RadioGroup(
        value="unico",
        content=ft.Row([
            ft.Radio(value="unico", label="Data Única"),
            ft.Radio(value="recorrente", label="Repetir aos Domingos"),
        ])
    )

    box_data_unica = ft.Row([
        ft.ElevatedButton("Escolher Data", icon=ft.Icons.CALENDAR_MONTH, on_click=lambda _: page.open(date_picker)),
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
        if not inp_titulo.value or not inp_hora.value:
            page.snack_bar = ft.SnackBar(ft.Text("Preencha o título e o horário!"))
            page.snack_bar.open = True
            page.update()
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
                page.snack_bar = ft.SnackBar(ft.Text("Marque pelo menos um domingo do mês!"))
                page.snack_bar.open = True
                page.update()
                return
                
            adicionar_recorrencia_db(inp_titulo.value.strip(), inp_org.value, inp_hora.value.strip(), inp_local.value.strip(), ",".join(selecionados))

        inp_titulo.value = ""
        inp_local.value = ""
        atualizar_lista()
        tabs.selected_index = 0
        page.snack_bar = ft.SnackBar(ft.Text("✅ Salvo com sucesso na agenda!"))
        page.snack_bar.open = True
        page.update()

    aba_novo = ft.Container(
        padding=20,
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
            ft.ElevatedButton(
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

    # --- ABA 3: GERAR E COMPARTILHAR CARD ---
    inp_nome_ala = ft.TextField(label="Nome da Ala / Estaca", value="Ala Curitiba Centro")
    dd_filtro_card = ft.Dropdown(
        label="Incluir eventos de:",
        options=[ft.dropdown.Option("Todas")] + [ft.dropdown.Option(o) for o in ORGANIZACOES.keys()],
        value="Todas"
    )
    dd_tema_card = ft.Dropdown(
        label="Tema Visual do Card",
        options=[ft.dropdown.Option(t) for t in TEMAS_CARD.keys()],
        value="Azul Institucional"
    )
    img_preview = ft.Image(visible=False, width=360, border_radius=12)
    lbl_feedback_card = ft.Text("", size=13, color=ft.Colors.GREEN_800, weight=ft.FontWeight.BOLD)

    def compartilhar_agora(e):
        if ultimo_card_gerado["path"] and os.path.exists(ultimo_card_gerado["path"]):
            share_service.share_files(
                files=[ultimo_card_gerado["path"]],
                text=ultimo_card_gerado["texto"]
            )

    btn_compartilhar_nativo = ft.ElevatedButton(
        "Compartilhar Card no WhatsApp",
        icon=ft.Icons.SHARE,
        bgcolor=ft.Colors.GREEN_700,
        color=ft.Colors.WHITE,
        height=48,
        width=360,
        visible=False,
        on_click=compartilhar_agora
    )

    def executar_geracao_card(dias, titulo_p):
        caminho, evs = gerar_card_dinamico(
            dias, titulo_p, dd_filtro_card.value, dd_tema_card.value,
            inp_nome_ala.value, caminho_imagem_capa["path"]
        )
        
        texto_wpp = f"*📅 {inp_nome_ala.value.upper()} - {titulo_p.upper()}*\n\n"
        for _, hr, _, tit, org, dt, loc, _ in evs:
            texto_wpp += f"🔹 *{dt} ({hr})* - _{org}_\n   *{tit}* {f'📍 {loc}' if loc else ''}\n\n"
        
        ultimo_card_gerado["path"] = caminho
        ultimo_card_gerado["texto"] = texto_wpp
        page.set_clipboard(texto_wpp)
        
        img_preview.src = f"{caminho}?t={datetime.now().timestamp()}"
        img_preview.visible = True
        btn_compartilhar_nativo.visible = True
        lbl_feedback_card.value = "✅ Card pronto! Clique no botão verde abaixo para enviar."
        page.update()

    aba_card = ft.Container(
        padding=16,
        content=ft.Column([
            ft.Text("Estúdio de Card WhatsApp", size=20, weight=ft.FontWeight.BOLD),
            inp_nome_ala,
            dd_filtro_card,
            dd_tema_card,
            ft.Row([
                ft.OutlinedButton(
                    "Foto de Capa (Opcional)",
                    icon=ft.Icons.IMAGE,
                    on_click=lambda _: file_picker.pick_files(allow_multiple=False, file_type=ft.FileType.IMAGE)
                ),
                txt_capa_status
            ], wrap=True),
            ft.Text("1. Escolha o período para gerar:", weight=ft.FontWeight.BOLD),
            ft.Row([
                ft.ElevatedButton("Semana (7d)", bgcolor=ft.Colors.BLUE_800, color=ft.Colors.WHITE, on_click=lambda _: executar_geracao_card(7, "Próximos 7 Dias")),
                ft.ElevatedButton("Quinzena (15d)", bgcolor=ft.Colors.TEAL_700, color=ft.Colors.WHITE, on_click=lambda _: executar_geracao_card(15, "Próximos 15 Dias")),
                ft.ElevatedButton("Mês (30d)", bgcolor=ft.Colors.INDIGO_800, color=ft.Colors.WHITE, on_click=lambda _: executar_geracao_card(30, "Próximos 30 Dias")),
            ], wrap=True),
            lbl_feedback_card,
            btn_compartilhar_nativo,
            img_preview
        ], spacing=12, scroll=ft.ScrollMode.AUTO)
    )

    tabs = ft.Tabs(
        selected_index=0,
        animation_duration=250,
        expand=True,
        tabs=[
            ft.Tab(text="Agenda", icon=ft.Icons.CALENDAR_TODAY, content=aba_agenda),
            ft.Tab(text="Novo", icon=ft.Icons.ADD_CIRCLE_OUTLINE, content=aba_novo),
            ft.Tab(text="Criar Card", icon=ft.Icons.SHARE, content=aba_card),
        ]
    )

    page.add(
        ft.Container(
            bgcolor=ft.Colors.BLUE_900,
            padding=ft.padding.only(left=20, top=15, bottom=10),
            content=ft.Row([
                ft.Icon(ft.Icons.EVENT_AVAILABLE, color=ft.Colors.WHITE, size=28),
                ft.Text("Agenda da Ala", color=ft.Colors.WHITE, size=22, weight=ft.FontWeight.BOLD)
            ])
        ),
        tabs
    )

    atualizar_lista()

ft.app(target=main)
