"""
Leitura de anexos do bot de avanço.

Extrai texto de documentos, código, notebooks e apresentações; de planilhas e bases
de dados lê SÓ a estrutura (colunas e quantidade de linhas), nunca os valores (LGPD).
Nada é gravado em disco: o arquivo é lido em memória e descartado.
"""
from __future__ import annotations

import base64
import csv
import hashlib
import io
import json
import re
import zipfile
from dataclasses import dataclass, field

MAX_FILES = 5
MAX_BYTES = 15 * 1024 * 1024          # por arquivo (igual a server.maxUploadSize)
MAX_CHARS_FILE = 20_000               # texto enviado ao bot por arquivo
MAX_CHARS_TOTAL = 60_000              # texto total por mensagem
MAX_IMAGE_BYTES = 4 * 1024 * 1024

TEXT_EXT = {
    "py", "ipynb", "sql", "r", "scala", "java", "js", "ts", "tsx", "jsx", "sh", "bash", "ps1", "go", "rs", "c", "cpp", "h",
    "cs", "rb", "php", "kt", "swift", "m", "jl", "md", "txt", "rst", "log", "yaml", "yml", "toml", "ini", "cfg", "conf",
    "json", "xml", "html", "htm", "css", "dockerfile", "tf", "hcl", "env.example", "gitignore", "makefile", "tex",
}
TABLE_EXT = {"csv", "tsv", "xlsx", "xlsm", "xls", "parquet", "feather", "orc", "avro", "dta", "sav", "pkl", "pickle"}
IMAGE_EXT = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "gif": "image/gif", "webp": "image/webp"}

_REDACT = [
    (re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b"), "[CPF removido]"),
    (re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}\b"), "[CNPJ removido]"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[e-mail removido]"),
    (re.compile(r"(?:\+?55\s?)?\(?\d{2}\)?\s?9?\d{4}-?\d{4}\b"), "[telefone removido]"),
    (re.compile(r"(?i)(api[_-]?key|token|secret|senha|password)\s*[:=]\s*\S+"), r"\1=[removido]"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S), "[chave privada removida]"),
]


def redact(text: str) -> str:
    for rx, rep in _REDACT:
        text = rx.sub(rep, text)
    return text


@dataclass
class Anexo:
    nome: str
    tipo: str
    tamanho: int
    sha8: str
    texto: str = ""
    resumo_local: str = ""
    imagem: tuple[str, str] | None = None   # (media_type, base64)
    avisos: list[str] = field(default_factory=list)

    @property
    def marcador(self) -> str:
        """Identificador gravado como evidência na planilha."""
        return f"anexo:{self.nome[:100]}#{self.sha8}"


def _ext(nome: str) -> str:
    n = nome.lower()
    if n in ("dockerfile", "makefile"):
        return n
    return n.rsplit(".", 1)[-1] if "." in n else ""


def _decode(raw: bytes) -> str:
    for enc in ("utf-8", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _pdf(raw: bytes) -> tuple[str, str]:
    from pypdf import PdfReader
    r = PdfReader(io.BytesIO(raw))
    pages = [(p.extract_text() or "") for p in r.pages[:60]]
    txt = "\n\n".join(f"[pág. {i + 1}]\n{t}" for i, t in enumerate(pages) if t.strip())
    return txt, f"PDF, {len(r.pages)} página(s)"


def _docx(raw: bytes) -> tuple[str, str]:
    import docx
    d = docx.Document(io.BytesIO(raw))
    parts = [p.text for p in d.paragraphs if p.text.strip()]
    for t in d.tables:
        for row in t.rows[:50]:
            parts.append(" | ".join(c.text.strip() for c in row.cells))
    return "\n".join(parts), f"Word, {len(d.paragraphs)} parágrafo(s), {len(d.tables)} tabela(s)"


def _pptx(raw: bytes) -> tuple[str, str]:
    from pptx import Presentation
    p = Presentation(io.BytesIO(raw))
    out = []
    for i, s in enumerate(p.slides, 1):
        txt = [sh.text_frame.text for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.strip()]
        if txt:
            out.append(f"[slide {i}] " + " / ".join(txt))
    return "\n".join(out), f"PowerPoint, {len(p.slides)} slide(s)"


def _ipynb(raw: bytes) -> tuple[str, str]:
    nb = json.loads(_decode(raw))
    cells = nb.get("cells", [])
    out = []
    for c in cells:
        src = "".join(c.get("source", [])) if isinstance(c.get("source"), list) else str(c.get("source", ""))
        if src.strip():
            out.append(f"[{c.get('cell_type', 'cell')}]\n{src}")
    n_code = sum(1 for c in cells if c.get("cell_type") == "code")
    return "\n\n".join(out), f"notebook, {len(cells)} célula(s) ({n_code} de código; saídas ignoradas)"


def _tabela(raw: bytes, ext: str) -> tuple[str, str]:
    """Só estrutura: nomes de colunas e contagem de linhas. Nenhum valor."""
    if ext in ("csv", "tsv"):
        txt = _decode(raw)
        dialect_delim = "\t" if ext == "tsv" else (";" if txt[:2000].count(";") > txt[:2000].count(",") else ",")
        rows = csv.reader(io.StringIO(txt), delimiter=dialect_delim)
        header = next(rows, [])
        n = sum(1 for _ in rows)
        return f"Colunas ({len(header)}): {', '.join(header[:200])}", f"tabela {ext.upper()}, {n} linha(s), {len(header)} coluna(s)"
    if ext in ("xlsx", "xlsm"):
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
        out = []
        for ws in wb.worksheets[:20]:
            header = next(ws.iter_rows(min_row=1, max_row=1, values_only=True), ())
            out.append(f"aba '{ws.title}': ~{ws.max_row} linha(s); colunas: " + ", ".join(str(h) for h in header if h is not None)[:2000])
        return "\n".join(out), f"Excel, {len(wb.worksheets)} aba(s)"
    if ext == "parquet":
        import pyarrow.parquet as pq
        f = pq.ParquetFile(io.BytesIO(raw))
        schema = ", ".join(f"{n}: {t}" for n, t in zip(f.schema_arrow.names, f.schema_arrow.types))
        return f"Esquema: {schema[:4000]}", f"Parquet, {f.metadata.num_rows} linha(s), {f.metadata.num_columns} coluna(s)"
    return "", f"arquivo de dados .{ext} (conteúdo não lido)"


def _zip(raw: bytes) -> tuple[str, str]:
    z = zipfile.ZipFile(io.BytesIO(raw))
    names = z.namelist()
    return "Conteúdo do ZIP:\n" + "\n".join(names[:300]), f"ZIP com {len(names)} arquivo(s) (só a lista de nomes)"


def ler(uploaded, com_imagem: bool) -> Anexo:
    nome = getattr(uploaded, "name", "arquivo")
    raw = uploaded.getvalue()
    a = Anexo(nome=nome, tipo="", tamanho=len(raw), sha8=hashlib.sha256(raw).hexdigest()[:8])
    if len(raw) > MAX_BYTES:
        a.tipo, a.resumo_local = "grande demais", f"{len(raw) / 1e6:.1f} MB (limite {MAX_BYTES // 1024 // 1024} MB)"
        a.avisos.append("arquivo acima do limite: só nome e tamanho foram registrados")
        return a
    ext = _ext(nome)
    try:
        if ext == "pdf":
            a.texto, a.resumo_local = _pdf(raw)
            a.tipo = "pdf"
            if not a.texto.strip():
                a.avisos.append("PDF sem texto (provavelmente escaneado)")
        elif ext == "docx":
            a.texto, a.resumo_local = _docx(raw); a.tipo = "docx"
        elif ext == "pptx":
            a.texto, a.resumo_local = _pptx(raw); a.tipo = "pptx"
        elif ext == "ipynb":
            a.texto, a.resumo_local = _ipynb(raw); a.tipo = "notebook"
        elif ext in TABLE_EXT:
            a.texto, a.resumo_local = _tabela(raw, ext); a.tipo = "dados"
            a.avisos.append("dados tabulares: li só a estrutura, nenhum valor (LGPD)")
        elif ext == "zip":
            a.texto, a.resumo_local = _zip(raw); a.tipo = "zip"
        elif ext in IMAGE_EXT:
            a.tipo, a.resumo_local = "imagem", f"imagem {ext.upper()}, {len(raw) / 1024:.0f} KB"
            if com_imagem and len(raw) <= MAX_IMAGE_BYTES:
                a.imagem = (IMAGE_EXT[ext], base64.b64encode(raw).decode())
            else:
                a.avisos.append("imagem não analisada (modo por comandos ou acima de 4 MB)")
        elif ext in TEXT_EXT or ext == "" or raw[:4000].isascii():
            txt = _decode(raw)
            a.texto, a.tipo = txt, "código/texto"
            a.resumo_local = f"{ext or 'texto'}, {txt.count(chr(10)) + 1} linha(s)"
        else:
            a.tipo, a.resumo_local = "binário", f".{ext}, {len(raw) / 1024:.0f} KB (conteúdo não lido)"
    except Exception as ex:  # arquivo corrompido ou formato inesperado
        a.tipo = a.tipo or ext or "desconhecido"
        a.resumo_local = f"não consegui ler o conteúdo ({type(ex).__name__})"
    a.texto = redact(a.texto)[:MAX_CHARS_FILE]
    return a


def ler_todos(files, com_imagem: bool) -> tuple[list[Anexo], list[str]]:
    avisos = []
    files = list(files or [])
    if len(files) > MAX_FILES:
        avisos.append(f"Li só os {MAX_FILES} primeiros anexos (limite por mensagem).")
        files = files[:MAX_FILES]
    out, total = [], 0
    for f in files:
        a = ler(f, com_imagem)
        if total + len(a.texto) > MAX_CHARS_TOTAL:
            a.texto = a.texto[: max(0, MAX_CHARS_TOTAL - total)]
            a.avisos.append("texto cortado pelo limite total da mensagem")
        total += len(a.texto)
        out.append(a)
    return out, avisos


def bloco_texto(anexos: list[Anexo]) -> str:
    partes = []
    for a in anexos:
        partes.append(f"=== ANEXO {a.marcador} | {a.resumo_local}"
                      + (f" | avisos: {'; '.join(a.avisos)}" if a.avisos else "") + " ===\n" + (a.texto or "(sem texto extraído)"))
    return "\n\n".join(partes)


def linha_chat(anexos: list[Anexo]) -> str:
    return "\n".join(f"📎 {a.nome} · {a.resumo_local}" + (f" · {'; '.join(a.avisos)}" if a.avisos else "") for a in anexos)
