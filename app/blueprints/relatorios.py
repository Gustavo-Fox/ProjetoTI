"""Rotas do relatório gerencial, exportação CSV e backup."""
import csv, io
from datetime import date
from flask import Blueprint, Response, render_template, request, send_file
from ..db import get_db
from ..repos import relatorios as R
from ..services.backup import gerar_zip
from ._util import hoje_iso, iso

bp = Blueprint("relatorios", __name__)


def _periodo():
    h = date.today()
    return iso(request.args.get("de") or h.replace(day=1).isoformat()), iso(request.args.get("ate") or h.isoformat())

@bp.route("/relatorio")
def relatorio():
    de, ate = _periodo()
    return render_template("relatorios/relatorio.html", de=de, ate=ate, **R.resumo(de, ate))

@bp.route("/relatorio.csv")
def csv_chamados():
    de, ate = _periodo()
    out = io.StringIO()
    w = csv.writer(out, delimiter=";")
    w.writerow(["Código", "Recebido", "Categoria", "Local", "Solicitante", "Contato", "Equipamento", "Prioridade",
                "Status", "Prazo", "Resolvido em", "Cancelado em", "Motivo do cancelamento", "Minutos", "Descrição"])
    for r in R.linhas_csv(de, ate):
        w.writerow([r["codigo"], r["criada"], r["cat"], r["local"], r["solicitante"], r["contato"],
                    f'{r["etipo"] or ""} {r["patrimonio"] or ""}'.strip(), r["prioridade"], r["status"], r["prazo"],
                    r["resolvida"], r["cancelada"], r["motivo_cancelamento"], r["mins"],
                    (r["descricao"] or "").replace("\n", " ")])
    return Response("\ufeff" + out.getvalue(), mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f"attachment; filename=chamados_{de}_{ate}.csv"})

@bp.route("/backup")
def backup():
    return send_file(gerar_zip(get_db()), as_attachment=True, download_name=f"backup-chamados-{hoje_iso()}.zip",
                     mimetype="application/zip")
