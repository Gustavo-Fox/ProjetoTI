"""Sistema local de chamados de TI (prefeitura). Rodar: python app_chamados.py  ->  http://127.0.0.1:5000"""
import csv, io, os, sqlite3, uuid
from datetime import date, timedelta
from flask import Flask, g, request, redirect, url_for, render_template, send_from_directory, send_file, abort, Response
from jinja2 import DictLoader
from markupsafe import Markup, escape
from werkzeug.utils import secure_filename

BASE = os.path.dirname(os.path.abspath(__file__))
DB, UP = os.path.join(BASE, "chamados.db"), os.path.join(BASE, "uploads")
os.makedirs(UP, exist_ok=True)
ORGAO = "Prefeitura Municipal"  # ajuste para o nome do seu município
STATUS = ["Aberto", "Em atendimento", "Aguardando peça/terceiro", "Aguardando solicitante", "Resolvido"]
TIPOS = ["Diagnóstico", "Atendimento remoto", "Visita técnica", "Contato com solicitante",
         "Reparo / troca de peça", "Terceiros / garantia", "Solução"]
PRIORIDADES = ["Urgente", "Alta", "Normal", "Baixa"]
PRAZOS = {"Urgente": 1, "Alta": 2, "Normal": 5, "Baixa": 10}  # prazo de atendimento em dias corridos; ajuste
EQ_TIPOS = ["Computador", "Notebook", "Monitor", "Impressora", "Roteador / Switch / AP", "Servidor / NAS",
            "Nobreak", "Telefone / ramal", "Câmera", "Outro"]
EQ_SIT = ["Em uso", "Em manutenção", "Reserva", "Baixado"]

SCHEMA = """
create table if not exists categorias(id integer primary key, nome text unique not null);
create table if not exists locais(id integer primary key, nome text unique not null, endereco text, telefone text);
create table if not exists equipamentos(id integer primary key, patrimonio text, tipo text, descricao text, serie text,
  local_id integer references locais(id), situacao text default 'Em uso', obs text);
create table if not exists chamados(id integer primary key, codigo text unique not null, criada text not null,
  categoria_id integer references categorias(id), local_id integer references locais(id),
  equipamento_id integer references equipamentos(id), descricao text, solicitante text, contato text,
  prioridade text default 'Normal', status text default 'Aberto', prazo text, resolvida text);
create table if not exists acompanhamentos(id integer primary key, chamado_id integer not null
  references chamados(id) on delete cascade, data text not null, tipo text, texto text, autor text,
  status_novo text, minutos integer);
create table if not exists visitas(id integer primary key, chamado_id integer not null
  references chamados(id) on delete cascade, prevista text not null, hora text, feita text, obs text);
create table if not exists anexos(id integer primary key, chamado_id integer not null
  references chamados(id) on delete cascade, acomp_id integer, nome text, arquivo text);
"""

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 200 * 1024 * 1024


def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
        g.db.execute("pragma foreign_keys=on")
    return g.db

@app.teardown_appcontext
def close(_):
    d = g.pop("db", None)
    if d:
        d.close()

def q(sql, a=(), one=False):
    r = db().execute(sql, a).fetchall()
    return (r[0] if r else None) if one else r

def ex(sql, a=()):
    c = db().execute(sql, a)
    db().commit()
    return c.lastrowid

def init():
    c = sqlite3.connect(DB)
    c.executescript(SCHEMA)
    if not c.execute("select 1 from categorias").fetchone():
        c.executemany("insert into categorias(nome) values(?)", [(n,) for n in (
            "Computador não liga / travando", "Lentidão", "Impressora / scanner", "Rede / Wi-Fi / Internet",
            "E-mail / contas de acesso", "Sistema de gestão / software", "Instalação de programa",
            "Backup / arquivos", "Telefonia / ramal", "Câmeras / segurança", "Cabeamento / instalação física",
            "Novo equipamento / empréstimo", "Outros")])
    if not c.execute("select 1 from locais").fetchone():
        c.executemany("insert into locais(nome) values(?)", [(n,) for n in (
            "Prefeitura - Gabinete", "Secretaria de Administração e Fazenda", "Secretaria de Saúde / UBS",
            "Secretaria de Educação", "Secretaria de Obras", "Assistência Social / CRAS", "Câmara de Vereadores")])
    c.commit()
    c.close()

def novo_codigo():
    pre = f"CH-{date.today().year}-"
    m = q("select max(codigo) m from chamados where codigo like ?", (pre + "%",), True)["m"]
    return f"{pre}{(int(m[-5:]) + 1 if m else 1):05d}"

def prazo_auto(criada, prio):
    return (date.fromisoformat(criada) + timedelta(days=PRAZOS.get(prio, 5))).isoformat()

def inteiro(v):
    try:
        return max(0, int(v))
    except (ValueError, TypeError):
        return None

def salvar_arquivos(cid, aid=None):
    for f in request.files.getlist("arquivos"):
        if f and f.filename:
            arq = uuid.uuid4().hex[:8] + "_" + (secure_filename(f.filename) or "arquivo")
            f.save(os.path.join(UP, arq))
            ex("insert into anexos(chamado_id,acomp_id,nome,arquivo) values(?,?,?,?)", (cid, aid, f.filename, arq))

def periodo():
    h = date.today()
    return request.args.get("de") or h.replace(day=1).isoformat(), request.args.get("ate") or h.isoformat()

@app.context_processor
def ctx():
    return dict(STATUS=STATUS, TIPOS=TIPOS, PRIORIDADES=PRIORIDADES, EQ_TIPOS=EQ_TIPOS, EQ_SIT=EQ_SIT,
                ORGAO=ORGAO, hoje=date.today().isoformat())

@app.template_filter("anexo")
def anexo(x):
    u, n = "/uploads/" + x["arquivo"], escape(x["nome"])
    if x["arquivo"].lower().endswith((".jpg", ".jpeg", ".png", ".gif", ".webp")):
        return Markup(f'<a href="{u}" target=_blank title="{n}"><img src="{u}" alt="{n}" '
                      f'style="height:80px;border-radius:4px;margin:4px 6px 0 0"></a>')
    return Markup(f'<a href="{u}" target=_blank>{n}</a> ')


@app.route("/")
def index():
    st = request.args.get("status", "abertos")
    cat, loc, b = request.args.get("cat", ""), request.args.get("loc", ""), request.args.get("q", "").strip()
    sql = """select d.*, c.nome cat, l.nome local, e.patrimonio, e.tipo etipo,
      (select min(prevista) from visitas v where v.chamado_id=d.id and v.feita is null) prox
      from chamados d left join categorias c on c.id=d.categoria_id left join locais l on l.id=d.local_id
      left join equipamentos e on e.id=d.equipamento_id where 1=1"""
    a = []
    if st == "abertos":
        sql += " and d.status!='Resolvido'"
    elif st:
        sql += " and d.status=?"; a.append(st)
    if cat:
        sql += " and d.categoria_id=?"; a.append(cat)
    if loc:
        sql += " and d.local_id=?"; a.append(loc)
    if b:
        sql += " and (d.codigo like ? or d.descricao like ? or d.solicitante like ? or l.nome like ? or e.patrimonio like ?)"
        a += [f"%{b}%"] * 5
    sql += """ order by (d.status='Resolvido'), case d.prioridade when 'Urgente' then 0 when 'Alta' then 1
      when 'Normal' then 2 else 3 end, d.id desc"""
    h = date.today().isoformat()
    return render_template("index", rows=q(sql, a), st=st, cat=cat, loc=loc, b=b,
        cats=q("select * from categorias order by nome"), locs=q("select * from locais order by nome"),
        abertos=q("select count(*) n from chamados where status!='Resolvido'", one=True)["n"],
        vencidos=q("select count(*) n from chamados where status!='Resolvido' and prazo<?", (h,), True)["n"],
        visitas=q("select count(*) n from visitas where feita is null and prevista<=?", (h,), True)["n"])

@app.route("/novo", methods=["GET", "POST"])
def novo():
    if request.method == "POST":
        f = request.form
        prio = f["prioridade"]
        cid = ex("""insert into chamados(codigo,criada,categoria_id,local_id,equipamento_id,descricao,solicitante,
                 contato,prioridade,prazo) values(?,?,?,?,?,?,?,?,?,?)""",
                 (novo_codigo(), f["criada"], f["categoria_id"], f["local_id"], f.get("equipamento_id") or None,
                  f["descricao"], f["solicitante"], f["contato"], prio, f.get("prazo") or prazo_auto(f["criada"], prio)))
        ex("insert into acompanhamentos(chamado_id,data,tipo,texto,status_novo) values(?,?,?,?,?)",
           (cid, f["criada"], "Abertura", "Chamado aberto.", "Aberto"))
        salvar_arquivos(cid)
        return redirect(url_for("detalhe", cid=cid))
    eq = q("select * from equipamentos where id=?", (request.args.get("eq", 0),), True)
    return render_template("novo", cats=q("select * from categorias order by nome"),
        locs=q("select * from locais order by nome"), eq_sel=eq["id"] if eq else None,
        loc_sel=eq["local_id"] if eq else None,
        eqs=q("""select e.*, l.nome local from equipamentos e left join locais l on l.id=e.local_id
                 where e.situacao!='Baixado' order by e.tipo, e.patrimonio"""))

@app.route("/c/<int:cid>")
def detalhe(cid):
    d = q("""select d.*, c.nome cat, l.nome local, l.endereco, l.telefone, e.patrimonio, e.tipo etipo,
      e.descricao edesc from chamados d left join categorias c on c.id=d.categoria_id
      left join locais l on l.id=d.local_id left join equipamentos e on e.id=d.equipamento_id
      where d.id=?""", (cid,), True) or abort(404)
    an = {}
    for x in q("select * from anexos where chamado_id=?", (cid,)):
        an.setdefault(x["acomp_id"], []).append(x)
    return render_template("detalhe", d=d, an=an,
        minutos=q("select coalesce(sum(minutos),0) m from acompanhamentos where chamado_id=?", (cid,), True)["m"],
        tl=q("select * from acompanhamentos where chamado_id=? order by data desc, id desc", (cid,)),
        vis=q("select * from visitas where chamado_id=? order by prevista, hora", (cid,)))

@app.post("/c/<int:cid>/atualizar")
def atualizar(cid):
    c = q("select criada from chamados where id=?", (cid,), True) or abort(404)
    f = request.form
    st, pr = f.get("status") or None, f.get("prioridade") or None
    aid = ex("insert into acompanhamentos(chamado_id,data,tipo,texto,autor,status_novo,minutos) values(?,?,?,?,?,?,?)",
             (cid, f["data"], f["tipo"], f["texto"], f["autor"], st, inteiro(f.get("minutos"))))
    if st:
        ex("update chamados set status=?, resolvida=? where id=?", (st, f["data"] if st == "Resolvido" else None, cid))
    if pr:
        ex("update chamados set prioridade=?, prazo=? where id=?", (pr, prazo_auto(c["criada"], pr), cid))
    salvar_arquivos(cid, aid)
    return redirect(url_for("detalhe", cid=cid))

@app.post("/c/<int:cid>/visita")
def agendar(cid):
    q("select 1 from chamados where id=?", (cid,), True) or abort(404)
    ex("insert into visitas(chamado_id,prevista,hora) values(?,?,?)", (cid, request.form["prevista"], request.form.get("hora") or None))
    return redirect(url_for("detalhe", cid=cid))

@app.post("/visita/<int:vid>/feita")
def visita_feita(vid):
    r = q("select * from visitas where id=?", (vid,), True) or abort(404)
    h, obs = date.today().isoformat(), request.form["obs"]
    ex("update visitas set feita=?, obs=? where id=?", (h, obs, vid))
    ex("insert into acompanhamentos(chamado_id,data,tipo,texto) values(?,?,?,?)", (r["chamado_id"], h, "Visita técnica", obs))
    return redirect(url_for("detalhe", cid=r["chamado_id"]))

@app.route("/agenda")
def agenda():
    return render_template("agenda", rows=q("""select v.*, d.codigo, d.solicitante, d.prioridade, l.nome local, l.endereco
      from visitas v join chamados d on d.id=v.chamado_id left join locais l on l.id=d.local_id
      where v.feita is null order by v.prevista, v.hora"""))

@app.route("/equipamentos", methods=["GET", "POST"])
def equipamentos():
    if request.method == "POST":
        f = request.form
        ex("insert into equipamentos(patrimonio,tipo,descricao,serie,local_id,obs) values(?,?,?,?,?,?)",
           (f["patrimonio"].strip(), f["tipo"], f["descricao"], f["serie"], f.get("local_id") or None, f["obs"]))
        return redirect(url_for("equipamentos"))
    b, sit = request.args.get("q", "").strip(), request.args.get("sit", "")
    sql = """select e.*, l.nome local, (select count(*) from chamados where equipamento_id=e.id) n
      from equipamentos e left join locais l on l.id=e.local_id where 1=1"""
    a = []
    if sit:
        sql += " and e.situacao=?"; a.append(sit)
    if b:
        sql += " and (e.patrimonio like ? or e.descricao like ? or e.serie like ? or e.tipo like ? or l.nome like ?)"
        a += [f"%{b}%"] * 5
    return render_template("equipamentos", rows=q(sql + " order by l.nome, e.tipo, e.patrimonio", a), b=b, sit=sit,
                           locs=q("select * from locais order by nome"))

@app.route("/e/<int:eid>")
def equipamento(eid):
    e = q("select e.*, l.nome local from equipamentos e left join locais l on l.id=e.local_id where e.id=?",
          (eid,), True) or abort(404)
    return render_template("equipamento", e=e, locs=q("select * from locais order by nome"),
        rows=q("""select d.id, d.codigo, d.criada, d.status, d.descricao, c.nome cat from chamados d
          left join categorias c on c.id=d.categoria_id where d.equipamento_id=? order by d.id desc""", (eid,)))

@app.post("/e/<int:eid>/editar")
def equipamento_editar(eid):
    f = request.form
    q("select 1 from equipamentos where id=?", (eid,), True) or abort(404)
    ex("update equipamentos set situacao=?, local_id=?, obs=? where id=?",
       (f["situacao"], f.get("local_id") or None, f["obs"], eid))
    return redirect(url_for("equipamento", eid=eid))

@app.route("/locais", methods=["GET", "POST"])
def locais():
    if request.method == "POST":
        f = request.form
        if f["nome"].strip():
            try:
                ex("insert into locais(nome,endereco,telefone) values(?,?,?)", (f["nome"].strip(), f["endereco"], f["telefone"]))
            except sqlite3.IntegrityError:
                pass
        return redirect(url_for("locais"))
    return render_template("locais", rows=q("""select l.*, (select count(*) from chamados where local_id=l.id) n,
      (select count(*) from equipamentos where local_id=l.id and situacao!='Baixado') ne from locais l order by nome"""))

@app.route("/categorias", methods=["GET", "POST"])
def categorias():
    if request.method == "POST":
        n = request.form["nome"].strip()
        if n:
            try:
                ex("insert into categorias(nome) values(?)", (n,))
            except sqlite3.IntegrityError:
                pass
        return redirect(url_for("categorias"))
    return render_template("categorias", rows=q("""select c.*, (select count(*) from chamados
      where categoria_id=c.id) n from categorias c order by nome"""))

@app.route("/relatorio")
def relatorio():
    de, ate = periodo()
    p = (de, ate)
    tm = q("select avg(julianday(resolvida)-julianday(criada)) m from chamados where resolvida between ? and ?", p, True)["m"]
    return render_template("relatorio", de=de, ate=ate, tmedio=tm,
        abertos=q("select count(*) n from chamados where criada between ? and ?", p, True)["n"],
        resolvidos=q("select count(*) n from chamados where resolvida between ? and ?", p, True)["n"],
        horas=round(q("select coalesce(sum(minutos),0) m from acompanhamentos where data between ? and ?", p, True)["m"] / 60, 1),
        porcat=q("""select coalesce(c.nome,'(sem categoria)') nome, count(*) n from chamados d
          left join categorias c on c.id=d.categoria_id where d.criada between ? and ? group by c.id order by n desc""", p),
        porloc=q("""select coalesce(l.nome,'(sem local)') nome, count(*) n from chamados d
          left join locais l on l.id=d.local_id where d.criada between ? and ? group by l.id order by n desc""", p),
        poreq=q("""select e.id, e.patrimonio, e.tipo, e.descricao, count(*) n from chamados d
          join equipamentos e on e.id=d.equipamento_id where d.criada between ? and ? group by e.id
          order by n desc limit 5""", p))

@app.route("/relatorio.csv")
def relatorio_csv():
    de, ate = periodo()
    out = io.StringIO()
    w = csv.writer(out, delimiter=";")
    w.writerow(["Código", "Recebido", "Categoria", "Local", "Solicitante", "Contato", "Equipamento", "Prioridade",
                "Status", "Prazo", "Resolvido em", "Minutos", "Descrição"])
    for r in q("""select d.*, c.nome cat, l.nome local, e.tipo etipo, e.patrimonio,
      (select coalesce(sum(minutos),0) from acompanhamentos where chamado_id=d.id) mins
      from chamados d left join categorias c on c.id=d.categoria_id left join locais l on l.id=d.local_id
      left join equipamentos e on e.id=d.equipamento_id where d.criada between ? and ? order by d.id""", (de, ate)):
        w.writerow([r["codigo"], r["criada"], r["cat"], r["local"], r["solicitante"], r["contato"],
                    f'{r["etipo"] or ""} {r["patrimonio"] or ""}'.strip(), r["prioridade"], r["status"], r["prazo"],
                    r["resolvida"], r["mins"], (r["descricao"] or "").replace("\n", " ")])
    return Response("\ufeff" + out.getvalue(), mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f"attachment; filename=chamados_{de}_{ate}.csv"})

@app.route("/backup")
def backup():
    return send_file(DB, as_attachment=True, download_name=f"chamados-{date.today().isoformat()}.db")

@app.route("/uploads/<path:nome>")
def uploads(nome):
    return send_from_directory(UP, nome)


CSS = """:root{--g:#1f5a9c;--ln:#cbd5df;--red:#b3382c;--mut:#5b6975}*{box-sizing:border-box}
body{margin:0;background:#edf1f5;color:#17222d;font:15px/1.5 "Segoe UI",system-ui,sans-serif}
header{background:#12304f;display:flex;gap:20px;align-items:center;padding:10px 24px;flex-wrap:wrap}
header a{color:#dce8f3;text-decoration:none}.logo{font-weight:700;font-size:17px;color:#fff!important}
header nav{display:flex;gap:16px;flex:1;flex-wrap:wrap}header .btn{color:#fff}main{max-width:1060px;margin:24px auto;padding:0 16px}
footer{max-width:1060px;margin:0 auto 24px;padding:0 16px}
.card{background:#fff;border:1px solid var(--ln);border-radius:6px;padding:16px;margin-bottom:16px}
h1{font-size:22px;margin:0 0 12px}h2{font-size:16px;margin:0 0 10px}a{color:var(--g)}
table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:8px;border-bottom:1px solid var(--ln);vertical-align:top}
th{font-weight:600;color:var(--mut)}label{display:block;font-size:13px;color:var(--mut);margin:8px 0 3px}
input,select,textarea{width:100%;padding:7px 9px;border:1px solid #9fb0bf;border-radius:4px;font:inherit;background:#fff}
.g{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:0 14px}
.btn,button{background:var(--g);color:#fff;border:0;border-radius:4px;padding:8px 14px;font:inherit;cursor:pointer;text-decoration:none;display:inline-block;white-space:nowrap}
.s{background:#fff!important;color:var(--g)!important;border:1px solid var(--g)}
.tag{font-size:12px;padding:2px 8px;border-radius:10px;background:#dfe8f1;color:#17222d}.tag.u{background:#f6d6d1;color:#8a2a20}
.late{color:var(--red);font-weight:600}
.tl{border-left:2px solid var(--ln);margin-left:6px;padding-left:18px}.tl>div{position:relative;margin-bottom:18px}
.tl>div:before{content:"";position:absolute;left:-25px;top:7px;width:10px;height:10px;border-radius:50%;background:var(--g)}
.mut{color:var(--mut);font-size:13px}.big{font-size:26px;font-weight:700}"""

END = "{% endblock %}"
T = {
"base": """<!doctype html><html lang=pt-BR><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Chamados de TI</title><style>""" + CSS + """</style>
<header><a class=logo href="/">Chamados de TI · {{ORGAO}}</a><nav><a href="/">Chamados</a><a href="/agenda">Agenda</a>
<a href="/equipamentos">Equipamentos</a><a href="/locais">Locais</a><a href="/categorias">Categorias</a><a href="/relatorio">Relatório</a></nav>
<a class=btn href="/novo">Novo chamado</a></header>
<main>{% block c %}{% endblock %}</main>
<footer class=mut><a href="/backup">Baixar cópia do banco de dados (backup)</a> · lembre de copiar também a pasta "uploads".</footer></html>""",

"index": """{% extends "base" %}{% block c %}<h1>Chamados</h1>
<div class=g><div class=card><div class=mut>Em aberto</div><div class=big>{{abertos}}</div></div>
<div class=card><div class=mut>Com prazo vencido</div><div class="big {{'late' if vencidos}}">{{vencidos}}</div></div>
<div class=card><div class=mut>Visitas de hoje ou atrasadas</div><div class="big {{'late' if visitas}}">{{visitas}}</div></div></div>
<form class=card><div class=g><div><label>Busca</label><input name=q value="{{b}}" placeholder="Código, solicitante, local, patrimônio, texto"></div>
<div><label>Status</label><select name=status><option value=abertos {{'selected' if st=='abertos'}}>Em aberto</option>
<option value="" {{'selected' if st==''}}>Todos</option>{% for s in STATUS %}<option {{'selected' if s==st}}>{{s}}</option>{% endfor %}</select></div>
<div><label>Categoria</label><select name=cat><option value="">Todas</option>{% for c in cats %}<option value={{c.id}} {{'selected' if c.id|string==cat}}>{{c.nome}}</option>{% endfor %}</select></div>
<div><label>Local</label><select name=loc><option value="">Todos</option>{% for l in locs %}<option value={{l.id}} {{'selected' if l.id|string==loc}}>{{l.nome}}</option>{% endfor %}</select></div></div>
<p><button>Filtrar</button></p></form>
<div class=card style="overflow:auto"><table><tr><th>Código<th>Recebido<th>Prioridade<th>Categoria<th>Local / solicitante<th>Equipamento<th>Status<th>Prazo<th>Próxima visita</tr>
{% for r in rows %}<tr><td><a href="/c/{{r.id}}">{{r.codigo}}</a><td>{{r.criada}}<td><span class="tag {{'u' if r.prioridade in ('Urgente','Alta')}}">{{r.prioridade}}</span>
<td>{{r.cat}}<td>{{r.local}}<div class=mut>{{r.solicitante}}</div>
<td>{% if r.equipamento_id %}<a href="/e/{{r.equipamento_id}}">{{r.etipo}} {{r.patrimonio or ''}}</a>{% else %}—{% endif %}
<td><span class=tag>{{r.status}}</span><td class="{{'late' if r.prazo and r.prazo<hoje and r.status!='Resolvido'}}">{{r.prazo or '—'}}
<td class="{{'late' if r.prox and r.prox<hoje}}">{{r.prox or '—'}}</tr>
{% else %}<tr><td colspan=9>Nenhum chamado encontrado. <a href="/novo">Abrir um chamado</a></tr>{% endfor %}</table></div>""" + END,

"novo": """{% extends "base" %}{% block c %}<h1>Novo chamado</h1>
<form method=post enctype=multipart/form-data><div class=card><h2>Chamado</h2><div class=g>
<div><label>Data de recebimento</label><input type=date name=criada value="{{hoje}}" required></div>
<div><label>Categoria</label><select name=categoria_id>{% for c in cats %}<option value={{c.id}}>{{c.nome}}</option>{% endfor %}</select></div>
<div><label>Prioridade</label><select name=prioridade>{% for p in PRIORIDADES %}<option {{'selected' if p=='Normal'}}>{{p}}</option>{% endfor %}</select></div>
<div><label>Prazo (vazio = automático pela prioridade)</label><input type=date name=prazo></div></div>
<label>Descrição do problema</label><textarea name=descricao rows=4 required></textarea></div>
<div class=card><h2>Solicitante e local</h2><div class=g><div><label>Solicitante</label><input name=solicitante required></div>
<div><label>Telefone / ramal / WhatsApp</label><input name=contato></div>
<div><label>Setor / unidade</label><select name=local_id required>{% for l in locs %}<option value={{l.id}} {{'selected' if l.id==loc_sel}}>{{l.nome}}</option>{% endfor %}</select></div></div>
<label>Equipamento (opcional)</label><select name=equipamento_id><option value="">Nenhum / não se aplica</option>
{% for e in eqs %}<option value={{e.id}} {{'selected' if e.id==eq_sel}}>{{e.tipo}} {{e.patrimonio or 's/ patrimônio'}} - {{e.descricao}} ({{e.local}})</option>{% endfor %}</select>
<p class=mut>Equipamento novo? Cadastre antes em <a href="/equipamentos">Equipamentos</a>.</p></div>
<div class=card><h2>Prints e documentos</h2><input type=file name=arquivos multiple></div><button>Abrir chamado</button></form>""" + END,

"detalhe": """{% extends "base" %}{% block c %}<h1>{{d.codigo}} <span class=tag>{{d.status}}</span>
<span class="tag {{'u' if d.prioridade in ('Urgente','Alta')}}">{{d.prioridade}}</span></h1>
<div class=card><div class=g><div><div class=mut>Categoria</div>{{d.cat}}</div><div><div class=mut>Recebido em</div>{{d.criada}}</div>
<div><div class=mut>Prazo</div><span class="{{'late' if d.prazo and d.prazo<hoje and d.status!='Resolvido'}}">{{d.prazo or '—'}}</span></div>
<div><div class=mut>{{'Resolvido em' if d.resolvida else 'Tempo gasto'}}</div>{{d.resolvida or ((minutos|string) + ' min')}}</div></div>
<p>{{d.descricao}}</p>
<p><b>Solicitante:</b> {{d.solicitante}} {{d.contato}}<br><b>Local:</b> {{d.local}}{% if d.endereco %} - {{d.endereco}}{% endif %}{% if d.telefone %} · {{d.telefone}}{% endif %}
{% if d.equipamento_id %}<br><b>Equipamento:</b> <a href="/e/{{d.equipamento_id}}">{{d.etipo}} {{d.patrimonio or 's/ patrimônio'}}</a> <span class=mut>{{d.edesc}}</span>{% endif %}</p>
{% for x in an.get(None, []) %}{{x|anexo}}{% endfor %}</div>
<div class=card><h2>Visitas técnicas</h2>{% for v in vis %}<div style="margin-bottom:10px">
{% if v.feita %}Realizada em {{v.feita}}: {{v.obs}}{% else %}<span class="{{'late' if v.prevista<hoje}}">Prevista para {{v.prevista}}{% if v.hora %} às {{v.hora}}{% endif %}</span>
<form method=post action="/visita/{{v.id}}/feita" style="display:flex;gap:8px;margin-top:4px"><input name=obs placeholder="O que foi feito?" required>
<button class=s>Marcar como realizada</button></form>{% endif %}</div>{% else %}<p class=mut>Nenhuma visita agendada.</p>{% endfor %}
<form method=post action="/c/{{d.id}}/visita" style="display:flex;gap:8px;max-width:440px"><input type=date name=prevista required><input type=time name=hora><button class=s>Agendar visita</button></form></div>
<div class=card><h2>Atualizar chamado</h2><form method=post action="/c/{{d.id}}/atualizar" enctype=multipart/form-data><div class=g>
<div><label>Data</label><input type=date name=data value="{{hoje}}" required></div>
<div><label>Tipo</label><select name=tipo>{% for t in TIPOS %}<option>{{t}}{% endfor %}</select></div>
<div><label>Novo status</label><select name=status><option value="">Manter ({{d.status}})</option>{% for s in STATUS %}<option>{{s}}{% endfor %}</select></div>
<div><label>Prioridade</label><select name=prioridade><option value="">Manter ({{d.prioridade}})</option>{% for p in PRIORIDADES %}<option>{{p}}{% endfor %}</select></div>
<div><label>Tempo gasto (min)</label><input type=number min=0 name=minutos></div>
<div><label>Registrado por</label><input name=autor></div></div><label>O que foi feito</label><textarea name=texto rows=3 required></textarea>
<label>Prints e documentos</label><input type=file name=arquivos multiple><p><button>Registrar atualização</button></p></form></div>
<div class=card><h2>Histórico</h2><div class=tl>{% for a in tl %}<div><b>{{a.data}}</b> · {{a.tipo}}
{% if a.status_novo %}<span class=tag>{{a.status_novo}}</span>{% endif %}{% if a.autor %} <span class=mut>por {{a.autor}}</span>{% endif %}{% if a.minutos %} <span class=mut>· {{a.minutos}} min</span>{% endif %}
<div style="white-space:pre-wrap">{{a.texto}}</div>{% for x in an.get(a.id, []) %}{{x|anexo}}{% endfor %}</div>{% endfor %}</div></div>""" + END,

"agenda": """{% extends "base" %}{% block c %}<h1>Visitas agendadas</h1><div class=card style="overflow:auto"><table>
<tr><th>Quando<th>Chamado<th>Local<th>Solicitante</tr>{% for r in rows %}<tr><td class="{{'late' if r.prevista<hoje}}">{{r.prevista}} {{r.hora or ''}}
<td><a href="/c/{{r.chamado_id}}">{{r.codigo}}</a> <span class=tag>{{r.prioridade}}</span><td>{{r.local}}<div class=mut>{{r.endereco or ''}}</div><td>{{r.solicitante}}</tr>
{% else %}<tr><td colspan=4>Nenhuma visita pendente.</tr>{% endfor %}</table></div>""" + END,

"equipamentos": """{% extends "base" %}{% block c %}<h1>Equipamentos</h1>
<form class=card><div class=g><div><label>Busca</label><input name=q value="{{b}}" placeholder="Patrimônio, modelo, série, local"></div>
<div><label>Situação</label><select name=sit><option value="">Todas</option>{% for s in EQ_SIT %}<option {{'selected' if s==sit}}>{{s}}</option>{% endfor %}</select></div></div>
<p><button>Filtrar</button></p></form>
<div class=card style="overflow:auto"><table><tr><th>Patrimônio<th>Tipo<th>Marca / modelo<th>Série<th>Local<th>Situação<th>Chamados</tr>
{% for r in rows %}<tr><td><a href="/e/{{r.id}}">{{r.patrimonio or 's/ patrimônio'}}</a><td>{{r.tipo}}<td>{{r.descricao}}<td>{{r.serie}}<td>{{r.local or '—'}}
<td><span class=tag>{{r.situacao}}</span><td>{{r.n}}</tr>{% else %}<tr><td colspan=7>Nenhum equipamento cadastrado.</tr>{% endfor %}</table></div>
<form method=post class=card><h2>Cadastrar equipamento</h2><div class=g><div><label>Nº de patrimônio</label><input name=patrimonio></div>
<div><label>Tipo</label><select name=tipo>{% for t in EQ_TIPOS %}<option>{{t}}</option>{% endfor %}</select></div>
<div><label>Marca / modelo</label><input name=descricao required></div><div><label>Nº de série</label><input name=serie></div>
<div><label>Local</label><select name=local_id><option value="">—</option>{% for l in locs %}<option value={{l.id}}>{{l.nome}}</option>{% endfor %}</select></div></div>
<label>Observações (configuração, IP, garantia...)</label><input name=obs><p><button>Cadastrar equipamento</button></p></form>""" + END,

"equipamento": """{% extends "base" %}{% block c %}<h1>{{e.tipo}} {{e.patrimonio or 's/ patrimônio'}} <span class=tag>{{e.situacao}}</span></h1>
<div class=card><div class=g><div><div class=mut>Marca / modelo</div>{{e.descricao}}</div><div><div class=mut>Nº de série</div>{{e.serie or '—'}}</div>
<div><div class=mut>Local</div>{{e.local or '—'}}</div></div>{% if e.obs %}<p>{{e.obs}}</p>{% endif %}
<p><a class=btn href="/novo?eq={{e.id}}">Abrir chamado para este equipamento</a></p></div>
<form method=post action="/e/{{e.id}}/editar" class=card><h2>Atualizar cadastro</h2><div class=g>
<div><label>Situação</label><select name=situacao>{% for s in EQ_SIT %}<option {{'selected' if s==e.situacao}}>{{s}}</option>{% endfor %}</select></div>
<div><label>Local</label><select name=local_id><option value="">—</option>{% for l in locs %}<option value={{l.id}} {{'selected' if l.id==e.local_id}}>{{l.nome}}</option>{% endfor %}</select></div></div>
<label>Observações</label><input name=obs value="{{e.obs or ''}}"><p><button>Salvar</button></p></form>
<div class=card><h2>Histórico de chamados</h2><table><tr><th>Código<th>Data<th>Categoria<th>Status<th>Problema</tr>
{% for r in rows %}<tr><td><a href="/c/{{r.id}}">{{r.codigo}}</a><td>{{r.criada}}<td>{{r.cat}}<td><span class=tag>{{r.status}}</span><td>{{r.descricao}}</tr>
{% else %}<tr><td colspan=5>Nenhum chamado para este equipamento.</tr>{% endfor %}</table></div>""" + END,

"locais": """{% extends "base" %}{% block c %}<h1>Setores e unidades</h1><div class=card style="overflow:auto"><table>
<tr><th>Nome<th>Endereço<th>Telefone<th>Equipamentos<th>Chamados</tr>
{% for r in rows %}<tr><td>{{r.nome}}<td>{{r.endereco or ''}}<td>{{r.telefone or ''}}<td>{{r.ne}}<td>{{r.n}}</tr>{% endfor %}</table></div>
<form method=post class=card><h2>Adicionar setor ou unidade</h2><div class=g><div><label>Nome</label><input name=nome required placeholder="Ex.: Escola Municipal Centro"></div>
<div><label>Endereço</label><input name=endereco></div><div><label>Telefone</label><input name=telefone></div></div>
<p><button>Adicionar</button></p></form>""" + END,

"categorias": """{% extends "base" %}{% block c %}<h1>Categorias</h1><div class=card><table><tr><th>Categoria<th>Chamados</tr>
{% for r in rows %}<tr><td>{{r.nome}}<td>{{r.n}}</tr>{% endfor %}</table></div>
<form method=post class=card style="display:flex;gap:8px"><input name=nome placeholder="Nova categoria" required><button>Adicionar categoria</button></form>""" + END,

"relatorio": """{% extends "base" %}{% block c %}<h1>Relatório</h1>
<form class=card><div class=g><div><label>De</label><input type=date name=de value="{{de}}"></div>
<div><label>Até</label><input type=date name=ate value="{{ate}}"></div></div>
<p><button>Gerar</button> <a class="btn s" href="/relatorio.csv?de={{de}}&ate={{ate}}">Exportar CSV (Excel)</a></p></form>
<div class=g><div class=card><div class=mut>Chamados abertos no período</div><div class=big>{{abertos}}</div></div>
<div class=card><div class=mut>Resolvidos no período</div><div class=big>{{resolvidos}}</div></div>
<div class=card><div class=mut>Tempo médio de resolução</div><div class=big>{{('%.1f'|format(tmedio) + ' dias') if tmedio is not none else '—'}}</div></div>
<div class=card><div class=mut>Horas de atendimento</div><div class=big>{{horas}}</div></div></div>
<div class=g><div class=card><h2>Por categoria</h2><table>{% for r in porcat %}<tr><td>{{r.nome}}<td>{{r.n}}</tr>{% else %}<tr><td>—</tr>{% endfor %}</table></div>
<div class=card><h2>Por setor / unidade</h2><table>{% for r in porloc %}<tr><td>{{r.nome}}<td>{{r.n}}</tr>{% else %}<tr><td>—</tr>{% endfor %}</table></div>
<div class=card><h2>Equipamentos com mais chamados</h2><table>{% for r in poreq %}<tr><td><a href="/e/{{r.id}}">{{r.tipo}} {{r.patrimonio or ''}}</a> <span class=mut>{{r.descricao}}</span><td>{{r.n}}</tr>{% else %}<tr><td>—</tr>{% endfor %}</table></div></div>""" + END,
}
app.jinja_env.loader = DictLoader(T)

if __name__ == "__main__":
    init()
    app.run(host="127.0.0.1", port=5000)
