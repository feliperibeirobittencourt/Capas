# Capas

Localizador de frontispícios de 1ªs edições — companheiro do [clio-radar](https://github.com/feliperibeirobittencourt/clio-radar).

Objetivo: não é comprar, é **conseguir fotos do frontispício** de edições específicas (normalmente 1ªs edições) dos autores acompanhados no Clio Radar — seja pra referência/acervo visual, seja pra comparar com exemplares que aparecem à venda.

## Como funciona

Site estático, sem backend. Roda inteiro no navegador.

Ao abrir, carrega direto do clio-radar (`raw.githubusercontent.com`, público):
- `data/collection.json` — sua coleção, pra buscar o livro
- `data/current.json`, `data/history-index.json`, `data/estante-history.json` — tudo que o leiloesbr/Estante Virtual já capturaram, com fotos

Pra cada livro selecionado, mostra:
1. **Fotos já capturadas** — cruza autor+título com os dados acima, filtrando por 1ª edição (`first=true` ou `edition` começando em "1"). Vem de graça, sem nenhuma busca nova.
2. **Acervos digitais** — busca ao vivo no **Internet Archive** (sem chave) e, opcionalmente, **Google Books** (cole sua própria chave de API — fica salva só no seu navegador, nunca sai daí a não ser direto pro Google).
3. **Outras fontes** — links de busca manual pra Google Imagens, AbeBooks, ViaLibri, Livre Rare Book, Gallica, BNDigital, Brasiliana USP e HathiTrust. Essas eu não consegui (ou não quis) automatizar — Google Imagens especificamente porque o Google bloqueia agressivamente acesso automatizado aos resultados; as outras por falta de API pública confirmada ou por serem sites que minha sandbox de desenvolvimento não alcança. Ficaram como atalho de busca manual.

Nenhum candidato é salvo automaticamente — sempre tem um "✓ Confirmar frontispício" manual, exatamente pra evitar que um cruzamento impreciso (acontece — alguns títulos na coleção são textos de catálogo bem verbosos) entre sem revisão.

## Busca em lote (robô em segundo plano)

Pra não precisar abrir e buscar livro por livro, tem um robô (`buscar_lote.py`, roda via GitHub Actions — aba "Actions" → "Buscar candidatos de frontispício em lote" → "Run workflow") que percorre todas as ~1430 1ªs edições da coleção, cruza com as fotos de mercado e consulta Internet Archive + Google Books pra cada uma, salvando tudo em `data/candidatos.json`. Roda também automaticamente toda semana, pra pegar livros novos que entrarem na coleção.

Isso **não substitui a revisão manual** — os resultados aparecem na aba "🔍 Candidatos automáticos", agrupados por livro, pra você confirmar ou descartar cada foto. Nada é salvo na lista de achados sem essa confirmação.

Pontos sobre essa busca em lote:
- Roda sozinha, sem travar seu navegador — o processamento é no servidor do GitHub Actions.
- É resumível: guarda o progresso em `data/progresso.json`, então se parar no meio (erro, timeout) ela continua de onde parou na próxima vez, sem repetir trabalho.
- Opcionalmente aceita uma chave de API do Google Books como *secret* do repositório (`GOOGLE_BOOKS_API_KEY`) — sem ela, usa o limite anônimo gratuito do Google, que pode ser instável sob uso intenso.

## Frontispício vs. foto única

Duas fontes mostravam só "uma foto do livro", que quase nunca é o frontispício:

- **Internet Archive**: a miniatura padrão é sempre a capa/encadernação. Cada candidato ganha navegação **◀ folha N ▶**, que usa o leitor de página específica do próprio Internet Archive (começa num palpite, folha 4, e você folheia até achar).
- **Leilões/Estante Virtual**: a varredura do leiloesbr só capturava a primeira foto do lote — mas cada lote tem uma galeria completa (geralmente 6 a 9 fotos) na sua própria página. O workflow "Enriquecer galerias de fotos dos candidatos de mercado" (Actions) visita a página de cada lote já encontrado e traz a galeria inteira; os candidatos com mais de uma foto ganham a mesma navegação **◀ foto N/M ▶**.

Em ambos os casos, confirmar salva exatamente a foto/folha que você estava vendo no momento, não o palpite inicial.

## Lista de achados

Fica numa aba separada, crescente. Fotos confirmadas (seja pela busca manual, seja pela revisão dos candidatos em lote) ficam guardadas no `localStorage` do navegador imediatamente. Pra ficarem *de vez* (persistido no repositório, visível em qualquer aparelho), use o botão "Copiar lista para salvar" e avise — o conteúdo é gravado em `data/achados.json`.

## Limitações conhecidas (honestas)

- Não fiz scraping de fotos de listagem da AbeBooks/ViaLibri/Livre Rare Book — só o link de busca.
- BNDigital, Brasiliana USP, HathiTrust e Gallica (além do link) não têm integração automática — não tenho API pública confirmada pra elas.
- O cruzamento de "fotos já capturadas" é por substring dos 3 primeiros termos do título — pode falhar silenciosamente (sem achar) ou trazer candidato errado pra confirmar manualmente quando o título catalogado é muito genérico ou verboso.
- Não consegui testar ao vivo a chamada ao Internet Archive/Google Books durante o desenvolvimento (rede da minha sandbox bloqueia esses domínios) — construí contra a API documentada e pública, mas o primeiro teste real é no seu navegador.
