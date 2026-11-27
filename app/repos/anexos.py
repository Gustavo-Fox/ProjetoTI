"""Acesso a dados: anexos."""
from ..db import q, ex


def por_chamado(cid):
    """Retorna {acomp_id (ou None): [anexos]}."""
    r = {}
    for x in q("select * from anexos where chamado_id=? order by id", (cid,)):
        r.setdefault(x["acomp_id"], []).append(x)
    return r

def obter(aid):
    return q("select * from anexos where id=?", (aid,), True)

def inserir(cid, acomp_id, nome, arquivo, tamanho, miniatura):
    return ex("insert into anexos(chamado_id,acomp_id,nome,arquivo,tamanho,miniatura) values(?,?,?,?,?,?)",
              (cid, acomp_id, nome, arquivo, tamanho, miniatura))

def trocar_arquivo(aid, nome, arquivo, tamanho, miniatura):
    ex("update anexos set nome=?, arquivo=?, tamanho=?, miniatura=? where id=?", (nome, arquivo, tamanho, miniatura, aid))

def definir_miniatura(aid, miniatura):
    ex("update anexos set miniatura=? where id=?", (miniatura, aid))

def excluir(aid):
    ex("delete from anexos where id=?", (aid,))
