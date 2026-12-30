import math
import re
import unicodedata
from collections import Counter
from pathlib import Path

from sqlalchemy import delete, select

from . import db
from .config import REPO_ROOT, settings
from .db import Chunk, Document

LOCALES_ROOT = REPO_ROOT / "src" / "i18n" / "locales"
LOCALE_FILES = ("hero", "about", "contact", "services")

CHUNK_SIZE = 500
CHUNK_OVERLAP = 100

COMPANY_FACTS = {
    "es": (
        "IGA Importaciones LLC se dedica a las adquisiciones estratégicas (strategic sourcing) y a la "
        "gestión de capital de adquisición (acquisition capital management) con una cadena de suministro "
        "directa. Trabajamos sin intermediarios, con liquidez directa y pagos en tiempo y forma "
        "garantizados: puntualidad del 100%, tiempos de respuesta menores a 24 horas (< 24h) y decisiones "
        "directas sin burocracia.\n\n"
        "Nuestros 4 servicios principales son: Compra de productos (adquirimos productos de proveedores "
        "verificados con volúmenes recurrentes y condiciones claras), Relaciones a largo plazo "
        "(colaboraciones sostenibles basadas en la transparencia, puntualidad y beneficio mutuo), "
        "Cumplimiento y protección de marca (políticas de precios MAP y distribución autorizada), y "
        "Negociación justa (acuerdos ágiles, pagos puntuales y trato directo sin intermediarios).\n\n"
        "Contacto directo de IGA Importaciones LLC: correo electrónico idaisel@igaimportaciones.com y "
        "WhatsApp +13056902553. Si eres proveedor o distribuidor y quieres colaborar, escríbenos por "
        "email o WhatsApp para conversar sobre tu catálogo o proyecto."
    ),
    "en": (
        "IGA Importaciones LLC specializes in strategic sourcing and acquisition capital management "
        "with a direct supply chain. We work with no intermediaries, direct liquidity, and guaranteed "
        "on-time payments: 100% punctuality, response times under 24 hours (< 24h), and direct "
        "decisions without bureaucracy.\n\n"
        "Our 4 core services are: Purchase of products (we acquire products from verified suppliers "
        "with recurring volumes and clear conditions), Long-term relationships (sustainable "
        "collaborations based on transparency, punctuality, and mutual benefit), Brand compliance and "
        "protection (MAP pricing policies and authorized distribution standards), and Fair Negotiation "
        "(streamlined agreements, timely payment terms, and direct communication without intermediaries).\n\n"
        "Direct contact for IGA Importaciones LLC: email idaisel@igaimportaciones.com and WhatsApp "
        "+13056902553. If you are a supplier or distributor looking to collaborate, reach out by "
        "email or WhatsApp to discuss your catalog or project."
    ),
}

COMPANY_TITLES = {
    "es": "Perfil de empresa y contacto de IGA Importaciones LLC",
    "en": "Company profile and contact for IGA Importaciones LLC",
}

_STOPWORDS = {
    # Spanish function words and conversational fillers
    "a", "al", "algo", "como", "con", "contra", "cual", "cuales", "cuando", "de", "del",
    "donde", "el", "ella", "ellas", "ellos", "en", "entre", "era", "es", "esa", "esas",
    "ese", "esos", "esta", "estan", "estas", "este", "estos", "fue", "ha", "hay", "hace",
    "hacen", "la", "las", "le", "les", "lo", "los", "mas", "me", "mi", "mis", "mucho",
    "muy", "ni", "no", "nos", "o", "ofrece", "ofrecen", "para", "pero", "por", "puedo",
    "pueden", "que", "quien", "quienes", "se", "ser", "si", "sin", "sobre", "son", "su",
    "sus", "tambien", "te", "tiene", "tienen", "tu", "un", "una", "unas", "unos", "usted",
    "ustedes", "y", "ya", "yo",
    # English function words and conversational fillers
    "a", "about", "after", "all", "also", "an", "and", "any", "are", "as", "at", "be",
    "because", "been", "before", "being", "between", "both", "but", "by", "can", "could",
    "do", "does", "doing", "for", "from", "had", "has", "have", "having", "her", "here",
    "hers", "herself", "him", "himself", "his", "how", "i", "if", "in", "into", "is", "it",
    "its", "itself", "just", "may", "me", "more", "most", "much", "my", "myself", "no",
    "nor", "not", "now", "of", "off", "on", "once", "only", "or", "other", "our", "ours",
    "ourselves", "out", "over", "own", "per", "please", "provide", "provides", "same",
    "she", "should", "so", "some", "such", "than", "that", "the", "their", "theirs",
    "them", "themselves", "then", "there", "these", "they", "this", "those", "through",
    "to", "too", "under", "until", "up", "upon", "us", "very", "was", "we", "were", "what",
    "when", "where", "which", "while", "who", "whom", "why", "will", "with", "within",
    "without", "would", "you", "your", "yours", "yourself", "yourselves", "offer",
    "offers", "tell", "give", "show",
}


def _normalize(text: str) -> str:
    return (
        unicodedata.normalize("NFKD", text)
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower()
    )


def _stem(token: str) -> str:
    if len(token) > 6 and token.endswith("ciones"):
        return token[:-5] + "cion"
    if len(token) > 4 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
        return token[:-1]
    return token


def _tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", _normalize(text))
    return [_stem(w) for w in words if len(w) > 1 and w not in _STOPWORDS]


def parse_markdown(raw: str, fallback_title: str) -> tuple[str, str]:
    """Strip simple YAML frontmatter and return (title, body)."""
    text = raw.lstrip("\ufeff")
    meta: dict[str, str] = {}
    body = text
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        end_idx = None
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                end_idx = i
                break
        if end_idx is not None:
            for line in lines[1:end_idx]:
                if ":" in line:
                    key, value = line.split(":", 1)
                    meta[key.strip()] = value.strip().strip('"').strip("'")
            body = "\n".join(lines[end_idx + 1 :]).strip()
    title = meta.get("title") or fallback_title
    return title, body.strip()


def _window_split(text: str, chunk_size: int, overlap: int) -> list[str]:
    """Split on word boundaries with character overlap for oversized text blocks."""
    pieces: list[str] = []
    n = len(text)
    start = 0
    while start < n:
        end = min(start + chunk_size, n)
        if end < n:
            min_break = min(n - 1, start + max(1, (chunk_size - overlap) // 2))
            space = text.rfind(" ", min_break, end)
            if space != -1:
                end = space
        piece = text[start:end].strip()
        if piece:
            pieces.append(piece)
        if end >= n:
            break
        nxt = max(end - overlap, start + 1)
        space = text.find(" ", nxt, end)
        if space != -1:
            nxt = space + 1
        start = min(nxt, end)
    return pieces


def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Pack paragraphs into ~chunk_size chunks, splitting oversized paragraphs on word boundaries."""
    paragraphs = [
        " ".join(p.split())
        for p in re.split(r"\n\s*\n", text)
        if p.strip()
    ]
    if not paragraphs:
        return []

    chunks: list[str] = []
    current = ""
    for para in paragraphs:
        pieces = (
            [para]
            if len(para) <= chunk_size
            else _window_split(para, chunk_size, overlap)
        )
        for piece in pieces:
            candidate = f"{current}\n\n{piece}" if current else piece
            if current and len(candidate) > chunk_size:
                chunks.append(current)
                tail = current[max(0, len(current) - overlap) :]
                first_space = tail.find(" ")
                carry = tail[first_space + 1 :].strip() if first_space != -1 else ""
                merged = f"{carry}\n\n{piece}" if carry else piece
                current = merged if len(merged) <= chunk_size else piece
            else:
                current = candidate
    if current:
        chunks.append(current)
    return chunks


def extract_locale_strings(locale_dir: Path) -> list[str]:
    strings: list[str] = []
    seen: set[str] = set()
    for stem in LOCALE_FILES:
        file_path = locale_dir / f"{stem}.ts"
        if not file_path.is_file():
            continue
        raw = file_path.read_text(encoding="utf-8")
        for match in re.findall(r"""["']([^"']+)["']""", raw):
            value = match.strip()
            if len(value) >= 4 and value not in seen:
                seen.add(value)
                strings.append(value)
    return strings


def _source_key(path: Path) -> str:
    resolved = path.resolve()
    try:
        return str(resolved.relative_to(REPO_ROOT))
    except ValueError:
        return str(resolved)


def _upsert_source(
    session,
    source_path: str,
    language: str,
    title: str,
    content: str,
    chunk_texts: list[str],
) -> None:
    doc = session.scalars(
        select(Document).where(
            Document.source_path == source_path,
            Document.language == language,
        )
    ).first()
    if doc is None:
        doc = Document(
            source_path=source_path,
            language=language,
            title=title,
            content=content,
        )
        session.add(doc)
        session.flush()
    else:
        doc.title = title
        doc.content = content
        session.execute(delete(Chunk).where(Chunk.document_id == doc.id))

    for piece in chunk_texts:
        session.add(Chunk(document_id=doc.id, language=language, text=piece))


def seed_knowledge_base() -> None:
    """Idempotently ingest service markdown and company profile/contact copy into SQLite."""
    db.init_db()
    content_root = Path(settings.content_root)

    with db.SessionLocal() as session:
        for language in ("es", "en"):
            lang_dir = content_root / language
            if lang_dir.is_dir():
                for md_path in sorted(lang_dir.glob("*.md")):
                    raw = md_path.read_text(encoding="utf-8")
                    title, body = parse_markdown(raw, md_path.stem)
                    pieces = chunk_text(body)
                    if not pieces:
                        continue
                    service_label = "Servicio" if language == "es" else "Service"
                    _upsert_source(
                        session,
                        source_path=_source_key(md_path),
                        language=language,
                        title=title,
                        content=body,
                        chunk_texts=[
                            f"{service_label} de IGA Importaciones LLC - {title}: {piece}"
                            if language == "es"
                            else f"{service_label} of IGA Importaciones LLC - {title}: {piece}"
                            for piece in pieces
                        ],
                    )

            facts = COMPANY_FACTS[language]
            locale_strings = extract_locale_strings(LOCALES_ROOT / language)
            profile_content = facts
            if locale_strings:
                copy_label = "Textos del sitio" if language == "es" else "Site copy"
                profile_content = f"{facts}\n\n{copy_label}: {'. '.join(locale_strings)}."
            _upsert_source(
                session,
                source_path=f"src/i18n/locales/{language}/company-profile",
                language=language,
                title=COMPANY_TITLES[language],
                content=profile_content,
                chunk_texts=[
                    f"{COMPANY_TITLES[language]}: {piece}"
                    for piece in chunk_text(profile_content)
                ],
            )

        session.commit()


def search_chunks(query: str, language: str, top_k: int = 4) -> list[str]:
    """Deterministic lexical retrieval with accent-normalized tokens, IDF, and title boost."""
    query_tokens = _tokenize(query)
    if not query_tokens or top_k <= 0:
        return []

    with db.SessionLocal() as session:
        rows = session.execute(
            select(Chunk.id, Chunk.language, Chunk.text, Document.title).join(
                Document, Chunk.document_id == Document.id
            )
        ).all()

    if not rows:
        return []

    doc_counters: list[tuple[int, str, str, Counter[str], set[str]]] = []
    document_freq: Counter[str] = Counter()
    for chunk_id, chunk_lang, text, title in rows:
        counts = Counter(_tokenize(text))
        title_set = set(_tokenize(title or ""))
        doc_counters.append((chunk_id, chunk_lang, text, counts, title_set))
        for token in set(counts) | title_set:
            document_freq[token] += 1

    total_docs = len(doc_counters)
    query_counts = Counter(query_tokens)
    idf = {
        token: math.log((total_docs + 1) / (document_freq.get(token, 0) + 1)) + 1.0
        for token in query_counts
    }

    primary: list[tuple[float, int, str]] = []
    secondary: list[tuple[float, int, str]] = []
    for chunk_id, chunk_lang, text, counts, title_set in doc_counters:
        score = 0.0
        for token in query_counts:
            if token in counts:
                score += idf[token] * (1.0 + math.log(counts[token]))
            if token in title_set:
                score += 1.5 * idf[token]
        if score > 0:
            entry = (score, -chunk_id, text)
            if chunk_lang == language:
                primary.append(entry)
            else:
                secondary.append(entry)

    primary.sort(reverse=True)
    secondary.sort(reverse=True)

    results = [text for _, _, text in primary[:top_k]]
    if len(results) < top_k:
        remaining = top_k - len(results)
        results.extend(text for _, _, text in secondary[:remaining])
    return results
