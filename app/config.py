"""Configurações e constantes do sistema. Ajuste aqui o que for específico do seu município."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.environ.get("CHAMADOS_DADOS", os.path.join(ROOT, "dados"))
DB_PATH = os.path.join(DATA_DIR, "chamados.db")
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
THUMB_DIR = os.path.join(UPLOAD_DIR, "miniaturas")
SECRET_FILE = os.path.join(DATA_DIR, "secret.key")

ORGAO = "Prefeitura Municipal"            # nome exibido no topo e nos relatórios
SETOR = "Setor de Tecnologia da Informação"  # aparece no cabeçalho dos PDFs

# ---- Chamados ----
STATUS = ["Aberto", "Em atendimento", "Aguardando peça/terceiro", "Aguardando solicitante", "Resolvido"]
STATUS_CANCELADO = "Cancelado"
STATUS_FILTRO = STATUS + [STATUS_CANCELADO]
STATUS_FECHADOS = ("Resolvido", STATUS_CANCELADO)
TIPOS = ["Diagnóstico", "Atendimento remoto", "Visita técnica", "Contato com solicitante",
         "Reparo / troca de peça", "Terceiros / garantia", "Solução"]
PRIORIDADES = ["Urgente", "Alta", "Normal", "Baixa"]
PRAZOS = {"Urgente": 1, "Alta": 2, "Normal": 5, "Baixa": 10}  # dias corridos
MOTIVO_MIN = 10  # tamanho mínimo da justificativa de cancelamento/reabertura

# ---- Equipamentos ----
EQ_TIPOS = ["Computador", "Notebook", "Monitor", "Impressora", "Roteador / Switch / AP", "Servidor / NAS",
            "Nobreak", "Telefone / ramal", "Câmera", "Outro"]
EQ_SIT_EDITAVEIS = ["Em uso", "Em manutenção", "Reserva"]
EQ_AGUARDANDO = "Aguardando descarte"   # gerenciado pelo módulo de descarte
EQ_BAIXADO = "Baixado"                  # gerenciado pelo módulo de descarte
EQ_SIT = EQ_SIT_EDITAVEIS + [EQ_AGUARDANDO, EQ_BAIXADO]

# ---- Descarte ----
DESC_EM_PREPARO, DESC_CONCLUIDO, DESC_CANCELADO = "Em preparo", "Concluído", "Cancelado"
DESC_DESTINOS = ["Reciclagem / logística reversa", "Empresa de descarte licenciada", "Doação",
                 "Leilão / alienação", "Devolução ao fornecedor", "Outro"]
DESC_MOTIVOS = ["Obsoleto", "Defeito sem conserto viável", "Danificado", "Fim da vida útil",
                "Canibalizado (peças aproveitadas)", "Outro"]
DESC_CONDICOES = ["Funcionando", "Com defeito", "Sem condições de uso", "Incompleto (faltam peças)"]

# ---- Anexos ----
MB = 1024 * 1024
# extensão -> (limite por arquivo em bytes, categoria de verificação do conteúdo)
TIPOS_ARQUIVO = {
    "jpg": (10 * MB, "imagem"), "jpeg": (10 * MB, "imagem"), "png": (10 * MB, "imagem"),
    "gif": (10 * MB, "imagem"), "webp": (10 * MB, "imagem"),
    "pdf": (20 * MB, "pdf"),
    "doc": (20 * MB, "ole"), "xls": (20 * MB, "ole"),
    "docx": (20 * MB, "zip"), "xlsx": (20 * MB, "zip"), "odt": (20 * MB, "zip"), "ods": (20 * MB, "zip"),
    "txt": (5 * MB, "texto"), "log": (5 * MB, "texto"), "csv": (5 * MB, "texto"),
    "zip": (30 * MB, "zip"),
}
EXT_IMAGEM = tuple(e for e, (_, c) in TIPOS_ARQUIVO.items() if c == "imagem")
MAX_ARQUIVOS_POR_ENVIO = 10
MAX_ENVIO_TOTAL = 120 * MB   # limite de uma requisição inteira
MINIATURA_PX = 240
