import os
import hmac
import hashlib
from datetime import datetime, date
import pandas as pd
import psycopg2
from psycopg2.extras import execute_batch

STAGES = [
    "Lead Recebido",
    "Cliente Contactado",
    "Reunião Marcada",
    "Follow-up (Requerimento)",
    "Proposta Apresentada"
]

CANAIS_CONTATO = [
    "Não contactado",
    "WhatsApp",
    "E-mail",
    "Landing Page"
]

DOMINIO_PERMITIDO = "@heliosfera-energias.com"

def connect_db(db_params):

    #is_supabase = "supabase.co" in POSTGRES_HOST or "pooler.supabase.com" in POSTGRES_HOST
    #sslmode = os.getenv("POSTGRES_SSLMODE", "require" if is_supabase else "prefer")

    POSTGRES_DB =  db_params["POSTGRES_DB"]
    POSTGRES_USER =  db_params["POSTGRES_USER"]
    POSTGRES_PW =  db_params["POSTGRES_PW"]
    POSTGRES_HOST =  db_params["POSTGRES_HOST"]
    POSTGRES_PORT =  db_params["POSTGRES_PORT"]
    sslmode = "disable" if POSTGRES_HOST in ("localhost", "127.0.0.1") else "require"

    return psycopg2.connect(
        dbname=POSTGRES_DB,
        user=POSTGRES_USER,
        password=POSTGRES_PW,
        host=POSTGRES_HOST,
        port=POSTGRES_PORT,
        sslmode=sslmode,
    )

def init_db(db_params):
    conn = connect_db(db_params)
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS deals (
            id SERIAL PRIMARY KEY,
            titulo_deal TEXT NOT NULL,
            empresa TEXT NOT NULL,
            valor DOUBLE PRECISION DEFAULT 0.0,
            stage TEXT DEFAULT 'Lead Recebido',
            canal_contato TEXT DEFAULT 'Não contactado',
            descartado INTEGER DEFAULT 0,
            motivo_descarte TEXT DEFAULT '',
            atividade_status TEXT DEFAULT 'sem_atividade',
            responsavel TEXT DEFAULT 'Nicholas',
            setor TEXT DEFAULT 'Geral',
            cidade TEXT DEFAULT '',
            estado TEXT DEFAULT '',
            contato_nome TEXT DEFAULT '',
            email TEXT DEFAULT '',
            telefone TEXT DEFAULT '',
            website TEXT DEFAULT '',
            notas TEXT DEFAULT '',
            ultima_atualizacao TEXT
        )
    """)

    # Migração automática: adiciona colunas novas caso a tabela já exista
    cur.execute("""
        SELECT column_name
        FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = 'deals'
    """)
    colunas_existentes = {row[0] for row in cur.fetchall()}

    novas_colunas = {
        "canal_contato": "TEXT DEFAULT 'Não contactado'",
        "descartado": "INTEGER DEFAULT 0",
        "motivo_descarte": "TEXT DEFAULT ''"
    }
    for col, tipo in novas_colunas.items():
        if col not in colunas_existentes:
            cur.execute(f"ALTER TABLE deals ADD COLUMN {col} {tipo}")

    # Atualiza etapas antigas para o novo funil, caso existam registros antigos
    mapa_etapas = {
        "Lead In": "Lead Recebido",
        "Contact Made": "Cliente Contactado",
        "Needs Defined": "Reunião Marcada",
        "Proposal Made": "Follow-up (Requerimento)",
        "Negotiations Started": "Proposta Apresentada"
    }
    for antiga, nova in mapa_etapas.items():
        cur.execute("UPDATE deals SET stage = %s WHERE stage = %s", (nova, antiga))

    cur.execute("""
        CREATE TABLE IF NOT EXISTS activities (
            id SERIAL PRIMARY KEY,
            deal_id INTEGER REFERENCES deals(id) ON DELETE CASCADE,
            tipo TEXT NOT NULL,
            assunto TEXT NOT NULL,
            data_vencimento TEXT NOT NULL,
            concluida INTEGER DEFAULT 0,
            observacao TEXT DEFAULT '',
            responsavel TEXT NOT NULL,
            data_criacao TEXT
        )
    """)

    conn.commit()
    cur.close()
    conn.close()

#Retorna resultados da query como dataframe pandas
def _query_df(query: str, params: tuple, db_params: dict) -> pd.DataFrame:
    conn = connect_db(db_params)
    cur = conn.cursor()
    cur.execute(query, params)
    rows = cur.fetchall()
    cols = [desc[0] for desc in cur.description] if cur.description else []
    cur.close()
    conn.close()
    return pd.DataFrame(rows, columns=cols)

def _hash_password(password: str, salt: bytes = None) -> str:
    if salt is None:
        salt = os.urandom(16)
    pwd_hash = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)
    return f"{salt.hex()}:{pwd_hash.hex()}"

def _verify_password(password: str, stored_value: str) -> bool:
    try:
        salt_hex, hash_hex = stored_value.split(":")
        salt = bytes.fromhex(salt_hex)
        expected_hash = bytes.fromhex(hash_hex)
        new_hash = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)
        return hmac.compare_digest(new_hash, expected_hash)
    except Exception:
        return False

def reset_user_password(db_params, email: str, new_password: str):
    email_clean = email.strip().lower()
    if len(new_password) < 6:
        return False, "A nova senha deve ter no mínimo 6 caracteres."

    # Reutilize aqui a mesma função/lógica de hash PBKDF2 usada em register_team_member
    new_hash = _hash_password(new_password)

    conn = connect_db(db_params)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE users SET password_hash = %s WHERE LOWER(email) = %s;",
                (new_hash, email_clean)
            )
            if cur.rowcount == 0:
                return False, "Usuário não encontrado."
        conn.commit()
        return True, "Senha redefinida com sucesso! Já pode fazer login."
    except Exception as e:
        conn.rollback()
        return False, f"Erro ao redefinir senha: {e}"
    finally:
        conn.close()

def init_auth_db(db_params):
    conn = connect_db(db_params)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id SERIAL PRIMARY KEY,
            nome TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            ativo INTEGER DEFAULT 1,
            data_criacao TEXT
        )
    """)
    conn.commit()
    cur.close()
    conn.close()

def register_team_member(nome: str, email: str, password: str, db_params) -> tuple[bool, str]:
    email_clean = email.strip().lower()
    if not email_clean.endswith(DOMINIO_PERMITIDO):
        return False, f"Acesso restrito a e-mails corporativos ({DOMINIO_PERMITIDO})."
    if len(password) < 6:
        return False, "A senha deve ter pelo menos 6 caracteres."
    if not nome.strip():
        return False, "Informe seu nome."

    conn = connect_db(db_params)
    cur = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        cur.execute(
            """
            INSERT INTO users (nome, email, password_hash, ativo, data_criacao)
            VALUES (%s, %s, %s, 1, %s)
            """,
            (nome.strip(), email_clean, _hash_password(password), now)
        )
        conn.commit()
        return True, "Conta criada com sucesso! Faça login para acessar."
    except psycopg2.IntegrityError:
        conn.rollback()
        return False, "Este e-mail já está cadastrado."
    finally:
        cur.close()
        conn.close()

def authenticate_user(db_params, email: str, password: str) -> tuple[bool, dict | str]:
    email_clean = email.strip().lower()
    if not email_clean.endswith(DOMINIO_PERMITIDO):
        return False, f"Apenas e-mails {DOMINIO_PERMITIDO} têm permissão de acesso."

    conn = connect_db(db_params)
    cur = conn.cursor()
    cur.execute(
        "SELECT id, nome, email, password_hash, ativo FROM users WHERE email = %s",
        (email_clean,)
    )
    row = cur.fetchone()
    cur.close()
    conn.close()

    if not row:
        return False, "E-mail não encontrado. Use a aba 'Primeiro Acesso' para criar sua conta."
    if row[4] == 0:
        return False, "Usuário desativado. Contate o administrador."
    if not _verify_password(password, row[3]):
        return False, "Senha incorreta."

    return True, {"id": row[0], "nome": row[1], "email": row[2]}

def list_users(db_params):
    conn = connect_db(db_params)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT DISTINCT nome FROM users WHERE nome IS NOT NULL ORDER BY nome;")
            return [row[0] for row in cur.fetchall()]
    finally:
        conn.close()

def user_email_exists(db_params, email: str) -> bool:
    email_clean = email.strip().lower()
    conn = connect_db(db_params)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM users WHERE LOWER(email) = %s LIMIT 1;", (email_clean,))
            return cur.fetchone() is not None
    finally:
        conn.close()

def sync_deal_activity_status(deal_id: int, db_params):
    conn = connect_db(db_params)
    cur = conn.cursor()
    cur.execute(
        "SELECT data_vencimento FROM activities WHERE deal_id = %s AND concluida = 0",
        (deal_id,)
    )
    pendentes = cur.fetchall()

    if not pendentes:
        novo_status = "sem_atividade"
    else:
        hoje = date.today().strftime("%Y-%m-%d")
        datas = [row[0] for row in pendentes]
        if any(d < hoje for d in datas):
            novo_status = "atrasada"
        elif any(d == hoje for d in datas):
            novo_status = "alerta"
        else:
            novo_status = "em_dia"

    cur.execute("UPDATE deals SET atividade_status = %s WHERE id = %s", (novo_status, deal_id))
    conn.commit()
    cur.close()
    conn.close()

def get_activities_for_deal(deal_id: int, db_params) -> pd.DataFrame:
    query = "SELECT * FROM activities WHERE deal_id = %s ORDER BY concluida ASC, data_vencimento ASC"
    df = _query_df(query, (deal_id,), db_params)
    return df

def add_activity(db_params, deal_id, tipo, assunto, data_vencimento, observacao="", responsavel="", funil="comercial"):
    conn = connect_db(db_params)
    cur = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur.execute(
        """
        INSERT INTO activities (
            deal_id, funil, tipo, assunto, data_vencimento,
            concluida, observacao, responsavel, data_criacao
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
        """,
        (deal_id, funil, tipo, assunto, data_vencimento, 0, observacao, responsavel, now)
    )
    conn.commit()
    cur.close()
    conn.close()
    sync_deal_activity_status(deal_id, db_params)

def get_internal_activities(db_params):
    conn = connect_db(db_params)
    try:
        query = """
            SELECT *
            FROM activities
            WHERE funil = 'interna' AND deal_id IS NULL
            ORDER BY concluida ASC, data_vencimento ASC, id DESC;
        """
        return pd.read_sql_query(query, conn)
    finally:
        conn.close()

def update_activity(db_params, activity_id: int, deal_id: int, tipo: str, assunto: str, data_vencimento: str, observacao: str = "", responsavel: str = ""):
    conn = connect_db(db_params)
    cur = conn.cursor()
    cur.execute(
        """
        UPDATE activities
        SET tipo = %s, assunto = %s, data_vencimento = %s, observacao = %s, responsavel = %s
        WHERE id = %s
        """,
        (tipo, assunto, data_vencimento, observacao, responsavel, activity_id)
    )
    conn.commit()
    cur.close()
    conn.close()
    sync_deal_activity_status(deal_id, db_params)

def toggle_activity_status(activity_id: int, deal_id: int, concluida: bool, db_params):
    conn = connect_db(db_params)
    cur = conn.cursor()
    cur.execute(
        "UPDATE activities SET concluida = %s WHERE id = %s",
        (1 if concluida else 0, activity_id)
    )
    conn.commit()
    cur.close()
    conn.close()
    sync_deal_activity_status(deal_id, db_params)

def delete_activity(activity_id: int, deal_id: int, db_params):
    conn = connect_db(db_params)
    cur = conn.cursor()
    cur.execute("DELETE FROM activities WHERE id = %s", (activity_id,))
    conn.commit()
    cur.close()
    conn.close()
    sync_deal_activity_status(deal_id, db_params)

def seed_sample_data(db_params):
    conn = connect_db(db_params)
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM deals")
    count = cur.fetchone()[0]
    if count == 0:
        samples = [
            ("Projeto Solar CD", "TransLogística RJ", 45000, "Lead Recebido", "Não contactado", "em_dia", "Nicholas", "Logística"),
            ("Carregadores EV Frota", "AutoViação Sul", 82000, "Cliente Contactado", "WhatsApp", "alerta", "Mariana", "Automotivo"),
            ("Usina Telhado Loja 01", "Supermercados Serra", 60000, "Cliente Contactado", "Landing Page", "em_dia", "Nicholas", "Varejo"),
            ("BESS + Solar Fábrica", "Metalúrgica Volta Redonda", 150000, "Reunião Marcada", "E-mail", "em_dia", "Nicholas", "Indústria"),
            ("Dimensionamento Carga", "Frota Express SP", 95000, "Follow-up (Requerimento)", "WhatsApp", "atrasada", "Mariana", "Logística"),
            ("Proposta Turnkey 300kWp", "AgroVale Alimentos", 210000, "Proposta Apresentada", "E-mail", "em_dia", "Nicholas", "Agronegócio"),
        ]
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        rows = [(s[0], s[1], s[2], s[3], s[4], s[5], s[6], s[7], now) for s in samples]
        execute_batch(
            cur,
            """
            INSERT INTO deals (titulo_deal, empresa, valor, stage, canal_contato, atividade_status, responsavel, setor, ultima_atualizacao)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            rows
        )
        conn.commit()
    cur.close()
    conn.close()

def get_all_deals(db_params, include_discarded=False) -> pd.DataFrame:
    if include_discarded:
        query = "SELECT * FROM deals ORDER BY id DESC"
        df = _query_df(query, (), db_params)
    else:
        query = "SELECT * FROM deals WHERE descartado = 0 ORDER BY id DESC"
        df = _query_df(query, (), db_params)
    return df

def add_deal(data: dict, db_params):
    conn = connect_db(db_params)
    cur = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur.execute(
        """
        INSERT INTO deals (
            titulo_deal, empresa, valor, stage, canal_contato, descartado,
            atividade_status, responsavel, setor, cidade, estado,
            contato_nome, email, telefone, website, notas, ultima_atualizacao
        ) VALUES (%s, %s, %s, %s, %s, 0, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            data["titulo_deal"], data["empresa"], float(data.get("valor", 0)),
            data.get("stage", "Lead Recebido"), data.get("canal_contato", "Não contactado"),
            data.get("atividade_status", "sem_atividade"), data.get("responsavel", "Nicholas"),
            data.get("setor", "Geral"), data.get("cidade", ""), data.get("estado", ""),
            data.get("contato_nome", ""), data.get("email", ""), data.get("telefone", ""),
            data.get("website", ""), data.get("notas", ""), now
        )
    )
    conn.commit()
    cur.close()
    conn.close()


def update_deal(deal_id: int, data: dict, db_params):
    conn = connect_db(db_params)
    cur = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur.execute(
        """
        UPDATE deals SET
            titulo_deal = %s, empresa = %s, valor = %s, stage = %s, canal_contato = %s,
            responsavel = %s, setor = %s,
            contato_nome = %s, email = %s, telefone = %s, website = %s, notas = %s,
            ultima_atualizacao = %s
        WHERE id = %s
        """,
        (
            data["titulo_deal"], data["empresa"], float(data["valor"]), data["stage"],
            data["canal_contato"], data["responsavel"], data["setor"],
            data["contato_nome"], data["email"], data["telefone"], data["website"], data["notas"],
            now, deal_id
        )
    )
    conn.commit()
    cur.close()
    conn.close()


def move_deal_stage(db_params, deal_id: int, new_stage: str, canal_contato: str = None):
    conn = connect_db(db_params)
    cur = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if canal_contato:
        cur.execute(
            "UPDATE deals SET stage = %s, canal_contato = %s, ultima_atualizacao = %s WHERE id = %s",
            (new_stage, canal_contato, now, deal_id)
        )
    else:
        cur.execute(
            "UPDATE deals SET stage = %s, ultima_atualizacao = %s WHERE id = %s",
            (new_stage, now, deal_id)
        )
    conn.commit()
    cur.close()
    conn.close()


def discard_deal(db_params, deal_id: int, motivo: str = ""):
    conn = connect_db(db_params)
    cur = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur.execute(
        "UPDATE deals SET descartado = 1, motivo_descarte = %s, ultima_atualizacao = %s WHERE id = %s",
        (motivo, now, deal_id)
    )
    conn.commit()
    cur.close()
    conn.close()


def restore_deal(deal_id: int, db_params):
    conn = connect_db(db_params)
    cur = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur.execute(
        "UPDATE deals SET descartado = 0, ultima_atualizacao = %s WHERE id = %s",
        (now, deal_id)
    )
    conn.commit()
    cur.close()
    conn.close()


def delete_deal(deal_id: int, db_params):
    conn = connect_db(db_params)
    cur = conn.cursor()
    cur.execute("DELETE FROM activities WHERE deal_id = %s", (deal_id,))
    cur.execute("DELETE FROM deals WHERE id = %s", (deal_id,))
    conn.commit()
    cur.close()
    conn.close()


def import_batch_leads(df: pd.DataFrame, db_params) -> int:
    query = "SELECT empresa FROM deals"
    existing = set(_query_df(query, (), db_params)["empresa"].str.lower().str.strip())

    count = 0
    for _, row in df.iterrows():
        empresa = str(row.get("empresa", row.get("nome", ""))).strip()
        if not empresa or empresa.lower() in existing:
            continue
        add_deal({
            "titulo_deal": row.get("titulo_deal", f"Oportunidade - {empresa}"),
            "empresa": empresa,
            "valor": float(row.get("valor", 25000)) if pd.notna(row.get("valor")) else 25000,
            "stage": "Lead Recebido",
            "canal_contato": str(row.get("canal_contato", "Não contactado")),
            "atividade_status": "sem_atividade",
            "responsavel": row.get("responsavel", "Nicholas"),
            "setor": str(row.get("setor", "Geral")),
            "cidade": str(row.get("cidade", "")),
            "estado": str(row.get("estado", "")),
            "contato_nome": str(row.get("contato_nome", "")),
            "email": str(row.get("email", "")),
            "telefone": str(row.get("telefone", "")),
            "website": str(row.get("website", "")),
            "notas": str(row.get("notas", ""))
        }, db_params)
        existing.add(empresa.lower())
        count += 1
    return count