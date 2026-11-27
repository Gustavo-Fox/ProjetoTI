"""Validações e utilitários compartilhados pelas rotas."""
from datetime import date
from flask import abort, flash


def hoje_iso():
    return date.today().isoformat()

def iso(valor, obrigatorio=True):
    valor = (valor or "").strip()
    if not valor:
        if obrigatorio:
            abort(400, "Data obrigatória.")
        return None
    try:
        date.fromisoformat(valor)
    except ValueError:
        abort(400, "Data inválida.")
    return valor

def escolha(valor, opcoes, opcional=False):
    if not valor and opcional:
        return None
    if valor not in opcoes:
        abort(400, "Opção inválida no formulário.")
    return valor

def inteiro(valor, obrigatorio=True):
    try:
        return int(valor)
    except (TypeError, ValueError):
        if obrigatorio:
            abort(400, "Valor numérico inválido.")
        return None

def texto(valor, obrigatorio=False):
    valor = (valor or "").strip()
    if obrigatorio and not valor:
        abort(400, "Preencha todos os campos obrigatórios.")
    return valor

def flash_envio(salvos, erros):
    for e in erros:
        flash(e, "erro")
    if salvos:
        flash(f"{salvos} anexo(s) adicionado(s).", "ok")
