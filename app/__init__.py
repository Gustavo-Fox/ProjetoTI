"""Fábrica da aplicação: configura, registra blueprints, filtros e tratamento de erros."""
from datetime import date
from flask import Flask, render_template
from . import config as C
from .db import close_db, init_db
from .security import chave_secreta, init_security


def br(v):
    """2026-11-27 -> 27/11/2026"""
    if not v:
        return ""
    try:
        return date.fromisoformat(str(v)[:10]).strftime("%d/%m/%Y")
    except ValueError:
        return v

def tam(n):
    if not n:
        return ""
    for un in ("B", "KB", "MB"):
        if n < 1024 or un == "MB":
            return f"{n:.0f} {un}" if un == "B" else f"{n:.1f} {un}"
        n /= 1024

def eh_imagem(nome):
    return (nome or "").lower().endswith(tuple("." + e for e in C.EXT_IMAGEM))


def create_app():
    init_db()
    app = Flask(__name__)
    app.secret_key = chave_secreta()
    app.config["MAX_CONTENT_LENGTH"] = C.MAX_ENVIO_TOTAL
    app.teardown_appcontext(close_db)
    init_security(app)

    app.jinja_env.filters.update(br=br, tam=tam, eh_imagem=eh_imagem)

    @app.context_processor
    def contexto():
        return dict(STATUS=C.STATUS, STATUS_FILTRO=C.STATUS_FILTRO, TIPOS=C.TIPOS, PRIORIDADES=C.PRIORIDADES,
                    EQ_TIPOS=C.EQ_TIPOS, EQ_SIT=C.EQ_SIT, EQ_SIT_EDITAVEIS=C.EQ_SIT_EDITAVEIS,
                    EQ_GERIDOS=(C.EQ_AGUARDANDO, C.EQ_BAIXADO), ORGAO=C.ORGAO, MOTIVO_MIN=C.MOTIVO_MIN,
                    DESC_DESTINOS=C.DESC_DESTINOS, DESC_MOTIVOS=C.DESC_MOTIVOS, DESC_CONDICOES=C.DESC_CONDICOES,
                    EM_PREPARO=C.DESC_EM_PREPARO, ACEITOS=", ".join(sorted(C.TIPOS_ARQUIVO)),
                    hoje=date.today().isoformat())

    from .blueprints import anexos, cadastros, chamados, descartes, equipamentos, relatorios
    for m in (chamados, anexos, equipamentos, descartes, cadastros, relatorios):
        app.register_blueprint(m.bp)

    def erro(e):
        msg = {413: f"O envio ultrapassa o limite de {C.MAX_ENVIO_TOTAL // C.MB} MB. Envie menos arquivos por vez."}.get(
            e.code, getattr(e, "description", "Erro"))
        return render_template("erro.html", codigo=e.code, msg=msg), e.code
    for cod in (400, 404, 413):
        app.register_error_handler(cod, erro)
    return app
