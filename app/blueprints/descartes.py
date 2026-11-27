"""Rotas do módulo de descarte de equipamentos e do relatório em PDF."""
from flask import Blueprint, abort, flash, redirect, render_template, request, send_file, url_for
import io
from .. import config as C
from ..repos import descartes as R, equipamentos as eq_repo
from ..services.pdf import relatorio_descarte
from ._util import escolha, hoje_iso, iso, texto

bp = Blueprint("descartes", __name__)


def _ids():
    return [int(x) for x in request.form.getlist("equipamento_id") if x.isdigit()]

def _lote(did, editavel=False):
    lote = R.obter(did) or abort(404)
    if editavel and lote["status"] != C.DESC_EM_PREPARO:
        abort(400, "Este lote já foi concluído ou cancelado e não pode mais ser alterado.")
    return lote

def _volta(did):
    return redirect(url_for("descartes.detalhe", did=did))

def _cabecalho(f):
    return dict(criada=iso(f["criada"]), responsavel=texto(f["responsavel"], True),
                destino=escolha(f["destino"], C.DESC_DESTINOS), destinatario=texto(f.get("destinatario")),
                processo=texto(f.get("processo")), obs=texto(f.get("obs")))

@bp.route("/descartes")
def lista():
    return render_template("descartes/lista.html", rows=R.listar())

@bp.route("/descartes/novo", methods=["GET", "POST"])
def novo():
    if request.method == "POST":
        f = request.form
        dados = _cabecalho(f)
        dados.update(motivo=escolha(f["motivo"], C.DESC_MOTIVOS), condicao=escolha(f["condicao"], C.DESC_CONDICOES))
        did = R.criar(dados, _ids())
        flash("Lote de descarte criado.", "ok")
        return _volta(did)
    return render_template("descartes/novo.html", elegiveis=eq_repo.elegiveis_descarte())

@bp.route("/descartes/<int:did>")
def detalhe(did):
    lote = _lote(did)
    return render_template("descartes/detalhe.html", d=lote, itens=R.itens(did),
                           editavel=lote["status"] == C.DESC_EM_PREPARO, elegiveis=eq_repo.elegiveis_descarte())

@bp.post("/descartes/<int:did>/editar")
def editar(did):
    _lote(did, True)
    R.editar(did, _cabecalho(request.form))
    flash("Dados do lote atualizados.", "ok")
    return _volta(did)

@bp.post("/descartes/<int:did>/itens")
def salvar_itens(did):
    _lote(did, True)
    R.salvar_itens(did, request.form)
    flash("Itens atualizados.", "ok")
    return _volta(did)

@bp.post("/descartes/item/<int:iid>/remover")
def remover_item(iid):
    item = R.obter_item(iid) or abort(404)
    _lote(item["descarte_id"], True)
    R.remover_item(item)
    flash("Item removido do lote.", "ok")
    return _volta(item["descarte_id"])

@bp.post("/descartes/<int:did>/equipamentos")
def adicionar_equipamentos(did):
    _lote(did, True)
    f = request.form
    n = R.adicionar_equipamentos(did, _ids(), escolha(f["motivo"], C.DESC_MOTIVOS), escolha(f["condicao"], C.DESC_CONDICOES))
    flash(f"{n} equipamento(s) adicionado(s)." if n else "Nenhum equipamento selecionado.", "ok" if n else "erro")
    return _volta(did)

@bp.post("/descartes/<int:did>/manual")
def adicionar_manual(did):
    _lote(did, True)
    f = request.form
    R.adicionar_manual(did, dict(
        patrimonio=texto(f.get("patrimonio")), tipo=escolha(f["tipo"], C.EQ_TIPOS), descricao=texto(f["descricao"], True),
        serie=texto(f.get("serie")), local=texto(f.get("local")), motivo=escolha(f["motivo"], C.DESC_MOTIVOS),
        condicao=escolha(f["condicao"], C.DESC_CONDICOES)))
    flash("Item adicionado.", "ok")
    return _volta(did)

@bp.post("/descartes/<int:did>/concluir")
def concluir(did):
    _lote(did, True)
    if not R.itens(did):
        flash("Adicione pelo menos um equipamento antes de concluir.", "erro")
    else:
        R.concluir(did, iso(request.form["data"]), texto(request.form.get("processo")))
        flash("Descarte concluído. Os equipamentos do inventário foram baixados.", "ok")
    return _volta(did)

@bp.post("/descartes/<int:did>/cancelar")
def cancelar(did):
    _lote(did, True)
    motivo = texto(request.form.get("motivo"))
    if len(motivo) < C.MOTIVO_MIN:
        flash(f"Informe a justificativa do cancelamento (mínimo de {C.MOTIVO_MIN} caracteres).", "erro")
    else:
        R.cancelar(did, hoje_iso(), motivo)
        flash("Lote cancelado. Os equipamentos voltaram à situação anterior.", "ok")
    return _volta(did)

@bp.get("/descartes/<int:did>/pdf")
def pdf(did):
    lote = _lote(did)
    dados = relatorio_descarte(lote, R.itens(did))
    return send_file(io.BytesIO(dados), mimetype="application/pdf", download_name=f"descarte-{lote['codigo']}.pdf")
