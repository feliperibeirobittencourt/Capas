"""
Varre as 1as edicoes da colecao do clio-radar e procura candidatos de foto
de frontispicio: cruza com fotos ja capturadas pelo leiloesbr/Estante Virtual,
e busca ao vivo no Internet Archive e no Google Books.

Nao confirma nada sozinho - so acumula candidatos em data/candidatos.json
pra revisao manual no site. Resumavel: guarda em data/progresso.json quais
livros ja foram processados, entao rodar de novo so continua de onde parou
(a nao ser que data/progresso.json seja apagado).
"""
import json
import os
import re
import sys
import time
import unicodedata
from datetime import datetime, timezone

import requests

CLIO_BASE = "https://raw.githubusercontent.com/feliperibeirobittencourt/clio-radar/main/"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; capas-frontispicios/1.0)"}
PAUSA = 1.5  # segundos entre chamadas externas - seja gentil com os servidores
CANDIDATOS_PATH = "data/candidatos.json"
PROGRESSO_PATH = "data/progresso.json"


def normalizar(texto):
    texto = unicodedata.normalize("NFD", str(texto or ""))
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn")
    texto = texto.lower()
    return re.sub(r"[^a-z0-9]+", " ", texto).strip()


def eh_primeira_edicao(row):
    if row.get("first") is True:
        return True
    edicao = str(row.get("edition") or "").strip().lower()
    return edicao in ("1", "1a", "1ª")


def carregar_json_remoto(sessao, caminho):
    r = sessao.get(CLIO_BASE + caminho, headers=HEADERS, timeout=40)
    r.raise_for_status()
    return r.json()


def buscar_fotos_mercado(livro, pool):
    autor_key = normalizar(livro["author"])
    titulo_key = normalizar(livro["title"])
    prefixo = " ".join(titulo_key.split()[:3])
    achados = []
    if not prefixo:
        return achados
    for r in pool:
        if normalizar(r.get("author")) != autor_key:
            continue
        if not eh_primeira_edicao(r):
            continue
        texto = normalizar(r.get("title") or r.get("desc") or "")
        if prefixo in texto:
            achados.append({
                "fonte": r.get("auctioneer") or r.get("source") or "mercado",
                "imagem": r.get("image") or "",
                "link": r.get("link") or "",
                "desc": (r.get("desc") or r.get("title") or "")[:200],
            })
    return achados


def buscar_internet_archive(sessao, livro):
    titulo = re.sub(r"[()]", " ", livro["title"])
    query = f'title:({titulo}) AND creator:({livro["author"]})'
    url = (
        "https://archive.org/advancedsearch.php"
        f"?q={requests.utils.quote(query)}"
        "&fl[]=identifier&fl[]=title&fl[]=creator&fl[]=year"
        "&rows=5&output=json"
    )
    r = sessao.get(url, headers=HEADERS, timeout=30)
    r.raise_for_status()
    docs = r.json().get("response", {}).get("docs", [])
    achados = []
    for d in docs:
        ident = d.get("identifier")
        if not ident:
            continue
        achados.append({
            "fonte": "Internet Archive",
            "imagem": f"https://archive.org/services/img/{ident}",
            "link": f"https://archive.org/details/{ident}",
            "identificador": ident,
            "desc": " · ".join(str(x) for x in [d.get("title"), d.get("creator"), d.get("year")] if x),
        })
    return achados


def buscar_google_books(sessao, livro, api_key=None):
    q = f'intitle:{livro["title"]} inauthor:{livro["author"]}'
    url = f"https://www.googleapis.com/books/v1/volumes?q={requests.utils.quote(q)}&maxResults=5"
    if api_key:
        url += f"&key={api_key}"
    r = sessao.get(url, headers=HEADERS, timeout=30)
    r.raise_for_status()
    items = r.json().get("items", [])
    achados = []
    for it in items:
        info = it.get("volumeInfo", {})
        imagem = (info.get("imageLinks") or {}).get("thumbnail") or (info.get("imageLinks") or {}).get("smallThumbnail")
        if not imagem:
            continue
        achados.append({
            "fonte": "Google Books",
            "imagem": imagem,
            "link": info.get("previewLink") or info.get("infoLink") or "",
            "desc": " · ".join(
                str(x) for x in [info.get("title"), ", ".join(info.get("authors") or []), info.get("publishedDate")]
                if x
            ),
        })
    return achados


def carregar_lista(caminho, padrao):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return padrao


def salvar_lista(caminho, dados):
    os.makedirs(os.path.dirname(caminho) or ".", exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)


def main():
    google_key = os.environ.get("GOOGLE_BOOKS_API_KEY", "")
    limite = int(os.environ.get("LIMITE_LIVROS", "0") or "0") or None

    sessao = requests.Session()
    print("Carregando dados do clio-radar...")
    collection = carregar_json_remoto(sessao, "data/collection.json")
    current = carregar_json_remoto(sessao, "data/current.json")
    history = carregar_json_remoto(sessao, "data/history-index.json")
    estante = carregar_json_remoto(sessao, "data/estante-history.json")
    pool = [r for r in (current + history + estante) if r.get("image")]
    print(f"Pool de fotos de mercado: {len(pool)} itens")

    primeiras = [r for r in collection if eh_primeira_edicao(r)]
    primeiras.sort(key=lambda r: bool(r.get("owned")))  # nao-possuidos primeiro

    progresso = carregar_lista(PROGRESSO_PATH, {"processados": []})
    processados = set(progresso.get("processados", []))
    candidatos = carregar_lista(CANDIDATOS_PATH, [])

    pendentes = [r for r in primeiras if r["key"] not in processados]
    if limite:
        pendentes = pendentes[:limite]
    print(f"{len(primeiras)} livros de 1a edicao no total; {len(pendentes)} ainda nao processados nesta rodada")

    novos_total = 0
    for i, livro in enumerate(pendentes, 1):
        key = livro["key"]
        achados = [{**a, "bookKey": key} for a in buscar_fotos_mercado(livro, pool)]

        try:
            achados += [{**a, "bookKey": key} for a in buscar_internet_archive(sessao, livro)]
        except Exception as e:
            print(f"  [aviso] Internet Archive falhou para {livro['title']!r}: {e}", file=sys.stderr)
        time.sleep(PAUSA)

        try:
            achados += [{**a, "bookKey": key} for a in buscar_google_books(sessao, livro, google_key)]
        except Exception as e:
            print(f"  [aviso] Google Books falhou para {livro['title']!r}: {e}", file=sys.stderr)
        time.sleep(PAUSA)

        agora = datetime.now(timezone.utc).isoformat(timespec="seconds")
        for a in achados:
            a["autor"] = livro["author"]
            a["titulo"] = livro["title"]
            a["ano"] = livro.get("year")
            a["descobertoEm"] = agora
            a["id"] = f'{a["fonte"]}:{key}:{a.get("link", "")}'

        candidatos.extend(achados)
        processados.add(key)
        novos_total += len(achados)

        if i % 25 == 0 or i == len(pendentes):
            print(f"[{i}/{len(pendentes)}] processados ({novos_total} candidatos novos no total) — salvando progresso...")
            salvar_lista(CANDIDATOS_PATH, candidatos)
            salvar_lista(PROGRESSO_PATH, {
                "processados": sorted(processados),
                "atualizado_em": agora,
                "total_livros_1a_edicao": len(primeiras),
            })

    salvar_lista(CANDIDATOS_PATH, candidatos)
    salvar_lista(PROGRESSO_PATH, {
        "processados": sorted(processados),
        "atualizado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "total_livros_1a_edicao": len(primeiras),
    })
    print(f"Concluido. {novos_total} candidatos novos. {len(processados)}/{len(primeiras)} livros processados no total.")


if __name__ == "__main__":
    main()
