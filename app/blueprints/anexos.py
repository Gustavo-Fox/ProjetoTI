"""Rotas de anexos: download, miniatura, adicionar, remover e substituir."""
import os
from flask import Blueprint, abort, flash, redirect, request, send_from_directory, url_for
from .. import config as C
from .. import eh_imagem
from ..repos import anexos as R, chamados as chamados_repo
from ..services import arquivos
from ._util import flash_envio, hoje_iso

bp = Blueprint("anexos", __name__)


def _anexo(aid):
    return R.obter(aid) or abort(404)

def _volta(cid):
    return redirect(url_for("chamados.detalhe", cid=cid))

@bp.get("/anexos/<int:aid>/arquivo")
def arquivo(aid):
    x = _anexo(aid)
    return send_from_directory(C.UPLOAD_DIR, x["arquivo"], as_attachment=not eh_imagem(x["arquivo"]),
                               download_name=x["nome"])

@bp.get("/anexos/<int:aid>/miniatura")
def miniatura(aid):
    x = _anexo(aid)
    mini = x["miniatura"]
    if not mini or not os.path.exists(os.path.join(C.THUMB_DIR, mini)):  # anexos antigos: cria na hora
        mini = arquivos.criar_miniatura(x["arquivo"])
        if not mini:
            abort(404)
        R.definir_miniatura(aid, mini)
    return send_from_directory(C.THUMB_DIR, mini)

@bp.post("/chamados/<int:cid>/anexos")
def adicionar(cid):
    chamados_repo.obter(cid) or abort(404)
    flash_envio(*arquivos.processar_envio(request.files.getlist("arquivos"), cid))
    return _volta(cid)

@bp.post("/anexos/<int:aid>/remover")
def remover(aid):
    x = _anexo(aid)
    R.excluir(aid)
    arquivos.apagar_do_disco(x["arquivo"], x["miniatura"])
    chamados_repo.registrar_nota(x["chamado_id"], hoje_iso(), "Anexo removido", f"Anexo \"{x['nome']}\" foi removido.")
    flash("Anexo removido.", "ok")
    return _volta(x["chamado_id"])

@bp.post("/anexos/<int:aid>/substituir")
def substituir(aid):
    x = _anexo(aid)
    f = request.files.get("arquivo")
    if not f or not f.filename:
        flash("Escolha o novo arquivo.", "erro")
        return _volta(x["chamado_id"])
    try:
        novo = arquivos.substituir(x, f)
    except arquivos.ArquivoInvalido as e:
        flash(str(e), "erro")
    else:
        chamados_repo.registrar_nota(x["chamado_id"], hoje_iso(), "Anexo substituído",
                                     f"\"{x['nome']}\" foi substituído por \"{novo['nome']}\".")
        flash("Anexo substituído.", "ok")
    return _volta(x["chamado_id"])
