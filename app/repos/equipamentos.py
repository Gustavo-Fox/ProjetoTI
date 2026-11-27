"""Acesso a dados: inventário de equipamentos."""
from ..db import q, ex


def listar(busca, situacao):
    sql = """select e.*, l.nome local, (select count(*) from chamados where equipamento_id=e.id) n
      from equipamentos e left join locais l on l.id=e.local_id where 1=1"""
    a = []
    if situacao == "ativos":
        sql += " and e.situacao!='Baixado'"
    elif situacao:
        sql += " and e.situacao=?"; a.append(situacao)
    if busca:
        sql += " and (e.patrimonio like ? or e.descricao like ? or e.serie like ? or e.tipo like ? or l.nome like ?)"
        a += [f"%{busca}%"] * 5
    return q(sql + " order by l.nome, e.tipo, e.patrimonio", a)

def obter(eid):
    return q("select e.*, l.nome local from equipamentos e left join locais l on l.id=e.local_id where e.id=?", (eid,), True)

def criar(patrimonio, tipo, descricao, serie, local_id, obs):
    return ex("insert into equipamentos(patrimonio,tipo,descricao,serie,local_id,obs) values(?,?,?,?,?,?)",
              (patrimonio, tipo, descricao, serie, local_id, obs))

def editar(eid, situacao, local_id, obs):
    """situacao=None mantém a situação atual (usado quando ela é gerida pelo módulo de descarte)."""
    if situacao:
        ex("update equipamentos set situacao=?, local_id=?, obs=? where id=?", (situacao, local_id, obs, eid))
    else:
        ex("update equipamentos set local_id=?, obs=? where id=?", (local_id, obs, eid))

def para_chamado():
    return q("""select e.*, l.nome local from equipamentos e left join locais l on l.id=e.local_id
                where e.situacao!='Baixado' order by e.tipo, e.patrimonio""")

def elegiveis_descarte():
    return q("""select e.*, l.nome local from equipamentos e left join locais l on l.id=e.local_id
                where e.situacao not in ('Baixado','Aguardando descarte') order by e.tipo, e.patrimonio""")

def historico_chamados(eid):
    return q("""select d.id, d.codigo, d.criada, d.status, d.descricao, c.nome cat from chamados d
      left join categorias c on c.id=d.categoria_id where d.equipamento_id=? order by d.id desc""", (eid,))

def ultimo_descarte(eid):
    return q("""select d.id, d.codigo, d.status from descarte_itens i join descartes d on d.id=i.descarte_id
      where i.equipamento_id=? order by i.id desc limit 1""", (eid,), True)
