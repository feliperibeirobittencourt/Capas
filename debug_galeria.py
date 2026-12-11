import json
import re

import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; capas-frontispicios/1.0)"}

URLS = [
    "http://www.rmgouvealeiloes.com.br/peca.asp?ID=11591340",
    "http://www.cooperlivros.com.br/peca.asp?ID=10543151",
]

resultado = []
sessao = requests.Session()
for url in URLS:
    item = {"url": url}
    try:
        r = sessao.get(url, headers=HEADERS, timeout=30)
        r.raise_for_status()
        html = r.text
        item["status"] = r.status_code
        item["len_html"] = len(html)
        imgs = re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', html, re.I)
        item["total_imgs"] = len(imgs)
        item["imgs"] = imgs[:30]
        # procura por padrões comuns de galeria (thumbs, data-src, swiper, etc.)
        item["tem_data_src"] = bool(re.search(r'data-src=', html, re.I))
        item["tem_swiper"] = "swiper" in html.lower()
        item["tem_gallery_classname"] = bool(re.search(r'class=["\'][^"\']*galeria[^"\']*["\']', html, re.I))
        trecho_idx = html.lower().find("<img")
        item["trecho_primeiro_img"] = html[max(0, trecho_idx - 200):trecho_idx + 500] if trecho_idx != -1 else ""
    except Exception as e:
        item["erro"] = str(e)
    resultado.append(item)

with open("debug_galeria_output.json", "w", encoding="utf-8") as f:
    json.dump(resultado, f, ensure_ascii=False, indent=2)

print(json.dumps(resultado, ensure_ascii=False, indent=2)[:3000])
