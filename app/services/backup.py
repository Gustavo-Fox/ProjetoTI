"""Backup: zip com o banco (cópia consistente) e os anexos."""
import io, os, sqlite3, tempfile, zipfile
from .. import config as C


def gerar_zip(conexao):
    buf = io.BytesIO()
    with tempfile.TemporaryDirectory() as tmp:
        copia = os.path.join(tmp, "chamados.db")
        destino = sqlite3.connect(copia)
        conexao.backup(destino)
        destino.close()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(copia, "chamados.db")
            for raiz, pastas, arquivos in os.walk(C.UPLOAD_DIR):
                pastas[:] = [p for p in pastas if p != "miniaturas"]  # miniaturas são recriadas sozinhas
                for a in arquivos:
                    caminho = os.path.join(raiz, a)
                    z.write(caminho, os.path.join("uploads", os.path.relpath(caminho, C.UPLOAD_DIR)))
    buf.seek(0)
    return buf
