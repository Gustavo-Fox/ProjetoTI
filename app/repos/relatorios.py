"""Acesso a dados: relatório gerencial de chamados."""
from ..db import q


def resumo(de, ate):
    p = (de, ate)
    tm = q("select avg(julianday(resolvida)-julianday(criada)) m from chamados where resolvida between ? and ?", p, True)["m"]
    minutos = q("select coalesce(sum(minutos),0) m from acompanhamentos where data between ? and ?", p, True)["m"]
    return dict(
        tmedio=tm, horas=round(minutos / 60, 1),
        abertos=q("select count(*) n from chamados where criada between ? and ? and status!='Cancelado'", p, True)["n"],
        resolvidos=q("select count(*) n from chamados where resolvida between ? and ?", p, True)["n"],
        cancelados=q("select count(*) n from chamados where cancelada between ? and ?", p, True)["n"],
        porcat=q("""select coalesce(c.nome,'(sem categoria)') nome, count(*) n from chamados d
          left join categorias c on c.id=d.categoria_id where d.criada between ? and ? and d.status!='Cancelado'
          group by c.id order by n desc""", p),
        porloc=q("""select coalesce(l.nome,'(sem local)') nome, count(*) n from chamados d
          left join locais l on l.id=d.local_id where d.criada between ? and ? and d.status!='Cancelado'
          group by l.id order by n desc""", p),
        poreq=q("""select e.id, e.patrimonio, e.tipo, e.descricao, count(*) n from chamados d
          join equipamentos e on e.id=d.equipamento_id where d.criada between ? and ? and d.status!='Cancelado'
          group by e.id order by n desc limit 5""", p))

def linhas_csv(de, ate):
    return q("""select d.*, c.nome cat, l.nome local, e.tipo etipo, e.patrimonio,
      (select coalesce(sum(minutos),0) from acompanhamentos where chamado_id=d.id) mins
      from chamados d left join categorias c on c.id=d.categoria_id left join locais l on l.id=d.local_id
      left join equipamentos e on e.id=d.equipamento_id where d.criada between ? and ? order by d.id""", (de, ate))
