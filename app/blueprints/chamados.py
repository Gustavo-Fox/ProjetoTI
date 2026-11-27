"""Rotas de chamados, histórico, cancelamento e visitas técnicas."""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from .. import config as C
from ..repos import anexos as anexos_repo, cadastros, chamados as R, equipamentos as eq_repo
from ..services.arquivos import processar_envio
from ._util import escolha, flash_envio, hoje_iso, inteiro, iso, texto

bp = Blueprint("chamados", __name__)


@bp.route("/")
def index():
    st = request.args.get("status", "abertos")
    cat, loc, b = request.args.get("cat", ""), request.args.get("loc", ""), request.args.get("q", "").strip()
    return render_template("chamados/index.html", rows=R.listar(st, cat, loc, b), st=st, cat=cat, loc=loc, b=b,
                           cats=cadastros.categorias(), locs=cadastros.locais(), **R.contadores(hoje_iso()))

@bp.route("/novo", methods=["GET", "POST"])
def novo():
    if request.method == "POST":
        f = request.form
        prio = escolha(f["prioridade"], C.PRIORIDADES)
        cid = R.criar(dict(
            criada=iso(f["criada"]), prazo=iso(f.get("prazo"), False), prioridade=prio,
            categoria_id=inteiro(f["categoria_id"]), local_id=inteiro(f["local_id"]),
            equipamento_id=inteiro(f.get("equipamento_id"), False), descricao=texto(f["descricao"], True),
            solicitante=texto(f["solicitante"], True), contato=texto(f.get("contato"))))
        flash_envio(*processar_envio(request.files.getlist("arquivos"), cid))
        flash("Chamado aberto.", "ok")
        return redirect(url_for("chamados.detalhe", cid=cid))
    eq = eq_repo.obter(inteiro(request.args.get("eq"), False) or 0)
    return render_template("chamados/novo.html", cats=cadastros.categorias(), locs=cadastros.locais(),
                           eqs=eq_repo.para_chamado(), eq_sel=eq["id"] if eq else None,
                           loc_sel=eq["local_id"] if eq else None)

@bp.route("/c/<int:cid>")
def detalhe(cid):
    d = R.obter(cid) or abort(404)
    return render_template("chamados/detalhe.html", d=d, an=anexos_repo.por_chamado(cid), minutos=R.minutos(cid),
                           tl=R.historico(cid), vis=R.visitas(cid), cancelado=d["status"] == C.STATUS_CANCELADO,
                           fechado=d["status"] in C.STATUS_FECHADOS)

def _chamado_ativo(cid):
    """Retorna o chamado ou volta para a tela dele se estiver cancelado."""
    d = R.obter(cid) or abort(404)
    if d["status"] == C.STATUS_CANCELADO:
        flash("Este chamado está cancelado. Reabra-o para fazer alterações.", "erro")
        return d, redirect(url_for("chamados.detalhe", cid=cid))
    return d, None

@bp.post("/c/<int:cid>/atualizar")
def atualizar(cid):
    d, volta = _chamado_ativo(cid)
    if volta:
        return volta
    f = request.form
    aid = R.registrar_atualizacao(
        cid, d["criada"], iso(f["data"]), escolha(f["tipo"], C.TIPOS), texto(f["texto"], True), texto(f.get("autor")),
        escolha(f.get("status"), C.STATUS, True), escolha(f.get("prioridade"), C.PRIORIDADES, True),
        inteiro(f.get("minutos"), False))
    flash_envio(*processar_envio(request.files.getlist("arquivos"), cid, aid))
    return redirect(url_for("chamados.detalhe", cid=cid))

@bp.post("/c/<int:cid>/cancelar")
def cancelar(cid):
    d, volta = _chamado_ativo(cid)
    if volta:
        return volta
    motivo = texto(request.form.get("motivo"))
    if d["status"] in C.STATUS_FECHADOS or len(motivo) < C.MOTIVO_MIN:
        flash(f"Informe a justificativa do cancelamento (mínimo de {C.MOTIVO_MIN} caracteres).", "erro")
    else:
        R.cancelar(cid, hoje_iso(), motivo, texto(request.form.get("autor")))
        flash("Chamado cancelado. Ele continua no sistema, com a justificativa registrada.", "ok")
    return redirect(url_for("chamados.detalhe", cid=cid))

@bp.post("/c/<int:cid>/reabrir")
def reabrir(cid):
    d = R.obter(cid) or abort(404)
    motivo = texto(request.form.get("motivo"))
    if d["status"] not in C.STATUS_FECHADOS or len(motivo) < C.MOTIVO_MIN:
        flash(f"Informe o motivo da reabertura (mínimo de {C.MOTIVO_MIN} caracteres).", "erro")
    else:
        R.reabrir(cid, hoje_iso(), motivo, texto(request.form.get("autor")))
        flash("Chamado reaberto.", "ok")
    return redirect(url_for("chamados.detalhe", cid=cid))

@bp.post("/c/<int:cid>/visita")
def agendar(cid):
    _, volta = _chamado_ativo(cid)
    if volta:
        return volta
    R.agendar_visita(cid, iso(request.form["prevista"]), texto(request.form.get("hora")) or None)
    return redirect(url_for("chamados.detalhe", cid=cid))

@bp.post("/visita/<int:vid>/feita")
def visita_feita(vid):
    v = R.obter_visita(vid) or abort(404)
    if v["cancelada"] or v["feita"]:
        abort(400, "Esta visita não está mais pendente.")
    R.concluir_visita(vid, v["chamado_id"], hoje_iso(), texto(request.form["obs"], True))
    return redirect(url_for("chamados.detalhe", cid=v["chamado_id"]))

@bp.route("/agenda")
def agenda():
    return render_template("chamados/agenda.html", rows=R.agenda())
