"""Acesso a dados e regras: lotes de descarte de equipamentos.
Cada item guarda uma cópia (snapshot) dos dados do equipamento, para o relatório não mudar depois."""
from .. import config as C
from ..db import q, ex, commit, proximo_codigo


def listar():
    return q("""select d.*, (select count(*) from descarte_itens where descarte_id=d.id) n
                from descartes d order by d.id desc""")

def obter(did):
    return q("select * from descartes where id=?", (did,), True)

def itens(did):
    return q("select * from descarte_itens where descarte_id=? order by id", (did,))

def obter_item(iid):
    return q("select * from descarte_itens where id=?", (iid,), True)

def _inserir_equipamento(did, eid, motivo, condicao):
    e = q("""select e.*, l.nome local from equipamentos e left join locais l on l.id=e.local_id
             where e.id=? and e.situacao not in ('Baixado','Aguardando descarte')""", (eid,), True)
    if not e:
        return False
    ex("""insert into descarte_itens(descarte_id,equipamento_id,patrimonio,tipo,descricao,serie,local,motivo,condicao,
       sit_anterior) values(?,?,?,?,?,?,?,?,?,?)""",
       (did, eid, e["patrimonio"], e["tipo"], e["descricao"], e["serie"], e["local"], motivo, condicao, e["situacao"]),
       commit=False)
    ex("update equipamentos set situacao=? where id=?", (C.EQ_AGUARDANDO, eid), commit=False)
    return True

def criar(f, equipamento_ids):
    did = ex("""insert into descartes(codigo,criada,responsavel,destino,destinatario,processo,obs)
             values(?,?,?,?,?,?,?)""",
             (proximo_codigo("descartes", "DESC", 4), f["criada"], f["responsavel"], f["destino"], f["destinatario"],
              f["processo"], f["obs"]), commit=False)
    for eid in equipamento_ids:
        _inserir_equipamento(did, eid, f["motivo"], f["condicao"])
    commit()
    return did

def adicionar_equipamentos(did, equipamento_ids, motivo, condicao):
    n = sum(_inserir_equipamento(did, eid, motivo, condicao) for eid in equipamento_ids)
    commit()
    return n

def adicionar_manual(did, f):
    ex("""insert into descarte_itens(descarte_id,patrimonio,tipo,descricao,serie,local,motivo,condicao)
       values(?,?,?,?,?,?,?,?)""",
       (did, f["patrimonio"], f["tipo"], f["descricao"], f["serie"], f["local"], f["motivo"], f["condicao"]))

def _restaurar(item):
    if item["equipamento_id"]:
        ex("update equipamentos set situacao=? where id=? and situacao=?",
           (item["sit_anterior"] or "Em uso", item["equipamento_id"], C.EQ_AGUARDANDO), commit=False)

def remover_item(item):
    _restaurar(item)
    ex("delete from descarte_itens where id=?", (item["id"],), commit=False)
    commit()

def salvar_itens(did, form):
    """Atualiza motivo e condição de cada item a partir dos campos motivo_<id> e condicao_<id>."""
    for it in itens(did):
        m, c = form.get(f"motivo_{it['id']}"), form.get(f"condicao_{it['id']}")
        if m in C.DESC_MOTIVOS and c in C.DESC_CONDICOES:
            ex("update descarte_itens set motivo=?, condicao=? where id=?", (m, c, it["id"]), commit=False)
    commit()

def editar(did, f):
    ex("update descartes set criada=?, responsavel=?, destino=?, destinatario=?, processo=?, obs=? where id=?",
       (f["criada"], f["responsavel"], f["destino"], f["destinatario"], f["processo"], f["obs"], did))

def concluir(did, data, processo):
    ex("update descartes set status=?, concluida=?, processo=coalesce(nullif(?, ''), processo) where id=?",
       (C.DESC_CONCLUIDO, data, processo, did), commit=False)
    ex("""update equipamentos set situacao=? where id in
       (select equipamento_id from descarte_itens where descarte_id=? and equipamento_id is not null)""",
       (C.EQ_BAIXADO, did), commit=False)
    commit()

def cancelar(did, data, motivo):
    for it in itens(did):
        _restaurar(it)
    ex("update descartes set status=?, cancelada=?, motivo_cancelamento=? where id=?",
       (C.DESC_CANCELADO, data, motivo, did), commit=False)
    commit()
