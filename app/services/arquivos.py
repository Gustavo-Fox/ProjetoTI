"""Validação, gravação, miniaturas e remoção de anexos."""
import os, uuid
from PIL import Image, ImageOps
from werkzeug.utils import secure_filename
from .. import config as C
from ..repos import anexos as repo


class ArquivoInvalido(Exception):
    pass

OLE = bytes.fromhex("D0CF11E0A1B11AE1")


def extensao(nome):
    return os.path.splitext(nome or "")[1].lower().lstrip(".")

def validar(f):
    """Confere extensão, tamanho e conteúdo. Retorna o tamanho em bytes ou levanta ArquivoInvalido."""
    nome, ext = f.filename or "", extensao(f.filename)
    if ext not in C.TIPOS_ARQUIVO:
        raise ArquivoInvalido(f"'{nome}': tipo não permitido. Aceitos: {', '.join(sorted(C.TIPOS_ARQUIVO))}.")
    limite, cat = C.TIPOS_ARQUIVO[ext]
    f.stream.seek(0, os.SEEK_END)
    tamanho = f.stream.tell()
    f.stream.seek(0)
    if tamanho == 0:
        raise ArquivoInvalido(f"'{nome}': arquivo vazio.")
    if tamanho > limite:
        raise ArquivoInvalido(f"'{nome}': passa do limite de {limite // C.MB} MB para arquivos .{ext}.")
    cab = f.stream.read(4096)
    f.stream.seek(0)
    if cat == "imagem":
        try:
            with Image.open(f.stream) as im:
                im.verify()
        except Exception:
            raise ArquivoInvalido(f"'{nome}': imagem inválida ou corrompida.")
        finally:
            f.stream.seek(0)
    elif (cat == "pdf" and not cab.startswith(b"%PDF")) or (cat == "zip" and not cab.startswith(b"PK")) \
            or (cat == "ole" and not cab.startswith(OLE)) or (cat == "texto" and b"\x00" in cab):
        raise ArquivoInvalido(f"'{nome}': o conteúdo não corresponde à extensão .{ext}.")
    return tamanho

def caminho(arquivo):
    return os.path.join(C.UPLOAD_DIR, arquivo)

def criar_miniatura(arquivo):
    """Gera miniatura JPEG em uploads/miniaturas. Retorna o nome do arquivo ou None se não for possível."""
    try:
        with Image.open(caminho(arquivo)) as im:
            im = ImageOps.exif_transpose(im).convert("RGBA")
            im.thumbnail((C.MINIATURA_PX, C.MINIATURA_PX))
            fundo = Image.new("RGB", im.size, "white")
            fundo.paste(im, mask=im.split()[3])
        nome = arquivo + ".jpg"
        fundo.save(os.path.join(C.THUMB_DIR, nome), "JPEG", quality=80)
        return nome
    except Exception:
        return None

def _gravar(f):
    """Valida e grava um arquivo. Retorna dict com nome, arquivo, tamanho, miniatura."""
    tamanho = validar(f)
    arq = uuid.uuid4().hex[:8] + "_" + (secure_filename(f.filename) or "arquivo." + extensao(f.filename))
    f.save(caminho(arq))
    mini = criar_miniatura(arq) if C.TIPOS_ARQUIVO[extensao(f.filename)][1] == "imagem" else None
    return dict(nome=f.filename, arquivo=arq, tamanho=tamanho, miniatura=mini)

def apagar_do_disco(arquivo, miniatura=None):
    for p in (caminho(arquivo), os.path.join(C.THUMB_DIR, miniatura or arquivo + ".jpg")):
        try:
            os.remove(p)
        except OSError:
            pass

def processar_envio(arquivos, chamado_id, acomp_id=None):
    """Salva uma lista de uploads. Retorna (qtde_salvos, [mensagens de erro]). Arquivos com problema são pulados."""
    arquivos = [f for f in arquivos if f and f.filename]
    erros, salvos = [], 0
    if len(arquivos) > C.MAX_ARQUIVOS_POR_ENVIO:
        erros.append(f"Máximo de {C.MAX_ARQUIVOS_POR_ENVIO} arquivos por envio; os demais foram ignorados.")
        arquivos = arquivos[:C.MAX_ARQUIVOS_POR_ENVIO]
    for f in arquivos:
        try:
            repo.inserir(chamado_id, acomp_id, **_gravar(f))
            salvos += 1
        except ArquivoInvalido as e:
            erros.append(str(e))
    return salvos, erros

def substituir(anexo, f):
    """Troca o arquivo de um anexo mantendo o registro. Levanta ArquivoInvalido se o novo for inválido."""
    novo = _gravar(f)
    repo.trocar_arquivo(anexo["id"], **novo)
    apagar_do_disco(anexo["arquivo"], anexo["miniatura"])
    return novo
