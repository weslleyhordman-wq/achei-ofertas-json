"""
Publica o ofertas.json na pagina estatica do Blogger pela API v3.
Roda na GitHub Action (ou local, exportando as mesmas variaveis).

Variaveis de ambiente (Secrets do repo):
    CLIENT_ID, CLIENT_SECRET, REFRESH_TOKEN, BLOG_ID, PAGE_ID
Opcional:
    MODO = "json" (padrao) ou "cards"
    ARQUIVO = caminho do json (padrao: ofertas.json)
"""

import html
import json
import os
import sys
import urllib.parse
import urllib.request

TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/blogger/v3"

MODO = os.environ.get("MODO", "json")
ARQUIVO = os.environ.get("ARQUIVO", "ofertas.json")


def env(nome):
    v = os.environ.get(nome, "").strip()
    if not v:
        sys.exit("ERRO: falta a variavel %s" % nome)
    return v


def access_token():
    corpo = urllib.parse.urlencode({
        "client_id": env("CLIENT_ID"),
        "client_secret": env("CLIENT_SECRET"),
        "refresh_token": env("REFRESH_TOKEN"),
        "grant_type": "refresh_token",
    }).encode()
    req = urllib.request.Request(TOKEN_URL, data=corpo, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())["access_token"]
    except urllib.error.HTTPError as e:
        sys.exit("ERRO ao renovar o token (%s): %s\n"
                 "Se for invalid_grant, o refresh_token expirou - "
                 "publique o app na tela de permissao OAuth e gere outro."
                 % (e.code, e.read().decode()[:300]))


def brl(v):
    return ("R$ %.2f" % float(v)).replace(".", ",")


def pct(o):
    de, por = float(o.get("de") or 0), float(o.get("por") or 0)
    if de <= 0 or por <= 0 or por >= de:
        return 0
    return round((1 - por / de) * 100)


def e(s):
    return html.escape("" if s is None else str(s), quote=True)


def card(o):
    d = pct(o)
    p = []
    p.append('<div class="ao-card">')
    if d >= 5:
        p.append('<span class="ao-selo">-%d%%</span>' % d)
    p.append('<a class="ao-foto" href="%s" target="_blank" rel="nofollow sponsored noopener">'
             '<img src="%s" alt="%s" loading="lazy"></a>'
             % (e(o.get("url")), e(o.get("img")), e(o.get("nome"))))
    p.append('<div class="ao-corpo">')
    if o.get("loja"):
        p.append('<span class="ao-loja">%s</span>' % e(o["loja"]))
    p.append('<p class="ao-nome">%s</p>' % e(o.get("nome")))
    p.append('<div class="ao-precos">')
    if d > 0:
        p.append('<span class="ao-de">%s</span>' % brl(o["de"]))
    p.append('<span class="ao-por">%s</span>' % brl(o.get("por") or 0))
    if o.get("cupom"):
        p.append('<span class="ao-cupom">cupom %s</span>' % e(o["cupom"]))
    p.append('</div>')
    p.append('<a class="ao-btn" href="%s" target="_blank" rel="nofollow sponsored noopener">'
             'Ver oferta</a>' % e(o.get("url")))
    p.append('</div></div>')
    return "".join(p)


def montar_conteudo(dados):
    if MODO == "json":
        # a pagina vira um endpoint de dados: o gadget le este div por textContent.
        # div escapado sobrevive ao sanitizador do Blogger melhor que <script>.
        cru = json.dumps(dados, ensure_ascii=False, separators=(",", ":"))
        return ('<div id="ofertas-data" style="display:none">%s</div>'
                '<p>Esta pagina e usada pelo site para carregar as ofertas.</p>'
                % html.escape(cru, quote=False))

    # MODO == "cards": HTML renderizado, indexavel
    blocos = []
    if dados.get("atualizado"):
        a = str(dados["atualizado"]).split("-")
        if len(a) == 3:
            blocos.append('<p class="ao-atualizado">Ofertas atualizadas em %s/%s/%s</p>'
                          % (a[2], a[1], a[0]))
    grupos = dados.get("grupos")
    if grupos:
        for g in grupos:
            if not g.get("ofertas"):
                continue
            if g.get("titulo"):
                blocos.append('<h3 class="ao-grupo-titulo">%s</h3>' % e(g["titulo"]))
            blocos.append('<div class="ao-grid">%s</div>'
                          % "".join(card(o) for o in g["ofertas"]))
    else:
        blocos.append('<div class="ao-grid">%s</div>'
                      % "".join(card(o) for o in dados.get("ofertas", [])))
    return '<div class="ao-wrap">%s</div>' % "".join(blocos)


def main():
    with open(ARQUIVO, encoding="utf-8") as f:
        dados = json.load(f)

    n = len(dados.get("ofertas") or
            [o for g in dados.get("grupos", []) for o in g.get("ofertas", [])])
    if n == 0:
        sys.exit("ERRO: o JSON nao tem nenhuma oferta - nao vou sobrescrever a pagina.")

    conteudo = montar_conteudo(dados)

    url = "%s/blogs/%s/pages/%s" % (API, env("BLOG_ID"), env("PAGE_ID"))
    req = urllib.request.Request(
        url,
        data=json.dumps({"content": conteudo}).encode("utf-8"),
        method="PATCH",
        headers={
            "Authorization": "Bearer " + access_token(),
            "Content-Type": "application/json; charset=UTF-8",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            resp = json.loads(r.read().decode())
    except urllib.error.HTTPError as ex:
        sys.exit("ERRO da Blogger API (%s): %s" % (ex.code, ex.read().decode()[:400]))

    print("OK - modo=%s, %d ofertas, %d bytes" % (MODO, n, len(conteudo)))
    print("Pagina: %s" % resp.get("url"))
    print("Atualizada em: %s" % resp.get("updated"))


if __name__ == "__main__":
    main()
