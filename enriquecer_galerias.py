"""
Passa pelos candidatos de mercado (leiloes/Estante Virtual) já salvos em
data/candidatos.json e busca a galeria completa de fotos de cada lote
(visitando a página do lote, não só a foto única já capturada na varredura
do leiloesbr) - o frontispicio quase nunca eh a primeira foto (normalmente
capa/lombada), entao precisamos de todas as fotos, nao so a primeira.

Resumavel: só processa quem ainda não tem o campo 'imagens' (plural).
"""
import json
import os
import re
import sys
import time

import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; capas-frontispicios/1.0)"}
PAUSA = 1.2
CANDIDATOS_PATH = "data/candidatos.json"

RE_IMG_SRC = re.compile(r'<img[^>]+src=["\']([^"\']+)["\']', re.I)
RE_GALERIA = re.compile(r'^https://d1o6h00a1h5k7q\.cloudfront\.net/imagens/img_[gm]/\d+/\d+\.jpg', re.I)


def extrair_galeria(sessao, url_lote):
    r = sessao.get(url_lote, headers=HEADERS, timeout=30)
    r.raise_for_status()
    imgs = RE_IMG_SRC.findall(r.text)
    galeria = []
    for src in imgs:
        if RE_GALERIA.match(src) and src not in galeria:
            galeria.append(src)
    return galeria


def carregar_lista(caminho, padrao):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return padrao


def salvar_lista(caminho, dados):
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)


def main():
    limite = int(os.environ.get("LIMITE_GALERIAS", "0") or "0") or None
    sessao = requests.Session()
    candidatos = carregar_lista(CANDIDATOS_PATH, [])

    pendentes = [
        c for c in candidatos
        if c.get("fonte") != "Internet Archive" and c.get("fonte") != "Google Books"
        and c.get("link") and not c.get("imagens")
    ]
    if limite:
        pendentes = pendentes[:limite]
    print(f"{len(pendentes)} candidato(s) de mercado sem galeria nesta rodada")

    atualizados = 0
    for i, c in enumerate(pendentes, 1):
        try:
            galeria = extrair_galeria(sessao, c["link"])
            if galeria:
                c["imagens"] = galeria
                if c.get("imagem") and c["imagem"] not in galeria:
                    c["imagens"].insert(0, c["imagem"])
                atualizados += 1
        except Exception as e:
            print(f"  [aviso] falha em {c.get('link')}: {e}", file=sys.stderr)
        time.sleep(PAUSA)

        if i % 25 == 0 or i == len(pendentes):
            print(f"[{i}/{len(pendentes)}] {atualizados} com galeria encontrada até agora — salvando...")
            salvar_lista(CANDIDATOS_PATH, candidatos)

    salvar_lista(CANDIDATOS_PATH, candidatos)
    print(f"Concluido. {atualizados}/{len(pendentes)} candidatos ganharam galeria completa.")


if __name__ == "__main__":
    main()
