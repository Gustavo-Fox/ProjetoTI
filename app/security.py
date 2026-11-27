"""Proteção CSRF simples (token na sessão) e cabeçalhos de segurança."""
import os, secrets
from flask import abort, request, session
from markupsafe import Markup
from . import config as C


def chave_secreta():
    """Chave persistente (gerada na primeira execução) para assinar a sessão."""
    if not os.path.exists(C.SECRET_FILE):
        with open(C.SECRET_FILE, "w") as f:
            f.write(secrets.token_hex(32))
    with open(C.SECRET_FILE) as f:
        return f.read().strip()

def token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_hex(16)
    return session["_csrf"]

def campo_csrf():
    return Markup(f'<input type=hidden name=_csrf value="{token()}">')

def init_security(app):
    @app.before_request
    def verificar_csrf():
        if request.method == "POST":
            esperado = session.get("_csrf", "")
            if not esperado or not secrets.compare_digest(request.form.get("_csrf", ""), esperado):
                abort(400, "Sessão expirada ou formulário inválido. Recarregue a página e tente de novo.")

    @app.after_request
    def cabecalhos(r):
        r.headers["X-Content-Type-Options"] = "nosniff"
        r.headers["X-Frame-Options"] = "SAMEORIGIN"
        return r

    app.jinja_env.globals["csrf"] = campo_csrf
