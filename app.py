import os
import time
import random
import smtplib
from email.message import EmailMessage
import io
import json
import base64
from datetime import date, datetime
import pandas as pd
import streamlit as st
from database import (
    init_db, init_auth_db, register_team_member, authenticate_user,
    seed_sample_data, get_all_deals, add_deal,
    update_deal, move_deal_stage, discard_deal, restore_deal, delete_deal,
    import_batch_leads, get_activities_for_deal, add_activity,
    update_activity, toggle_activity_status, delete_activity,
    user_email_exists, reset_user_password, list_users, get_internal_activities,
    STAGES, CANAIS_CONTATO
)

st.set_page_config(
    page_title="CRM Heliosfera",
    page_icon="☀️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

db_params = {
    "POSTGRES_DB": st.secrets["POSTGRES_DB"],
    "POSTGRES_USER": st.secrets["POSTGRES_USER"],
    "POSTGRES_PW": st.secrets["POSTGRES_PW"],
    "POSTGRES_HOST": st.secrets["POSTGRES_HOST"],
    "POSTGRES_PORT": int(st.secrets.get("POSTGRES_PORT", 5432))
}

TIPOS_ATIVIDADE = ["💬 WhatsApp", "📧 E-mail", "🌐 Linkedin", "📞 Ligação", "🤝 Reunião", "📄 Proposta"]
LOGO_PATH = os.path.join("assets", "logo_heliosfera.svg")

def render_heliosfera_logo(width: int = 165, centered: bool = False):
    """Renderiza a logo da Heliosfera (SVG/PNG/JPG) ou fallback visual se ausente."""
    align_style = "justify-content: center;" if centered else "justify-content: flex-start;"
    if os.path.exists(LOGO_PATH):
        with open(LOGO_PATH, "rb") as img_file:
            b64_img = base64.b64encode(img_file.read()).decode("utf-8")
        ext = LOGO_PATH.split(".")[-1].lower()
        mime = "image/svg+xml" if ext == "svg" else f"image/{ext}"
        st.markdown(
            f'<div style="display:flex; {align_style} align-items:center;">'
            f'<img src="data:{mime};base64,{b64_img}" style="max-height:52px; width:{width}px; object-fit:contain;" alt="Heliosfera Energias">'
            f'</div>',
            unsafe_allow_html=True
        )
    else:
        st.markdown(
            f'<div style="display:flex; {align_style} align-items:center; gap:9px;">'
            f'<div style="background: linear-gradient(135deg, #F59E0B 0%, #EA580C 100%); width:36px; height:36px; border-radius:8px; display:flex; align-items:center; justify-content:center; color:white; font-weight:900; font-size:18px;">☀</div>'
            f'<div style="line-height:1.1;">'
            f'<div style="font-size:16.5px; font-weight:900; letter-spacing:0.04em; color:#0F172A;">HELIOSFERA</div>'
            f'<div style="font-size:10.5px; font-weight:700; letter-spacing:0.14em; color:#D97706;">ENERGIAS</div>'
            f'</div></div>',
            unsafe_allow_html=True
        )

# --- CSS CUSTOMIZADO ---
st.markdown("""
<style>
    :root {
        color-scheme: light !important;
    }
    html, body, [class*="css"] {
        font-size: 16px !important;
    }
    header[data-testid="stHeader"] {
        background-color: transparent !important;
        height: 2.5rem !important;
    }
    .stApp {
        background-color: #E8ECF2 !important;
        color: #0F172A !important;
    }
    .block-container {
        padding-top: 3rem !important;
        padding-bottom: 1.5rem !important;
        padding-left: 1.5rem !important;
        padding-right: 1.5rem !important;
        max-width: 100% !important;
    }
    p, span, label, div, h1, h2, h3 {
        color: #0F172A;
    }
    div[data-baseweb="input"] > div,
    div[data-baseweb="select"] > div {
        background-color: #FFFFFF !important;
        border: 1.5px solid #94A3B8 !important;
        color: #0F172A !important;
        min-height: 40px !important;
    }
    input, textarea {
        color: #0F172A !important;
        font-size: 14.5px !important;
        font-weight: 500 !important;
    }
    div[data-testid="stHorizontalBlock"]:first-of-type div[data-testid="stButton"] button {
        height: 40px !important;
        min-height: 40px !important;
        font-size: 13.5px !important;
    }
    div[data-testid="stButton"] button[kind="primary"] {
        background-color: #16A34A !important;
        border: 1px solid #15803D !important;
        color: #FFFFFF !important;
        font-weight: 700 !important;
        border-radius: 5px;
    }
    div[data-testid="stButton"] button[kind="primary"] p {
        color: #FFFFFF !important;
    }
    div[data-testid="stButton"] button[kind="primary"]:hover {
        background-color: #15803D !important;
    }
    div[data-testid="stButton"] button[kind="secondary"] {
        background-color: #FFFFFF !important;
        border: 1px solid #94A3B8 !important;
        color: #0F172A !important;
        font-weight: 600 !important;
    }
    div[data-testid="stButton"] button[kind="secondary"]:hover {
        background-color: #F1F5F9 !important;
        border-color: #475569 !important;
    }

    /* Faixa de Fase Macro */
    .phase-banner {
        font-size: 12.5px;
        font-weight: 800;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        padding: 6px 10px;
        border-radius: 5px;
        margin-bottom: 4px;
        text-align: center;
    }
    .phase-prospeccao {
        background-color: #CBD5E1;
        color: #1E293B !important;
        border: 1px solid #94A3B8;
    }
    .phase-negociacao {
        background-color: #DBEAFE;
        color: #1E40AF !important;
        border: 1px solid #93C5FD;
    }

    /* Cabeçalho da Coluna Kanban */
    .stage-header {
        background-color: #DDE3EC;
        padding: 12px 14px;
        border-radius: 6px;
        border: 1px solid #B8C2D1;
        border-bottom: 3px solid #64748B;
        margin-bottom: 12px;
    }
    .stage-header-neg {
        background-color: #EFF6FF;
        border-color: #BFDBFE;
        border-bottom: 3px solid #2563EB;
    }
    .stage-title {
        font-size: 16px;
        font-weight: 800;
        color: #0F172A !important;
        margin: 0;
    }
    .stage-meta {
        font-size: 13.5px;
        font-weight: 600;
        color: #334155 !important;
        margin-top: 4px;
    }

    /* Card do Deal */
    .deal-card {
        background-color: #FFFFFF;
        border: 1.5px solid #CBD5E1;
        border-radius: 6px;
        padding: 12px 14px;
        margin-bottom: 6px;
        box-shadow: 0 2px 4px rgba(15, 23, 42, 0.07);
        transition: all 0.15s ease;
    }
    .deal-card:hover {
        border-color: #475569;
        box-shadow: 0 4px 10px rgba(15, 23, 42, 0.14);
    }
    .deal-header-row {
        display: flex;
        justify-content: space-between;
        align-items: flex-start;
    }
    .deal-title {
        font-size: 15px;
        font-weight: 800;
        color: #0F172A !important;
        line-height: 1.35;
    }
    .deal-org {
        font-size: 13.5px;
        font-weight: 600;
        color: #334155 !important;
        margin-top: 3px;
    }
    .deal-tags-row {
        display: flex;
        gap: 6px;
        flex-wrap: wrap;
        margin-top: 8px;
    }
    .canal-badge {
        font-size: 12px;
        font-weight: 700;
        padding: 3px 8px;
        border-radius: 4px;
    }
    .canal-wpp { background-color: #DCFCE7; color: #166534 !important; border: 1px solid #86EFAC; }
    .canal-email { background-color: #E0F2FE; color: #075985 !important; border: 1px solid #7DD3FC; }
    .canal-lp { background-color: #F3E8FF; color: #6B21A8 !important; border: 1px solid #D8B4FE; }
    .canal-none { background-color: #F1F5F9; color: #475569 !important; border: 1px solid #CBD5E1; }

    .deal-footer {
        display: flex;
        align-items: center;
        margin-top: 10px;
        padding-top: 8px;
        border-top: 1px solid #E2E8F0;
        font-size: 13.5px;
        color: #0F172A !important;
        font-weight: 700;
    }
    .deal-sector-tag {
        margin-left: auto;
        font-size: 12px;
        font-weight: 700;
        color: #1E293B !important;
        background-color: #E2E8F0;
        padding: 2px 8px;
        border-radius: 4px;
    }
    .badge-red { color: #DC2626 !important; font-size: 16px; font-weight: 900; }
    .badge-green { color: #16A34A !important; font-size: 16px; font-weight: 900; }
    .badge-yellow { color: #D97706 !important; font-size: 16px; font-weight: 900; }
    .badge-gray { color: #64748B !important; font-size: 16px; font-weight: 900; }

    /* Botões de ação dentro do Kanban */
    div[data-testid="stVerticalBlock"] div[data-testid="stHorizontalBlock"] div[data-testid="stButton"] button {
        font-size: 12.5px !important;
        padding: 3px 6px !important;
        min-height: 28px !important;
        height: 28px !important;
    }
    div[data-testid="stDialog"] div[role="dialog"] {
        background-color: #FFFFFF !important;
        color: #0F172A !important;
    }
    .activity-box {
        background-color: #F8FAFC;
        border: 1px solid #CBD5E1;
        border-radius: 6px;
        padding: 10px 14px;
        margin-bottom: 6px;
        font-size: 14px;
    }
</style>
""", unsafe_allow_html=True)

@st.cache_resource
def bootstrap_database(db_params):
    init_db(db_params)
    init_auth_db(db_params)
    seed_sample_data(db_params)
    return True

@st.cache_data(ttl=20)
def cached_deals(db_params, include_discarded: bool):
    return get_all_deals(db_params, include_discarded=include_discarded)

bootstrap_database(db_params)

if "show_internal_drawer" not in st.session_state:
    st.session_state["show_internal_drawer"] = False

# --- CONTROLE DE SESSÃO / LOGIN ---
if "authenticated" not in st.session_state:
    st.session_state["authenticated"] = False
    st.session_state["user"] = None

def send_auth_mail(email_reg: str, purpose: str = "cadastro"):
    email_clean = email_reg.strip().lower()
    auth_code = f"{random.randint(0, 999999):06d}"

    if not email_clean.endswith("@heliosfera-energias.com"):
        return False, "Informe um e-mail válido @heliosfera-energias.com."

    if purpose == "redefinicao":
        action_desc = "Recebemos uma solicitação para redefinir a senha da sua conta no CRM Heliosfera."
        assunto = "Redefinição de senha"
    else:
        action_desc = "Use o código abaixo para concluir o cadastro da sua conta no CRM Heliosfera."
        assunto = "Código de Autenticação CRM"

    msg = EmailMessage()
    msg["Subject"] = assunto
    msg["From"] = st.secrets["SMTP_USER"]
    msg["To"] = email_clean

    email_body = (
        f"Olá,\n\n"
        f"{action_desc}\n\n"
        f"Seu código de verificação é: {auth_code}\n\n"
        f"Este código é válido por 10 minutos. "
        f"Se você não solicitou esta ação, pode ignorar este e-mail com segurança.\n\n"
        f"Atenciosamente,\n"
        f"Equipe heliosfera energias\n"
    )

    msg.set_content(email_body)

    smtp_server = st.secrets["SMTP_SERVER"]
    port = int(st.secrets.get("SMTP_PORT", 465))
    sender_email = st.secrets["SMTP_USER"]
    app_password = st.secrets["EMAIL_PW"]

    try:
        with smtplib.SMTP_SSL(smtp_server, port, timeout=15) as server:
            server.login(sender_email, app_password)
            server.send_message(msg)
        return True, auth_code
    except Exception as e:
        return False, f"Falha ao enviar e-mail de autenticação: {e}"

def render_login_screen():
    st.markdown("<br><br>", unsafe_allow_html=True)
    _, col_center, _ = st.columns([1.2, 1.4, 1.2])

    with col_center:
        with st.container(border=True):
            render_heliosfera_logo(width=210, centered=True)
            st.markdown(
                "<p style='text-align:center; color:#475569; font-size:14px; margin-top:6px; margin-bottom:14px;'>"
                "CRM Comercial & Processamento de Leads</p>",
                unsafe_allow_html=True
            )

            tab_login, tab_register, tab_reset = st.tabs([
                "🔐 Entrar",
                "🆕 Primeiro Acesso",
                "🔑 Esqueci a Senha"
            ])

            with tab_login:
                with st.form("login_form"):
                    email_in = st.text_input("E-mail Corporativo", placeholder="seunome@heliosfera-energias.com")
                    pass_in = st.text_input("Senha", type="password")

                    if st.form_submit_button("Acessar CRM", type="primary", use_container_width=True):
                        ok, result = authenticate_user(db_params, email_in, pass_in)
                        if ok:
                            st.session_state["authenticated"] = True
                            st.session_state["user"] = result
                            st.rerun()
                        else:
                            st.error(result)

            with tab_register:
                st.caption("Acesso exclusivo para colaboradores **@heliosfera-energias.com**")

                email_reg = st.text_input(
                    "E-mail Corporativo *",
                    placeholder="nome@heliosfera-energias.com",
                    key="reg_email_input"
                )

                if st.button("📨 Enviar Código de Autenticação", use_container_width=True):
                    ok_send, code_or_err = send_auth_mail(email_reg, purpose="cadastro")
                    if ok_send:
                        st.session_state["auth_code_pending"] = code_or_err
                        st.session_state["auth_code_email"] = email_reg.strip().lower()
                        st.success(f"Código enviado para {email_reg.strip().lower()}.")
                    else:
                        st.error(code_or_err)

                with st.form("register_form"):
                    nome_reg = st.text_input("Seu Nome *", placeholder="Ex: Nicholas")
                    pass_reg = st.text_input("Crie uma Senha (mín. 6 caracteres) *", type="password")
                    code_in = st.text_input("Código de Autenticação (6 dígitos) *", placeholder="000000")

                    if st.form_submit_button("Criar Conta da Equipe", type="primary", use_container_width=True):
                        email_clean = email_reg.strip().lower()
                        expected_code = st.session_state.get("auth_code_pending")
                        expected_email = st.session_state.get("auth_code_email")

                        if not expected_code or email_clean != expected_email:
                            st.error("Solicite um código de autenticação válido para o e-mail informado.")
                        elif code_in.strip() != expected_code:
                            st.error("Código de autenticação inválido.")
                        else:
                            ok, msg = register_team_member(nome_reg, email_clean, pass_reg, db_params)
                            if ok:
                                st.session_state.pop("auth_code_pending", None)
                                st.session_state.pop("auth_code_email", None)
                                st.success(msg)
                            else:
                                st.error(msg)

            with tab_reset:
                st.caption("Envie um código de verificação para redefinir sua senha corporativa.")

                email_reset = st.text_input(
                    "E-mail Corporativo Cadastrado *",
                    placeholder="nome@heliosfera-energias.com",
                    key="reset_email_input"
                )

                if st.button("📨 Enviar Código de Recuperação", use_container_width=True):
                    email_clean = email_reset.strip().lower()
                    if not email_clean.endswith("@heliosfera-energias.com"):
                        st.error("Informe um e-mail válido @heliosfera-energias.com.")
                    elif not user_email_exists(db_params, email_clean):
                        st.error("Nenhuma conta encontrada com este e-mail.")
                    else:
                        ok_send, code_or_err = send_auth_mail(email_clean, purpose="redefinicao")
                        if ok_send:
                            st.session_state["reset_code_pending"] = code_or_err
                            st.session_state["reset_code_email"] = email_clean
                            st.session_state["reset_code_expires"] = time.time() + 600  # 10 min
                            st.success(f"Código de recuperação enviado para {email_clean}.")
                        else:
                            st.error(code_or_err)

                with st.form("reset_password_form"):
                    code_reset_in = st.text_input("Código de Verificação (6 dígitos) *", placeholder="000000")
                    new_pass = st.text_input("Nova Senha (mín. 6 caracteres) *", type="password")
                    new_pass_confirm = st.text_input("Confirme a Nova Senha *", type="password")

                    if st.form_submit_button("🔄 Redefinir Senha", type="primary", use_container_width=True):
                        email_clean = email_reset.strip().lower()
                        expected_code = st.session_state.get("reset_code_pending")
                        expected_email = st.session_state.get("reset_code_email")
                        expires_at = st.session_state.get("reset_code_expires", 0)

                        if not expected_code or email_clean != expected_email:
                            st.error("Solicite primeiro o código de recuperação para este e-mail.")
                        elif time.time() > expires_at:
                            st.session_state.pop("reset_code_pending", None)
                            st.error("O código expirou. Solicite um novo código.")
                        elif code_reset_in.strip() != expected_code:
                            st.error("Código de verificação inválido.")
                        elif new_pass != new_pass_confirm:
                            st.error("As senhas digitadas não coincidem.")
                        else:
                            ok, msg = reset_user_password(db_params, email_clean, new_pass)
                            if ok:
                                st.session_state.pop("reset_code_pending", None)
                                st.session_state.pop("reset_code_email", None)
                                st.session_state.pop("reset_code_expires", None)
                                st.success(msg)
                            else:
                                st.error(msg)

if not st.session_state["authenticated"]:
    render_login_screen()
    st.stop()

if "show_new_internal_form" not in st.session_state:
    st.session_state["show_new_internal_form"] = False
if "editing_internal_activity_id" not in st.session_state:
    st.session_state["editing_internal_activity_id"] = None

def render_internal_activity_item(ativ, hoje_str):
    edit_key = "editing_internal_activity_id"
    ativ_id = int(ativ["id"])
    is_done = bool(ativ["concluida"])
    venc = ativ["data_vencimento"]
    resp = ativ["responsavel"] or "Sem responsável"

    if is_done:
        badge = "<span style='color:#16A34A; font-weight:700;'>✔ Concluída</span>"
    elif venc < hoje_str:
        badge = f"<span style='color:#DC2626; font-weight:700;'>🔴 Atrasada ({venc})</span>"
    elif venc == hoje_str:
        badge = f"<span style='color:#D97706; font-weight:700;'>⚠️ Vence Hoje ({venc})</span>"
    else:
        badge = f"<span style='color:#2563EB; font-weight:700;'>🗓️ Agendada ({venc})</span>"

    c_chk, c_info, c_ed, c_dl = st.columns([0.45, 3.3, 0.55, 0.55], vertical_alignment="center")

    with c_chk:
        checked = st.checkbox("Concluir", value=is_done, key=f"chk_int_ativ_{ativ_id}",
                              label_visibility="collapsed")
        if checked != is_done:
            toggle_activity_status(ativ_id, None, checked, db_params)
            st.cache_data.clear()
            st.rerun()

    with c_info:
        style = "text-decoration: line-through; color: #64748B;" if is_done else "color: #0F172A; font-weight: 700;"
        obs = f"<div style='font-size:12.5px; color:#475569; margin-top:2px;'>{ativ['observacao']}</div>" if ativ["observacao"] else ""
        st.markdown(
            f'<div class="activity-box"><div style="display:flex; justify-content:space-between; gap:6px;">'
            f'<span style="{style}">{ativ["tipo"]} — {ativ["assunto"]}</span>'
            f'<span style="font-size:12px; white-space:nowrap;">{badge}</span></div>'
            f'<div style="font-size:12px; color:#334155; font-weight:600; margin-top:3px;">👤 {resp}</div>{obs}</div>',
            unsafe_allow_html=True,
        )

    with c_ed:
        if st.button("✏️", key=f"ed_int_btn_{ativ_id}", help="Editar"):
            st.session_state[edit_key] = None if st.session_state.get(edit_key) == ativ_id else ativ_id
            st.rerun()

    with c_dl:
        if st.button("🗑️", key=f"del_int_btn_{ativ_id}", help="Excluir"):
            if st.session_state.get(edit_key) == ativ_id:
                st.session_state[edit_key] = None
            delete_activity(ativ_id, None, db_params)
            st.cache_data.clear()
            st.rerun()

    if st.session_state.get(edit_key) == ativ_id:
        with st.container(border=True):
            with st.form(f"form_edit_int_ativ_{ativ_id}"):
                tipo_idx = TIPOS_ATIVIDADE.index(ativ["tipo"]) if ativ["tipo"] in TIPOS_ATIVIDADE else 0
                novo_tipo = st.selectbox("Tipo", TIPOS_ATIVIDADE, index=tipo_idx)
                novo_assunto = st.text_input("Título / Assunto *", value=ativ["assunto"])
                try:
                    dt_obj = datetime.strptime(venc, "%Y-%m-%d").date()
                except ValueError:
                    dt_obj = date.today()
                nova_data = st.date_input("Vencimento", value=dt_obj)
                novo_resp = st.text_input("Responsável", value="" if resp == "Sem responsável" else resp)
                nova_obs = st.text_input("Observação", value=ativ["observacao"] or "")

                s1, s2 = st.columns(2)
                if s1.form_submit_button("💾 Salvar", type="primary", use_container_width=True):
                    if novo_assunto.strip():
                        update_activity(db_params, ativ_id, None, novo_tipo, novo_assunto.strip(),
                                        nova_data.strftime("%Y-%m-%d"), nova_obs.strip(), novo_resp.strip())
                        st.session_state[edit_key] = None
                        st.cache_data.clear()
                        st.rerun()
                    else:
                        st.warning("Informe o título/assunto.")
                if s2.form_submit_button("Cancelar", use_container_width=True):
                    st.session_state[edit_key] = None
                    st.rerun()

def render_internal_activities_drawer():
    if not st.session_state.get("show_internal_drawer"):
        return

    st.markdown(
        """
        <style>
        .st-key-internal_drawer_box {
            position: fixed !important;
            top: 0 !important;
            left: 0 !important;
            width: 440px !important;
            max-width: 92vw !important;
            height: 100vh !important;
            background-color: #FFFFFF !important;
            border-right: 2px solid #CBD5E1 !important;
            box-shadow: 10px 0 30px rgba(15, 23, 42, 0.25) !important;
            z-index: 999990 !important;
            padding: 18px 18px 80px 18px !important;
            overflow-y: auto !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    with st.container(key="internal_drawer_box"):
        hdr_l, hdr_r = st.columns([3.5, 0.7], vertical_alignment="center")
        hdr_l.markdown("### 📋 Atividades Internas")
        if hdr_r.button("✕", key="close_internal_drawer", help="Fechar aba", use_container_width=True):
            st.session_state["show_internal_drawer"] = False
            st.session_state["show_new_internal_form"] = False
            st.session_state["editing_internal_activity_id"] = None
            st.rerun()

        st.caption("Tarefas da equipe sem vínculo com nenhum lead.")

        if st.button("➕ Nova Atividade", type="primary", use_container_width=True, key="btn_open_new_internal"):
            st.session_state["show_new_internal_form"] = not st.session_state["show_new_internal_form"]
            st.rerun()

        # ... restante do formulário e loop de df_int igual ao anterior ...

        if st.session_state.get("show_new_internal_form"):
            usuarios_db = list_users(db_params)
            usuario_atual = st.session_state["user"]["nome"]
            opcoes_resp = list(dict.fromkeys(([usuario_atual] if usuario_atual else []) + usuarios_db))

            with st.container(border=True):
                with st.form("form_nova_ativ_interna", clear_on_submit=True):
                    tipo_ativ = st.selectbox("Tipo", TIPOS_ATIVIDADE, key="new_int_tipo")
                    resp_ativ = (
                        st.selectbox("Responsável", opcoes_resp, key="new_int_resp")
                        if opcoes_resp
                        else st.text_input("Responsável", value=usuario_atual, key="new_int_resp_txt")
                    )
                    assunto_ativ = st.text_input(
                        "Título / Assunto *",
                        placeholder="Ex: Organizar planilha de tarifas",
                        key="new_int_assunto",
                    )
                    data_venc = st.date_input("Data de Vencimento", value=date.today(), key="new_int_venc")
                    obs_ativ = st.text_input("Observação (opcional)", key="new_int_obs")

                    b1, b2 = st.columns([1.5, 1])
                    if b1.form_submit_button("Salvar Atividade", type="primary", use_container_width=True):
                        if assunto_ativ.strip():
                            add_activity(
                                db_params=db_params,
                                deal_id=None,
                                tipo=tipo_ativ,
                                assunto=assunto_ativ.strip(),
                                data_vencimento=data_venc.strftime("%Y-%m-%d"),
                                observacao=obs_ativ.strip(),
                                responsavel=resp_ativ,
                                funil="interna",
                            )
                            st.session_state["show_new_internal_form"] = False
                            st.cache_data.clear()
                            st.rerun()
                        else:
                            st.warning("Informe o título/assunto da atividade.")

                    if b2.form_submit_button("Cancelar", use_container_width=True):
                        st.session_state["show_new_internal_form"] = False
                        st.rerun()

        df_int = get_internal_activities(db_params)
        if df_int.empty:
            st.info("Nenhuma atividade interna cadastrada.")
            return

        hoje_str = date.today().strftime("%Y-%m-%d")
        for _, ativ in df_int.iterrows():
            render_internal_activity_item(ativ, hoje_str)

def fechar_modal_deal():
    st.session_state["active_deal_id"] = None

# --- MODAIS ---
@st.dialog("➕ Novo Lead / Deal")
def modal_novo_deal(default_stage="Lead Recebido"):
    usuario_atual = st.session_state["user"]["nome"]

    with st.form("novo_deal_form"):
        c1, c2 = st.columns(2)
        titulo = c1.text_input("Título da Oportunidade *", placeholder="Ex: Projeto Solar - Empresa X")
        empresa = c2.text_input("Empresa *", placeholder="Ex: Empresa X Ltda")

        c3, c4 = st.columns(2)
        valor = c3.number_input("Valor Estimado (R$)", min_value=0.0, step=1000.0, value=25000.0)
        stage = c4.selectbox("Etapa Inicial", STAGES, index=STAGES.index(default_stage))

        c5, c6 = st.columns(2)
        canal = c5.selectbox("Canal de Contato / Origem", CANAIS_CONTATO)
        setor = c6.text_input("Setor", placeholder="Ex: Logística, Varejo, Saúde...")

        c7, c8 = st.columns(2)
        responsavel = c7.text_input("Responsável", value=usuario_atual, placeholder="Nome do responsável")
        contato = c8.text_input("Nome do Decisor")

        c9, c10 = st.columns(2)
        telefone = c9.text_input("WhatsApp / Telefone")
        email = c10.text_input("E-mail")

        notas = st.text_area("Observações Iniciais")

        if st.form_submit_button("Salvar no Funil", type="primary", use_container_width=True):
            if titulo and empresa:
                add_deal({
                    "titulo_deal": titulo, "empresa": empresa, "valor": valor,
                    "stage": stage, "canal_contato": canal, "responsavel": responsavel,
                    "setor": setor, "contato_nome": contato, "telefone": telefone,
                    "email": email, "notas": notas, "atividade_status": "sem_atividade"
                }, db_params)
                st.cache_data.clear()
                st.rerun()
            else:
                st.error("Preencha o título e a empresa.")

@st.dialog("🚫 Tirar Lead do Funil")
def modal_descartar_deal(deal_row):
    st.warning(f"Deseja remover **{deal_row['empresa']}** ({deal_row['titulo_deal']}) do funil ativo?")
    motivo = st.selectbox(
        "Motivo do descarte",
        ["Sem interesse / Não respondeu", "Fora do perfil (ICP)", "Sem viabilidade técnica", "Fechou com concorrente", "Outro"]
    )
    obs_motivo = st.text_input("Detalhe adicional (opcional)")

    c1, c2 = st.columns(2)
    if c1.button("Confirmar Saída do Funil", type="primary", use_container_width=True):
        texto_final = f"{motivo} - {obs_motivo}".strip(" -")
        discard_deal(db_params, int(deal_row["id"]), texto_final)
        st.cache_data.clear()
        st.rerun()
    if c2.button("Cancelar", use_container_width=True):
        st.rerun()

@st.dialog("💼 Acompanhamento do projeto", width="large", on_dismiss=fechar_modal_deal)
def modal_editar_deal(deal_row):
    deal_id = int(deal_row["id"])

    st.markdown(f"### {deal_row['titulo_deal']} — `{deal_row['empresa']}`")
    st.caption(f"Etapa: **{deal_row['stage']}** | Canal: **{deal_row['canal_contato']}** | Valor: **R$ {deal_row['valor']:,.0f}**")

    tab_atividades, tab_detalhes = st.tabs(["📅 Atividades & Follow-ups", "✏️ Dados & Qualificação"])

    usuarios_db = list_users(db_params)
    usuario_atual = st.session_state["user"]["nome"]
    opcoes_resp_ativ = list(dict.fromkeys(([usuario_atual] if usuario_atual else []) + usuarios_db))

    with tab_atividades:
        with st.expander("➕ Agendar Nova Atividade", expanded=False):
            with st.form("form_nova_atividade", clear_on_submit=True):
                a1, a2, a3 = st.columns([1.2, 2.3, 1.3])
                tipo_ativ = a1.selectbox("Tipo", TIPOS_ATIVIDADE)
                assunto_ativ = a2.text_input("Assunto / Tarefa *", placeholder="Ex: Levantar fatura de energia e perfil de carga")
                data_venc = a3.date_input("Vencimento", value=date.today())

                r1, r2 = st.columns([1.4, 2.6])
                responsavel_ativ = r1.selectbox("Responsável", opcoes_resp_ativ) if opcoes_resp_ativ else r1.text_input("Responsável", value=usuario_atual)
                obs_ativ = r2.text_input("Observação (opcional)")

                if st.form_submit_button("Agendar Atividade", type="primary"):
                    if assunto_ativ.strip():
                        add_activity(
                            db_params,
                            deal_id,
                            tipo_ativ,
                            assunto_ativ.strip(),
                            data_venc.strftime("%Y-%m-%d"),
                            obs_ativ.strip(),
                            responsavel_ativ,
                            funil="comercial")
                        st.cache_data.clear()
                        st.rerun()
                    else:
                        st.warning("Informe o assunto da atividade.")

        df_ativ = get_activities_for_deal(deal_id, db_params)
        if df_ativ.empty:
            st.info("Nenhuma atividade agendada para este deal. Clique em **➕ Agendar Nova Atividade** acima.")
        else:
            hoje_str = date.today().strftime("%Y-%m-%d")
            edit_state_key = f"editing_activity_id_{deal_id}"

            for _, ativ in df_ativ.iterrows():
                ativ_id = int(ativ["id"])
                is_done = bool(ativ["concluida"])
                venc = ativ["data_vencimento"]
                resp_ativ = ativ["responsavel"] if "responsavel" in ativ and ativ["responsavel"] else "Sem responsável"

                if is_done:
                    prazo_badge = "<span style='color:#16A34A; font-weight:700;'>✔ Concluída</span>"
                elif venc < hoje_str:
                    prazo_badge = f"<span style='color:#DC2626; font-weight:700;'>🔴 Atrasada ({venc})</span>"
                elif venc == hoje_str:
                    prazo_badge = f"<span style='color:#D97706; font-weight:700;'>⚠️ Vence Hoje ({venc})</span>"
                else:
                    prazo_badge = f"<span style='color:#2563EB; font-weight:700;'>🗓️ Agendada ({venc})</span>"

                c_chk, c_info, c_edit, c_del = st.columns([0.4, 4.4, 0.5, 0.5], vertical_alignment="center")

                with c_chk:
                    checked = st.checkbox("Concluir", value=is_done, key=f"chk_ativ_{ativ_id}", label_visibility="collapsed")
                    if checked != is_done:
                        toggle_activity_status(ativ_id, deal_id, checked, db_params)
                        st.cache_data.clear()
                        st.rerun()

                with c_info:
                    titulo_style = "text-decoration: line-through; color: #64748B;" if is_done else "color: #0F172A; font-weight: 700;"
                    resp_html = (
                        f"<div style='font-size:12.5px; color:#334155; font-weight:600; margin-top:4px;'>"
                        f"👤 Responsável: {resp_ativ}</div>"
                    )
                    obs_html = (
                        f"<div style='font-size:13px; color:#475569; margin-top:3px;'>{ativ['observacao']}</div>"
                        if ativ["observacao"] else ""
                    )
                    st.markdown(
                        f'<div class="activity-box">'
                        f'<div style="display:flex; justify-content:space-between; align-items:center;">'
                        f'<span style="{titulo_style}">{ativ["tipo"]} — {ativ["assunto"]}</span>'
                        f'<span style="font-size:13px;">{prazo_badge}</span>'
                        f'</div>{resp_html}{obs_html}</div>',
                        unsafe_allow_html=True
                    )

                with c_edit:
                    if st.button("✏️", key=f"edit_btn_ativ_{ativ_id}", help="Editar atividade"):
                        st.session_state[edit_state_key] = None if st.session_state.get(edit_state_key) == ativ_id else ativ_id
                        st.rerun()

                with c_del:
                    if st.button("🗑️", key=f"del_ativ_{ativ_id}", help="Excluir atividade"):
                        if st.session_state.get(edit_state_key) == ativ_id:
                            st.session_state[edit_state_key] = None
                        delete_activity(ativ_id, deal_id, db_params)
                        st.cache_data.clear()
                        st.rerun()

                if st.session_state.get(edit_state_key) == ativ_id:
                    with st.container(border=True):
                        st.markdown(f"**✏️ Editando Atividade #{ativ_id}**")
                        with st.form(f"form_edit_ativ_{ativ_id}"):
                            ea1, ea2, ea3 = st.columns([1.2, 2.3, 1.3])
                            tipo_idx = TIPOS_ATIVIDADE.index(ativ["tipo"]) if ativ["tipo"] in TIPOS_ATIVIDADE else 0
                            novo_tipo = ea1.selectbox("Tipo", TIPOS_ATIVIDADE, index=tipo_idx)
                            novo_assunto = ea2.text_input("Assunto *", value=ativ["assunto"])

                            try:
                                data_atual_obj = datetime.strptime(venc, "%Y-%m-%d").date()
                            except ValueError:
                                data_atual_obj = date.today()
                            nova_data = ea3.date_input("Vencimento", value=data_atual_obj)

                            opcoes_edit_resp = list(dict.fromkeys(([resp_ativ] if resp_ativ else []) + opcoes_resp_ativ))

                            re1, re2 = st.columns([1.4, 2.6])
                            novo_resp = re1.text_input(
                                "Responsável",
                                value="" if resp_ativ == "Sem responsável" else resp_ativ,
                                placeholder="Nome do responsável",
                                key=f"edit_resp_ativ_{ativ_id}"
                            )
                            nova_obs = re2.text_input(
                                "Observação",
                                value=ativ["observacao"] or "",
                                key=f"edit_obs_ativ_{ativ_id}"
                            )

                            eb1, eb2 = st.columns([1.5, 1])
                            if eb1.form_submit_button("💾 Salvar Alterações", type="primary", use_container_width=True):
                                if novo_assunto.strip():
                                    update_activity(
                                        db_params,
                                        ativ_id,
                                        deal_id,
                                        novo_tipo,
                                        novo_assunto.strip(),
                                        nova_data.strftime("%Y-%m-%d"),
                                        nova_obs.strip(),
                                        novo_resp.strip()
                                    )
                                    st.session_state[edit_state_key] = None
                                    st.cache_data.clear()
                                    st.rerun()
                                else:
                                    st.warning("O assunto não pode ficar vazio.")

                            if eb2.form_submit_button("Cancelar", use_container_width=True):
                                st.session_state[edit_state_key] = None
                                st.rerun()

    with tab_detalhes:
        with st.form("edit_deal_form"):
            c1, c2 = st.columns(2)
            titulo = c1.text_input("Título do Deal", value=deal_row["titulo_deal"])
            empresa = c2.text_input("Empresa", value=deal_row["empresa"])

            c3, c4, c5 = st.columns(3)
            valor = c3.number_input("Valor (R$)", value=float(deal_row["valor"]), step=1000.0)
            stage = c4.selectbox("Etapa do Funil", STAGES, index=STAGES.index(deal_row["stage"]))
            canal_idx = CANAIS_CONTATO.index(deal_row["canal_contato"]) if deal_row["canal_contato"] in CANAIS_CONTATO else 0
            canal = c5.selectbox("Canal de Contato", CANAIS_CONTATO, index=canal_idx)

            c6, c7 = st.columns(2)
            responsavel = c6.text_input("Responsável", value=deal_row["responsavel"])
            setor = c7.text_input("Setor", value=deal_row["setor"])

            c8, c9 = st.columns(2)
            contato = c8.text_input("Contato", value=deal_row["contato_nome"])
            telefone = c9.text_input("WhatsApp / Telefone", value=deal_row["telefone"])

            c10, c11 = st.columns(2)
            email = c10.text_input("E-mail", value=deal_row["email"])
            website = c11.text_input("Website", value=deal_row["website"])

            notas = st.text_area("Requerimentos do Cliente & Notas", value=deal_row["notas"])

            b1, b2, b3 = st.columns([2, 1.2, 1])
            if b1.form_submit_button("💾 Salvar Alterações", type="primary", use_container_width=True):
                update_deal(deal_id, {
                    "titulo_deal": titulo, "empresa": empresa, "valor": valor,
                    "stage": stage, "canal_contato": canal, "responsavel": responsavel,
                    "setor": setor, "contato_nome": contato, "email": email,
                    "telefone": telefone, "website": website, "notas": notas
                }, db_params)
                st.cache_data.clear()
                st.rerun()
            if b2.form_submit_button("🚫 Tirar do Funil", use_container_width=True):
                discard_deal(db_params, deal_id, "Descartado na edição")
                st.session_state["active_deal_id"] = None
                st.cache_data.clear()
                st.rerun()
            if b3.form_submit_button("🗑️ Excluir", use_container_width=True):
                delete_deal(deal_id, db_params)
                st.session_state["active_deal_id"] = None
                st.cache_data.clear()
                st.rerun()

@st.dialog("➕ Nova Atividade Interna")

@st.dialog("📋 Atividades Internas", width="large")
def dialog_atividades_internas():
    top_l, top_r = st.columns([2.2, 1], vertical_alignment="center")
    with top_l:
        st.caption("Tarefas da equipe sem vínculo com um lead específico.")
    with top_r:
        if st.button("➕ Nova Atividade", type="primary", use_container_width=True, key="btn_new_internal_act"):
            st.session_state["open_new_internal_form"] = True
            st.rerun()

    if st.session_state.get("open_new_internal_form"):
        usuarios_db = list_users(db_params)
        usuario_atual = st.session_state["user"]["nome"]
        opcoes_resp = list(dict.fromkeys(([usuario_atual] if usuario_atual else []) + usuarios_db))

        with st.container(border=True):
            with st.form("form_nova_ativ_interna", clear_on_submit=True):
                c1, c2 = st.columns(2)
                tipo_ativ = c1.selectbox("Tipo", TIPOS_ATIVIDADE)
                resp_ativ = (
                    c2.selectbox("Responsável", opcoes_resp)
                    if opcoes_resp
                    else c2.text_input("Responsável", value=usuario_atual)
                )

                assunto_ativ = st.text_input("Título / Assunto *", placeholder="Ex: Atualizar documentação técnica no Drive")
                data_venc = st.date_input("Data de Vencimento", value=date.today())
                obs_ativ = st.text_input("Observação (opcional)")

                b_save, b_cancel = st.columns([1.5, 1])
                if b_save.form_submit_button("Salvar Atividade", type="primary", use_container_width=True):
                    if assunto_ativ.strip():
                        add_activity(
                            db_params=db_params,
                            deal_id=None,
                            tipo=tipo_ativ,
                            assunto=assunto_ativ.strip(),
                            data_vencimento=data_venc.strftime("%Y-%m-%d"),
                            observacao=obs_ativ.strip(),
                            responsavel=resp_ativ,
                            funil="interna",
                        )
                        st.session_state["open_new_internal_form"] = False
                        st.cache_data.clear()
                        st.rerun()
                    else:
                        st.warning("Informe o título/assunto da atividade.")

                if b_cancel.form_submit_button("Cancelar", use_container_width=True):
                    st.session_state["open_new_internal_form"] = False
                    st.rerun()

    df_int = get_internal_activities(db_params)
    if df_int.empty:
        st.info("Nenhuma atividade interna cadastrada.")
        return

    hoje_str = date.today().strftime("%Y-%m-%d")
    edit_int_key = "editing_internal_activity_id"

    for _, ativ in df_int.iterrows():
        ativ_id = int(ativ["id"])
        is_done = bool(ativ["concluida"])
        venc = ativ["data_vencimento"]
        resp_ativ = ativ["responsavel"] if "responsavel" in ativ and ativ["responsavel"] else "Sem responsável"

        if is_done:
            prazo_badge = "<span style='color:#16A34A; font-weight:700;'>✔ Concluída</span>"
        elif venc < hoje_str:
            prazo_badge = f"<span style='color:#DC2626; font-weight:700;'>🔴 Atrasada ({venc})</span>"
        elif venc == hoje_str:
            prazo_badge = f"<span style='color:#D97706; font-weight:700;'>⚠️ Vence Hoje ({venc})</span>"
        else:
            prazo_badge = f"<span style='color:#2563EB; font-weight:700;'>🗓️ Agendada ({venc})</span>"

        ic_chk, ic_info, ic_ed, ic_dl = st.columns([0.45, 3.6, 0.55, 0.55], vertical_alignment="center")

        with ic_chk:
            checked = st.checkbox(
                "Concluir",
                value=is_done,
                key=f"chk_int_ativ_{ativ_id}",
                label_visibility="collapsed",
            )
            if checked != is_done:
                toggle_activity_status(ativ_id, None, checked, db_params)
                st.cache_data.clear()
                st.rerun()

        with ic_info:
            titulo_style = (
                "text-decoration: line-through; color: #64748B;"
                if is_done
                else "color: #0F172A; font-weight: 700;"
            )
            resp_html = (
                f"<div style='font-size:12px; color:#334155; font-weight:600; margin-top:3px;'>"
                f"👤 {resp_ativ}</div>"
            )
            obs_html = (
                f"<div style='font-size:12.5px; color:#475569; margin-top:2px;'>{ativ['observacao']}</div>"
                if ativ["observacao"]
                else ""
            )
            st.markdown(
                f'<div class="activity-box">'
                f'<div style="display:flex; justify-content:space-between; gap:6px;">'
                f'<span style="{titulo_style}">{ativ["tipo"]} — {ativ["assunto"]}</span>'
                f'<span style="font-size:12px; white-space:nowrap;">{prazo_badge}</span>'
                f'</div>{resp_html}{obs_html}</div>',
                unsafe_allow_html=True,
            )

        with ic_ed:
            if st.button("✏️", key=f"ed_int_btn_{ativ_id}", help="Editar atividade"):
                st.session_state[edit_int_key] = (
                    None if st.session_state.get(edit_int_key) == ativ_id else ativ_id
                )
                st.rerun()

        with ic_dl:
            if st.button("🗑️", key=f"del_int_btn_{ativ_id}", help="Excluir atividade"):
                if st.session_state.get(edit_int_key) == ativ_id:
                    st.session_state[edit_int_key] = None
                delete_activity(ativ_id, None, db_params)
                st.cache_data.clear()
                st.rerun()

        if st.session_state.get(edit_int_key) == ativ_id:
            with st.container(border=True):
                with st.form(f"form_edit_int_ativ_{ativ_id}"):
                    tipo_idx = TIPOS_ATIVIDADE.index(ativ["tipo"]) if ativ["tipo"] in TIPOS_ATIVIDADE else 0
                    novo_tipo = st.selectbox("Tipo", TIPOS_ATIVIDADE, index=tipo_idx, key=f"int_tipo_{ativ_id}")
                    novo_assunto = st.text_input("Título / Assunto *", value=ativ["assunto"], key=f"int_ass_{ativ_id}")
                    try:
                        data_atual_obj = datetime.strptime(venc, "%Y-%m-%d").date()
                    except ValueError:
                        data_atual_obj = date.today()
                    nova_data = st.date_input("Vencimento", value=data_atual_obj, key=f"int_dt_{ativ_id}")
                    novo_resp = st.text_input(
                        "Responsável",
                        value="" if resp_ativ == "Sem responsável" else resp_ativ,
                        key=f"int_resp_{ativ_id}",
                    )
                    nova_obs = st.text_input("Observação", value=ativ["observacao"] or "", key=f"int_obs_{ativ_id}")

                    sb1, sb2 = st.columns(2)
                    if sb1.form_submit_button("💾 Salvar", type="primary", use_container_width=True):
                        if novo_assunto.strip():
                            update_activity(
                                db_params,
                                ativ_id,
                                None,
                                novo_tipo,
                                novo_assunto.strip(),
                                nova_data.strftime("%Y-%m-%d"),
                                nova_obs.strip(),
                                novo_resp.strip(),
                            )
                            st.session_state[edit_int_key] = None
                            st.cache_data.clear()
                            st.rerun()
                        else:
                            st.warning("Informe o título/assunto.")
                    if sb2.form_submit_button("Cancelar", use_container_width=True):
                        st.session_state[edit_int_key] = None
                        st.rerun()

@st.dialog("📥 Importar / Exportar Leads (JSON / Excel)")
def modal_import_export(df_atual):
    tab1, tab2 = st.tabs(["Importar Arquivo", "Exportar Base"])
    with tab1:
        st.caption("Os leads importados entram diretamente na coluna **Lead Recebido**.")
        up = st.file_uploader("Selecione o arquivo (.xlsx, .csv, .json)", type=["xlsx", "csv", "json"])
        if up and st.button("Processar Importação", type="primary"):
            if up.name.endswith(".csv"):
                df_in = pd.read_csv(up)
            elif up.name.endswith(".xlsx"):
                df_in = pd.read_excel(up)
            else:
                df_in = pd.DataFrame(json.load(up))
            inseridos = import_batch_leads(df_in, db_params)
            st.cache_data.clear()
            st.success(f"{inseridos} novos leads adicionados em 'Lead Recebido'!")
            st.rerun()
    with tab2:
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            df_atual.to_excel(writer, index=False)
        st.download_button("📊 Baixar Excel (.xlsx)", buf.getvalue(), "pipeline_deals.xlsx")
        st.download_button("📄 Baixar JSON (.json)", df_atual.to_json(orient="records", indent=2, force_ascii=False), "pipeline_deals.json")

# --- CARREGA DADOS ---
df_ativos = cached_deals(db_params, include_discarded=False)

# --- BARRA SUPERIOR COM LOGO E LOGOUT ---
top_menu, top_logo, top1, top2, top3, top4, top5, top6, top7 = st.columns(
    [0.45, 1.25, 1.45, 0.85, 1.55, 1.25, 1.1, 1.1, 0.95],
    vertical_alignment="center"
)

with top_menu:
    if st.button("☰", key="btn_internal_menu", help="Atividades Internas da Equipe", use_container_width=True):
        st.session_state["show_internal_drawer"] = not st.session_state["show_internal_drawer"]
        if not st.session_state["show_internal_drawer"]:
            st.session_state["show_new_internal_form"] = False
            st.session_state["editing_internal_activity_id"] = None
        st.rerun()

render_internal_activities_drawer()

with top_logo:
    render_heliosfera_logo(width=165, centered=False)

with top1:
    view_mode = st.radio("Modo", ["📊 Funil", "☰ Lista", "🚫 Descartados"], horizontal=True, label_visibility="collapsed")

with top2:
    if st.button("＋ Lead", type="primary", use_container_width=True):
        modal_novo_deal()

with top3:
    busca = st.text_input("Buscar", placeholder="🔍 Buscar empresa, canal ou setor...", label_visibility="collapsed")

with top4:
    df_filtered = df_ativos.copy()
    if busca:
        mask = (
            df_filtered["titulo_deal"].str.contains(busca, case=False, na=False) |
            df_filtered["empresa"].str.contains(busca, case=False, na=False) |
            df_filtered["canal_contato"].str.contains(busca, case=False, na=False) |
            df_filtered["setor"].str.contains(busca, case=False, na=False)
        )
        df_filtered = df_filtered[mask]

    total_val = df_filtered["valor"].sum()
    total_deals = len(df_filtered)
    st.markdown(
        f"<div style='text-align:right; font-size:14.5px; color:#0F172A;'>"
        f"<b>R$ {total_val:,.0f}</b> &nbsp;·&nbsp; <span style='color:#334155; font-weight:600;'>{total_deals} leads</span>"
        f"</div>",
        unsafe_allow_html=True
    )

with top5:
    responsaveis = ["Todos"] + sorted(df_ativos["responsavel"].unique().tolist())
    filtro_resp = st.selectbox("Responsável", responsaveis, label_visibility="collapsed")
    if filtro_resp != "Todos":
        df_filtered = df_filtered[df_filtered["responsavel"] == filtro_resp]

with top6:
    if st.button("⇄ Import/Export", use_container_width=True):
        modal_import_export(df_filtered)

with top7:
    user_primeiro_nome = st.session_state["user"]["nome"].split()[0]
    if st.button(f"🚪 Sair ({user_primeiro_nome})", use_container_width=True, help=st.session_state["user"]["email"]):
        st.session_state["authenticated"] = False
        st.session_state["user"] = None
        st.session_state["active_deal_id"] = None
        st.rerun()

st.markdown("<hr style='margin: 0.6rem 0 0.8rem 0; border-color: #94A3B8;'>", unsafe_allow_html=True)

def get_status_badge(status):
    if status == "atrasada":
        return "<span class='badge-red' title='Atividade atrasada'>❮</span>"
    elif status == "em_dia":
        return "<span class='badge-green' title='Atividade agendada'>❯</span>"
    elif status == "alerta":
        return "<span class='badge-yellow' title='Atividade vence hoje'>▲</span>"
    return "<span class='badge-gray' title='Sem atividade'>❯</span>"

def get_canal_badge(canal):
    if canal == "WhatsApp":
        return "<span class='canal-badge canal-wpp'>💬 WhatsApp</span>"
    elif canal == "E-mail":
        return "<span class='canal-badge canal-email'>📧 E-mail</span>"
    elif canal == "Landing Page":
        return "<span class='canal-badge canal-lp'>🌐 Landing Page</span>"
    return "<span class='canal-badge canal-none'>⏳ Aguardando Contato</span>"

# ==========================================
# VISUALIZAÇÃO 1: QUADRO KANBAN
# ==========================================
if view_mode == "📊 Funil":
    p_col1, p_col2, p_col_neg = st.columns([1, 1, 3])
    with p_col1:
        st.markdown("<div class='phase-banner phase-prospeccao'>1. Entrada</div>", unsafe_allow_html=True)
    with p_col2:
        st.markdown("<div class='phase-banner phase-prospeccao'>2. Triagem & Canal</div>", unsafe_allow_html=True)
    with p_col_neg:
        st.markdown("<div class='phase-banner phase-negociacao'>3. Em Negociação</div>", unsafe_allow_html=True)

    cols = st.columns(len(STAGES))

    for idx, stage_name in enumerate(STAGES):
        stage_deals = df_filtered[df_filtered["stage"] == stage_name]
        stage_sum = stage_deals["valor"].sum()
        stage_count = len(stage_deals)
        is_negociacao = idx >= 2

        with cols[idx]:
            header_class = "stage-header stage-header-neg" if is_negociacao else "stage-header"
            st.markdown(
                f'<div class="{header_class}">'
                f'<div class="stage-title">{stage_name}</div>'
                f'<div class="stage-meta">R$ {stage_sum:,.0f} &nbsp;·&nbsp; {stage_count} deals</div>'
                f'</div>',
                unsafe_allow_html=True
            )

            for _, deal in stage_deals.iterrows():
                badge_html = get_status_badge(deal["atividade_status"])
                canal_html = get_canal_badge(deal["canal_contato"])

                st.markdown(
                    f'<div class="deal-card">'
                    f'<div class="deal-header-row"><div>'
                    f'<div class="deal-title">{deal["titulo_deal"]}</div>'
                    f'<div class="deal-org">{deal["empresa"]}</div>'
                    f'</div><div>{badge_html}</div></div>'
                    f'<div class="deal-tags-row">{canal_html}</div>'
                    f'<div class="deal-footer">'
                    f'<span>R$ {deal["valor"]:,.0f}</span>'
                    f'<span class="deal-sector-tag">{deal["setor"]}</span>'
                    f'</div></div>',
                    unsafe_allow_html=True
                )

                if stage_name == "Cliente Contactado":
                    b1, b2, b3 = st.columns([1.4, 1.3, 1.1])
                    with b1:
                        if st.button("✅ Prosseguir", key=f"pros_{deal['id']}", use_container_width=True, help="Avançar para Reunião Marcada"):
                            move_deal_stage(db_params, deal["id"], "Reunião Marcada")
                            st.cache_data.clear()
                            st.rerun()
                    with b2:
                        if st.button("🚫 Tirar", key=f"desc_{deal['id']}", use_container_width=True, help="Remover do funil"):
                            modal_descartar_deal(deal)
                    with b3:
                        if st.button("Abrir", key=f"open_{deal['id']}", use_container_width=True):
                            st.session_state["active_deal_id"] = int(deal["id"])
                            st.rerun()
                else:
                    b1, b2, b3 = st.columns([1, 2, 1])
                    with b1:
                        if idx > 0:
                            if st.button("◀", key=f"prev_{deal['id']}", help="Voltar etapa"):
                                move_deal_stage(db_params, deal["id"], STAGES[idx - 1])
                                st.cache_data.clear()
                                st.rerun()
                    with b2:
                        if st.button("Abrir", key=f"open_{deal['id']}", use_container_width=True):
                            st.session_state["active_deal_id"] = int(deal["id"])
                            st.rerun()
                    with b3:
                        if idx < len(STAGES) - 1:
                            if st.button("▶", key=f"next_{deal['id']}", help="Avançar etapa"):
                                move_deal_stage(db_params, deal["id"], STAGES[idx + 1])
                                st.cache_data.clear()
                                st.rerun()

            if st.button("＋ Adicionar", key=f"add_col_{idx}", use_container_width=True):
                modal_novo_deal(default_stage=stage_name)

# ==========================================
# VISUALIZAÇÃO 2: LISTA COMPLETA
# ==========================================
elif view_mode == "☰ Lista":
    st.dataframe(
        df_filtered[["id", "titulo_deal", "empresa", "stage", "canal_contato", "valor", "setor", "responsavel", "contato_nome", "telefone", "email"]],
        use_container_width=True,
        hide_index=True,
        column_config={
            "valor": st.column_config.NumberColumn("Valor (R$)", format="R$ %d"),
            "titulo_deal": "Deal",
            "empresa": "Empresa",
            "stage": "Etapa",
            "canal_contato": "Canal"
        }
    )

# ==========================================
# VISUALIZAÇÃO 3: LEADS TIRADOS DO FUNIL
# ==========================================
else:
    st.subheader("🚫 Leads Removidos do Funil")
    df_all = cached_deals(db_params, include_discarded=True)
    df_desc = df_all[df_all["descartado"] == 1]

    if df_desc.empty:
        st.info("Nenhum lead foi removido do funil até o momento.")
    else:
        for _, d in df_desc.iterrows():
            c1, c2, c3, c4 = st.columns([2, 2, 2.5, 1.2], vertical_alignment="center")
            c1.markdown(f"**{d['empresa']}** ({d['titulo_deal']})")
            c2.caption(f"Etapa: {d['stage']} | Canal: {d['canal_contato']} | Setor: {d['setor']}")
            c3.markdown(f"Motivo: `{d['motivo_descarte']}`")
            if c4.button("♻️ Reativar", key=f"rest_{d['id']}", use_container_width=True):
                restore_deal(int(d["id"]), db_params)
                st.cache_data.clear()
                st.rerun()
            st.divider()

# --- MANTÉM O MODAL ABERTO DURANTE EDIÇÕES INTERNAS ---
if st.session_state.get("active_deal_id") is not None:
    deal_match = df_ativos[df_ativos["id"] == st.session_state["active_deal_id"]]
    if not deal_match.empty:
        modal_editar_deal(deal_match.iloc[0])
    else:
        st.session_state["active_deal_id"] = None