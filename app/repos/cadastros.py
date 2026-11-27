"""Acesso a dados: categorias e locais (setores/unidades)."""
import sqlite3
from ..db import q, ex


def categorias():
    return q("select * from categorias order by nome")

def categorias_com_total():
    return q("select c.*, (select count(*) from chamados where categoria_id=c.id) n from categorias c order by nome")

def criar_categoria(nome):
    try:
        ex("insert into categorias(nome) values(?)", (nome,))
        return True
    except sqlite3.IntegrityError:
        return False

def locais():
    return q("select * from locais order by nome")

def locais_com_total():
    return q("""select l.*, (select count(*) from chamados where local_id=l.id) n,
      (select count(*) from equipamentos where local_id=l.id and situacao!='Baixado') ne from locais l order by nome""")

def criar_local(nome, endereco, telefone):
    try:
        ex("insert into locais(nome,endereco,telefone) values(?,?,?)", (nome, endereco, telefone))
        return True
    except sqlite3.IntegrityError:
        return False
