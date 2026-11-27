"""Rotas de cadastros auxiliares: locais (setores/unidades) e categorias."""
from flask import Blueprint, flash, redirect, render_template, request, url_for
from ..repos import cadastros as R
from ._util import texto

bp = Blueprint("cadastros", __name__)


@bp.route("/locais", methods=["GET", "POST"])
def locais():
    if request.method == "POST":
        f = request.form
        if texto(f.get("nome")) and not R.criar_local(texto(f["nome"]), texto(f.get("endereco")), texto(f.get("telefone"))):
            flash("Já existe um local com esse nome.", "erro")
        return redirect(url_for("cadastros.locais"))
    return render_template("cadastros/locais.html", rows=R.locais_com_total())

@bp.route("/categorias", methods=["GET", "POST"])
def categorias():
    if request.method == "POST":
        if texto(request.form.get("nome")) and not R.criar_categoria(texto(request.form["nome"])):
            flash("Essa categoria já existe.", "erro")
        return redirect(url_for("cadastros.categorias"))
    return render_template("cadastros/categorias.html", rows=R.categorias_com_total())
