"""Conexão com o SQLite, helpers de consulta, criação do esquema e migrações."""
import os, shutil, sqlite3
from datetime import date
from flask import g
from . import config as C

SCHEMA = """
create table if not exists categorias(id integer primary key, nome text unique not null);
create table if not exists locais(id integer primary key, nome text unique not null, endereco text, telefone text);
create table if not exists equipamentos(id integer primary key, patrimonio text, tipo text, descricao text, serie text,
  local_id integer references locais(id), situacao text default 'Em uso', obs text);
create table if not exists chamados(id integer primary key, codigo text unique not null, criada text not null,
  categoria_id integer references categorias(id), local_id integer references locais(id),
  equipamento_id integer references equipamentos(id), descricao text, solicitante text, contato text,
  prioridade text default 'Normal', status text default 'Aberto', prazo text, resolvida text,
  cancelada text, motivo_cancelamento text, cancelado_por text);
create table if not exists acompanhamentos(id integer primary key, chamado_id integer not null
  references chamados(id) on delete cascade, data text not null, tipo text, texto text, autor text,
  status_novo text, minutos integer);
create table if not exists visitas(id integer primary key, chamado_id integer not null
  references chamados(id) on delete cascade, prevista text not null, hora text, feita text, obs text,
  cancelada integer default 0);
create table if not exists anexos(id integer primary key, chamado_id integer not null
  references chamados(id) on delete cascade, acomp_id integer, nome text, arquivo text,
  tamanho integer, miniatura text);
create table if not exists descartes(id integer primary key, codigo text unique not null, criada text not null,
  responsavel text, destino text, destinatario text, processo text, obs text,
  status text default 'Em preparo', concluida text, cancelada text, motivo_cancelamento text);
create table if not exists descarte_itens(id integer primary key, descarte_id integer not null
  references descartes(id) on delete cascade, equipamento_id integer references equipamentos(id),
  patrimonio text, tipo text, descricao text, serie text, local text, motivo text, condicao text,
  sit_anterior text);
create index if not exists ix_chamados_status on chamados(status);
create index if not exists ix_acomp_chamado on acompanhamentos(chamado_id);
create index if not exists ix_anexos_chamado on anexos(chamado_id);
create index if not exists ix_visitas_chamado on visitas(chamado_id);
create index if not exists ix_ditens_descarte on descarte_itens(descarte_id);
"""

# Colunas adicionadas depois da primeira versão: aplicadas em bancos antigos.
COLUNAS_NOVAS = [
    ("chamados", "cancelada", "text"), ("chamados", "motivo_cancelamento", "text"),
    ("chamados", "cancelado_por", "text"), ("visitas", "cancelada", "integer default 0"),
    ("anexos", "tamanho", "integer"), ("anexos", "miniatura", "text"),
]


# ---------- acesso durante uma requisição ----------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(C.DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("pragma foreign_keys=on")
    return g.db

def close_db(_=None):
    d = g.pop("db", None)
    if d:
        d.close()

def q(sql, a=(), one=False):
    r = get_db().execute(sql, a).fetchall()
    return (r[0] if r else None) if one else r

def ex(sql, a=(), commit=True):
    """Executa uma escrita. Use commit=False em operações de vários passos e chame commit() no fim."""
    c = get_db().execute(sql, a)
    if commit:
        get_db().commit()
    return c.lastrowid

def commit():
    get_db().commit()

def proximo_codigo(tabela, prefixo, largura):
    """Gera PREFIXO-ANO-0001 sequencial por ano."""
    pre = f"{prefixo}-{date.today().year}-"
    m = q(f"select max(codigo) m from {tabela} where codigo like ?", (pre + "%",), True)["m"]
    return f"{pre}{(int(m.rsplit('-', 1)[1]) + 1 if m else 1):0{largura}d}"


# ---------- inicialização ----------
def _migrar_arquivos_antigos():
    """Versão anterior guardava chamados.db e uploads/ ao lado do script; move para dados/."""
    os.makedirs(C.DATA_DIR, exist_ok=True)
    velho_db, velho_up = os.path.join(C.ROOT, "chamados.db"), os.path.join(C.ROOT, "uploads")
    if os.path.exists(velho_db) and not os.path.exists(C.DB_PATH):
        shutil.move(velho_db, C.DB_PATH)
    if os.path.isdir(velho_up) and not os.path.exists(C.UPLOAD_DIR):
        shutil.move(velho_up, C.UPLOAD_DIR)

def init_db():
    _migrar_arquivos_antigos()
    os.makedirs(C.UPLOAD_DIR, exist_ok=True)
    os.makedirs(C.THUMB_DIR, exist_ok=True)
    c = sqlite3.connect(C.DB_PATH)
    c.executescript(SCHEMA)
    for tabela, col, ddl in COLUNAS_NOVAS:
        if col not in {r[1] for r in c.execute(f"pragma table_info({tabela})")}:
            c.execute(f"alter table {tabela} add column {col} {ddl}")
    for i, arq in c.execute("select id, arquivo from anexos where tamanho is null").fetchall():
        p = os.path.join(C.UPLOAD_DIR, arq)
        c.execute("update anexos set tamanho=? where id=?", (os.path.getsize(p) if os.path.exists(p) else 0, i))
    if not c.execute("select 1 from categorias").fetchone():
        c.executemany("insert into categorias(nome) values(?)", [(n,) for n in (
            "Computador não liga / travando", "Lentidão", "Impressora / scanner", "Rede / Wi-Fi / Internet",
            "E-mail / contas de acesso", "Sistema de gestão / software", "Instalação de programa",
            "Backup / arquivos", "Telefonia / ramal", "Câmeras / segurança", "Cabeamento / instalação física",
            "Novo equipamento / empréstimo", "Outros")])
    if not c.execute("select 1 from locais").fetchone():
        c.executemany("insert into locais(nome) values(?)", [(n,) for n in (
            "Prefeitura - Gabinete", "Secretaria de Administração e Fazenda", "Secretaria de Saúde / UBS",
            "Secretaria de Educação", "Secretaria de Obras", "Assistência Social / CRAS", "Câmara de Vereadores")])
    c.commit()
    c.close()
