import sqlite3
import pandas as pd
from datetime import datetime, date

DB_NAME = "pipedrive_leads.db"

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

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS deals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            titulo_deal TEXT NOT NULL,
            empresa TEXT NOT NULL,
            valor REAL DEFAULT 0.0,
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
    
    # Migração automática: adiciona colunas novas caso o banco já exista
    colunas_existentes = [row[1] for row in cursor.execute("PRAGMA table_info(deals)").fetchall()]
    novas_colunas = {
        "canal_contato": "TEXT DEFAULT 'Não contactado'",
        "descartado": "INTEGER DEFAULT 0",
        "motivo_descarte": "TEXT DEFAULT ''"
    }
    for col, tipo in novas_colunas.items():
        if col not in colunas_existentes:
            cursor.execute(f"ALTER TABLE deals ADD COLUMN {col} {tipo}")

    # Atualiza etapas antigas para o novo funil, caso existam registros antigos
    mapa_etapas = {
        "Lead In": "Lead Recebido",
        "Contact Made": "Cliente Contactado",
        "Needs Defined": "Reunião Marcada",
        "Proposal Made": "Follow-up (Requerimento)",
        "Negotiations Started": "Proposta Apresentada"
    }
    for antiga, nova in mapa_etapas.items():
        cursor.execute("UPDATE deals SET stage = ? WHERE stage = ?", (nova, antiga))

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS activities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            deal_id INTEGER NOT NULL,
            tipo TEXT NOT NULL,
            assunto TEXT NOT NULL,
            data_vencimento TEXT NOT NULL,
            concluida INTEGER DEFAULT 0,
            observacao TEXT DEFAULT '',
            data_criacao TEXT,
            FOREIGN KEY (deal_id) REFERENCES deals (id) ON DELETE CASCADE
        )
    """)
    conn.commit()
    conn.close()

def sync_deal_activity_status(deal_id: int):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    pendentes = cursor.execute(
        "SELECT data_vencimento FROM activities WHERE deal_id = ? AND concluida = 0",
        (deal_id,)
    ).fetchall()
    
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
            
    cursor.execute("UPDATE deals SET atividade_status = ? WHERE id = ?", (novo_status, deal_id))
    conn.commit()
    conn.close()

def get_activities_for_deal(deal_id: int) -> pd.DataFrame:
    conn = sqlite3.connect(DB_NAME)
    df = pd.read_sql_query(
        "SELECT * FROM activities WHERE deal_id = ? ORDER BY concluida ASC, data_vencimento ASC",
        conn,
        params=(deal_id,)
    )
    conn.close()
    return df

def add_activity(deal_id: int, tipo: str, assunto: str, data_vencimento: str, observacao: str = ""):
    conn = sqlite3.connect(DB_NAME)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute("""
        INSERT INTO activities (deal_id, tipo, assunto, data_vencimento, concluida, observacao, data_criacao)
        VALUES (?, ?, ?, ?, 0, ?, ?)
    """, (deal_id, tipo, assunto, data_vencimento, observacao, now))
    conn.commit()
    conn.close()
    sync_deal_activity_status(deal_id)

def update_activity(activity_id: int, deal_id: int, tipo: str, assunto: str, data_vencimento: str, observacao: str = ""):
    conn = sqlite3.connect(DB_NAME)
    conn.execute("""
        UPDATE activities
        SET tipo = ?, assunto = ?, data_vencimento = ?, observacao = ?
        WHERE id = ?
    """, (tipo, assunto, data_vencimento, observacao, activity_id))
    conn.commit()
    conn.close()
    sync_deal_activity_status(deal_id)

def toggle_activity_status(activity_id: int, deal_id: int, concluida: bool):
    conn = sqlite3.connect(DB_NAME)
    conn.execute("UPDATE activities SET concluida = ? WHERE id = ?", (1 if concluida else 0, activity_id))
    conn.commit()
    conn.close()
    sync_deal_activity_status(deal_id)

def delete_activity(activity_id: int, deal_id: int):
    conn = sqlite3.connect(DB_NAME)
    conn.execute("DELETE FROM activities WHERE id = ?", (activity_id,))
    conn.commit()
    conn.close()
    sync_deal_activity_status(deal_id)

def seed_sample_data():
    conn = sqlite3.connect(DB_NAME)
    count = conn.execute("SELECT COUNT(*) FROM deals").fetchone()[0]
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
        conn.executemany("""
            INSERT INTO deals (titulo_deal, empresa, valor, stage, canal_contato, atividade_status, responsavel, setor, ultima_atualizacao)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, [(s[0], s[1], s[2], s[3], s[4], s[5], s[6], s[7], now) for s in samples])
        conn.commit()
    conn.close()

def get_all_deals(include_discarded=False) -> pd.DataFrame:
    conn = sqlite3.connect(DB_NAME)
    if include_discarded:
        df = pd.read_sql_query("SELECT * FROM deals ORDER BY id DESC", conn)
    else:
        df = pd.read_sql_query("SELECT * FROM deals WHERE descartado = 0 ORDER BY id DESC", conn)
    conn.close()
    return df

def add_deal(data: dict):
    conn = sqlite3.connect(DB_NAME)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute("""
        INSERT INTO deals (
            titulo_deal, empresa, valor, stage, canal_contato, descartado,
            atividade_status, responsavel, setor, cidade, estado,
            contato_nome, email, telefone, website, notas, ultima_atualizacao
        ) VALUES (?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        data["titulo_deal"], data["empresa"], float(data.get("valor", 0)),
        data.get("stage", "Lead Recebido"), data.get("canal_contato", "Não contactado"),
        data.get("atividade_status", "sem_atividade"), data.get("responsavel", "Nicholas"),
        data.get("setor", "Geral"), data.get("cidade", ""), data.get("estado", ""),
        data.get("contato_nome", ""), data.get("email", ""), data.get("telefone", ""),
        data.get("website", ""), data.get("notas", ""), now
    ))
    conn.commit()
    conn.close()

def update_deal(deal_id: int, data: dict):
    conn = sqlite3.connect(DB_NAME)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute("""
        UPDATE deals SET
            titulo_deal = ?, empresa = ?, valor = ?, stage = ?, canal_contato = ?,
            responsavel = ?, setor = ?,
            contato_nome = ?, email = ?, telefone = ?, website = ?, notas = ?,
            ultima_atualizacao = ?
        WHERE id = ?
    """, (
        data["titulo_deal"], data["empresa"], float(data["valor"]), data["stage"],
        data["canal_contato"], data["responsavel"], data["setor"],
        data["contato_nome"], data["email"], data["telefone"], data["website"], data["notas"],
        now, deal_id
    ))
    conn.commit()
    conn.close()

def move_deal_stage(deal_id: int, new_stage: str, canal_contato: str = None):
    conn = sqlite3.connect(DB_NAME)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if canal_contato:
        conn.execute(
            "UPDATE deals SET stage = ?, canal_contato = ?, ultima_atualizacao = ? WHERE id = ?",
            (new_stage, canal_contato, now, deal_id)
        )
    else:
        conn.execute(
            "UPDATE deals SET stage = ?, ultima_atualizacao = ? WHERE id = ?",
            (new_stage, now, deal_id)
        )
    conn.commit()
    conn.close()

def discard_deal(deal_id: int, motivo: str = ""):
    conn = sqlite3.connect(DB_NAME)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        "UPDATE deals SET descartado = 1, motivo_descarte = ?, ultima_atualizacao = ? WHERE id = ?",
        (motivo, now, deal_id)
    )
    conn.commit()
    conn.close()

def restore_deal(deal_id: int):
    conn = sqlite3.connect(DB_NAME)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        "UPDATE deals SET descartado = 0, stage = 'Lead Recebido', ultima_atualizacao = ? WHERE id = ?",
        (now, deal_id)
    )
    conn.commit()
    conn.close()

def delete_deal(deal_id: int):
    conn = sqlite3.connect(DB_NAME)
    conn.execute("DELETE FROM activities WHERE deal_id = ?", (deal_id,))
    conn.execute("DELETE FROM deals WHERE id = ?", (deal_id,))
    conn.commit()
    conn.close()

def import_batch_leads(df: pd.DataFrame) -> int:
    conn = sqlite3.connect(DB_NAME)
    existing = set(pd.read_sql_query("SELECT empresa FROM deals", conn)["empresa"].str.lower().str.strip())
    conn.close()
    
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
        })
        existing.add(empresa.lower())
        count += 1
    return count