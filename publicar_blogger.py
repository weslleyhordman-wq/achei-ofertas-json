"""
Grava o ofertas.json como conteudo da pagina estatica "ofertas-json" do Blogger.

O tema do Achei Ofertas le essa pagina pelo feed, limpa as tags e pega do
primeiro "{" ao ultimo "}". Entao o conteudo aqui vai como JSON puro, do
mesmo jeito que seria colado na mao no editor.

Variaveis de ambiente (Secrets do repo):
    CLIENT_ID, CLIENT_SECRET, REFRESH_TOKEN, BLOG_ID, PAGE_ID
Opcional:
    ARQUIVO = caminho do json (padrao: ofertas.json)
"""

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/blogger/v3"
ARQUIVO = os.environ.get("ARQUIVO", "ofertas.json")

# o tema so sabe desenhar estas lojas; qualquer outra vira card vazio
LOJAS_OK = {"amazon", "mercadolivre", "shopee", "magalu"}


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
    except urllib.error.HTTPError as ex:
        sys.exit("ERRO ao renovar o token (%s): %s\n"
                 "Se disser invalid_grant, o refresh_token expirou: publique o app "
                 "na tela de permissao OAuth e gere outro." % (ex.code, ex.read().decode()[:300]))


def validar(dados):
    """Confere o que o tema exige antes de sobrescrever a pagina."""
    if not isinstance(dados, dict):
        sys.exit("ERRO: o JSON nao e um objeto.")
    if "grupos" in dados:
        sys.exit("ERRO: o tema le a chave 'ofertas' achatada, nao 'grupos'.")

    ofertas = dados.get("ofertas")
    if not isinstance(ofertas, list) or not ofertas:
        sys.exit("ERRO: 'ofertas' vazio - nao vou sobrescrever a pagina.")

    validas, avisos = 0, []
    for i, o in enumerate(ofertas):
        loja = str(o.get("loja", "")).lower()
        if loja not in LOJAS_OK:
            avisos.append("  [%d] loja '%s' - o tema ignora este card" % (i, loja))
            continue
        if not (float(o.get("por") or 0) > 0):
            avisos.append("  [%d] sem preco 'por' - o tema ignora este card" % i)
            continue
        if not str(o.get("url", "")).startswith(("http://", "https://")):
            avisos.append("  [%d] url invalida - o tema deixa o link vazio" % i)
        validas += 1

    if avisos:
        print("Avisos:")
        print("\n".join(avisos))
    if validas == 0:
        sys.exit("ERRO: nenhuma oferta aproveitavel - nao vou sobrescrever a pagina.")
    return validas


def main():
    with open(ARQUIVO, encoding="utf-8") as f:
        bruto = f.read()

    dados = json.loads(bruto)          # falha cedo se o JSON estiver quebrado
    validas = validar(dados)

    # JSON puro, identado como no editor. Sem escapar: o & das urls vai cru,
    # igual ao que o Blogger guarda quando se cola a mao.
    conteudo = json.dumps(dados, ensure_ascii=False, indent=2)

    req = urllib.request.Request(
        "%s/blogs/%s/pages/%s" % (API, env("BLOG_ID"), env("PAGE_ID")),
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

    print("OK - %d ofertas (%d aproveitaveis pelo tema), %d bytes"
          % (len(dados["ofertas"]), validas, len(conteudo)))
    print("Pagina: %s" % resp.get("url"))
    print("Atualizada em: %s" % resp.get("updated"))


if __name__ == "__main__":
    main()
