"""Acesso a dados e regras: chamados, atualizações (histórico) e visitas técnicas."""
from datetime import date, timedelta
from .. import config as C
from ..db import q, ex, commit, proximo_codigo

FECHADOS = "(" + ",".join(f"'{s}'" for s in C.STATUS_FECHADOS) + ")"


def prazo_auto(criada, prio):
    return (date.fromisoformat(criada) + timedelta(days=C.PRAZOS.get(prio, 5))).isoformat()

def listar(status, cat, loc, busca):
    sql = f"""select d.*, c.nome cat, l.nome local, e.patrimonio, e.tipo etipo,
      (select min(prevista) from visitas v where v.chamado_id=d.id and v.feita is null and v.cancelada=0) prox
      from chamados d left join categorias c on c.id=d.categoria_id left join locais l on l.id=d.local_id
      left join equipamentos e on e.id=d.equipamento_id where 1=1"""
    a = []
    if status == "abertos":
        sql += f" and d.status not in {FECHADOS}"
    elif status:
        sql += " and d.status=?"; a.append(status)
    if cat:
        sql += " and d.categoria_id=?"; a.append(cat)
    if loc:
        sql += " and d.local_id=?"; a.append(loc)
    if busca:
        sql += " and (d.codigo like ? or d.descricao like ? or d.solicitante like ? or l.nome like ? or e.patrimonio like ?)"
        a += [f"%{busca}%"] * 5
    sql += f""" order by (d.status in {FECHADOS}), case d.prioridade when 'Urgente' then 0 when 'Alta' then 1
      when 'Normal' then 2 else 3 end, d.id desc"""
    return q(sql, a)

def contadores(hoje):
    return dict(
        abertos=q(f"select count(*) n from chamados where status not in {FECHADOS}", one=True)["n"],
        vencidos=q(f"select count(*) n from chamados where status not in {FECHADOS} and prazo<?", (hoje,), True)["n"],
        visitas=q("select count(*) n from visitas where feita is null and cancelada=0 and prevista<=?", (hoje,), True)["n"])

def obter(cid):
    return q("""select d.*, c.nome cat, l.nome local, l.endereco, l.telefone, e.patrimonio, e.tipo etipo,
      e.descricao edesc from chamados d left join categorias c on c.id=d.categoria_id
      left join locais l on l.id=d.local_id left join equipamentos e on e.id=d.equipamento_id
      where d.id=?""", (cid,), True)

def criar(f):
    prio = f["prioridade"]
    cid = ex("""insert into chamados(codigo,criada,categoria_id,local_id,equipamento_id,descricao,solicitante,
             contato,prioridade,prazo) values(?,?,?,?,?,?,?,?,?,?)""",
             (proximo_codigo("chamados", "CH", 5), f["criada"], f["categoria_id"], f["local_id"],
              f.get("equipamento_id") or None, f["descricao"], f["solicitante"], f["contato"], prio,
              f.get("prazo") or prazo_auto(f["criada"], prio)), commit=False)
    ex("insert into acompanhamentos(chamado_id,data,tipo,texto,status_novo) values(?,?,?,?,?)",
       (cid, f["criada"], "Abertura", "Chamado aberto.", "Aberto"), commit=False)
    commit()
    return cid

def registrar_atualizacao(cid, criada, data, tipo, texto, autor, status, prioridade, minutos):
    aid = ex("insert into acompanhamentos(chamado_id,data,tipo,texto,autor,status_novo,minutos) values(?,?,?,?,?,?,?)",
             (cid, data, tipo, texto, autor, status, minutos), commit=False)
    if status:
        ex("update chamados set status=?, resolvida=? where id=?", (status, data if status == "Resolvido" else None, cid), commit=False)
    if prioridade:
        ex("update chamados set prioridade=?, prazo=? where id=?", (prioridade, prazo_auto(criada, prioridade), cid), commit=False)
    commit()
    return aid

def cancelar(cid, data, motivo, autor):
    """Cancela sem apagar: guarda data, motivo e autor, registra no histórico e cancela as visitas pendentes."""
    ex("update chamados set status=?, cancelada=?, motivo_cancelamento=?, cancelado_por=? where id=?",
       (C.STATUS_CANCELADO, data, motivo, autor, cid), commit=False)
    ex("update visitas set cancelada=1 where chamado_id=? and feita is null", (cid,), commit=False)
    ex("insert into acompanhamentos(chamado_id,data,tipo,texto,autor,status_novo) values(?,?,?,?,?,?)",
       (cid, data, "Cancelamento", motivo, autor, C.STATUS_CANCELADO), commit=False)
    commit()

def reabrir(cid, data, texto, autor):
    ex("""update chamados set status='Aberto', resolvida=null, cancelada=null, motivo_cancelamento=null,
       cancelado_por=null where id=?""", (cid,), commit=False)
    ex("insert into acompanhamentos(chamado_id,data,tipo,texto,autor,status_novo) values(?,?,?,?,?,?)",
       (cid, data, "Reabertura", texto, autor, "Aberto"), commit=False)
    commit()

def registrar_nota(cid, data, tipo, texto):
    """Registro automático no histórico (ex.: anexo removido ou substituído)."""
    ex("insert into acompanhamentos(chamado_id,data,tipo,texto) values(?,?,?,?)", (cid, data, tipo, texto))

def historico(cid):
    return q("select * from acompanhamentos where chamado_id=? order by data desc, id desc", (cid,))

def minutos(cid):
    return q("select coalesce(sum(minutos),0) m from acompanhamentos where chamado_id=?", (cid,), True)["m"]

# ---- visitas ----
def visitas(cid):
    return q("select * from visitas where chamado_id=? order by prevista, hora", (cid,))

def agendar_visita(cid, prevista, hora):
    ex("insert into visitas(chamado_id,prevista,hora) values(?,?,?)", (cid, prevista, hora))

def obter_visita(vid):
    return q("select * from visitas where id=?", (vid,), True)

def concluir_visita(vid, cid, hoje, obs):
    ex("update visitas set feita=?, obs=? where id=?", (hoje, obs, vid), commit=False)
    ex("insert into acompanhamentos(chamado_id,data,tipo,texto) values(?,?,?,?)", (cid, hoje, "Visita técnica", obs), commit=False)
    commit()

def agenda():
    return q("""select v.*, d.codigo, d.solicitante, d.prioridade, l.nome local, l.endereco
      from visitas v join chamados d on d.id=v.chamado_id left join locais l on l.id=d.local_id
      where v.feita is null and v.cancelada=0 order by v.prevista, v.hora""")
