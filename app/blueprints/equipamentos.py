"""Rotas do inventário de equipamentos."""
from flask import Blueprint, abort, redirect, render_template, request, url_for
from .. import config as C
from ..repos import cadastros, equipamentos as R
from ._util import escolha, inteiro, texto

bp = Blueprint("equipamentos", __name__)


@bp.route("/equipamentos", methods=["GET", "POST"])
def lista():
    if request.method == "POST":
        f = request.form
        R.criar(texto(f.get("patrimonio")), escolha(f["tipo"], C.EQ_TIPOS), texto(f["descricao"], True),
                texto(f.get("serie")), inteiro(f.get("local_id"), False), texto(f.get("obs")))
        return redirect(url_for("equipamentos.lista"))
    b, sit = request.args.get("q", "").strip(), request.args.get("sit", "ativos")
    return render_template("equipamentos/lista.html", rows=R.listar(b, sit), b=b, sit=sit, locs=cadastros.locais())

@bp.route("/e/<int:eid>")
def detalhe(eid):
    e = R.obter(eid) or abort(404)
    return render_template("equipamentos/detalhe.html", e=e, locs=cadastros.locais(), rows=R.historico_chamados(eid),
                           desc=R.ultimo_descarte(eid), gerido=e["situacao"] in (C.EQ_AGUARDANDO, C.EQ_BAIXADO))

@bp.post("/e/<int:eid>/editar")
def editar(eid):
    e = R.obter(eid) or abort(404)
    f = request.form
    gerido = e["situacao"] in (C.EQ_AGUARDANDO, C.EQ_BAIXADO)  # situação controlada pelo módulo de descarte
    R.editar(eid, None if gerido else escolha(f["situacao"], C.EQ_SIT_EDITAVEIS),
             inteiro(f.get("local_id"), False), texto(f.get("obs")))
    return redirect(url_for("equipamentos.detalhe", eid=eid))
