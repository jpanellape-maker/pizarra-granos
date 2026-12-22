"""Lee los precios pizarra de granos (Cámara de Rosario) que publica Agrofy News y los deja en precios.json.

Lo corre GitHub una vez por día hábil (.github/workflows/leer.yml). Guarda las últimas RUEDAS ruedas, en pesos por tonelada.
"""

import json
import re
import urllib.request
from datetime import datetime
from pathlib import Path

PAGINA = "https://news.agrofy.com.ar/granos/precios-pizarra"
ARCHIVO = Path(__file__).with_name("precios.json")
CAMARA, RUEDAS = "Rosario", 60


def numero(texto):
    """«575,000.00», «1435.0000», «1.435,00» → 575000.0, 1435.0, 1435.0. None si no es un número («S/C»).

    Con los dos separadores, el último es el de los decimales. Con uno solo también, salvo que esté repetido o que
    parta el número en grupos de tres («575,000»): ahí separa miles."""
    t = re.sub(r"[\s$]", "", str(texto if texto is not None else ""))
    signo = -1 if t.startswith("-") else 1
    t = t.lstrip("-")
    if not re.fullmatch(r"\d[\d.,]*", t):
        return None
    ultimo = max(t.rfind("."), t.rfind(","))
    if ultimo < 0:
        return signo * float(t)
    solo = not ("." in t and "," in t)
    if solo and (t.count(t[ultimo]) > 1 or re.fullmatch(r"\d{1,3}[.,]\d{3}", t)):
        return signo * float(re.sub(r"[.,]", "", t))
    return signo * float(re.sub(r"[.,]", "", t[:ultimo]) + "." + (t[ultimo + 1:] or "0"))


def leer(html):
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    datos = json.loads(m[1])["props"]["pageProps"]["pricesData"][0]
    fecha = datetime.strptime(datos["FechaRueda"], "%d-%m-%Y").date().isoformat()
    precios = {p["Producto"].strip(): numero(c["Precio"]) for p in datos["Productos"] for c in p["Mercados"]
               if c["Nombre"] == CAMARA and numero(c["Precio"])}
    if not precios:
        raise SystemExit("La página no trae ningún precio de " + CAMARA)
    return fecha, precios


if __name__ == "__main__":
    pedido = urllib.request.Request(PAGINA, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(pedido, timeout=30) as respuesta:
        fecha, precios = leer(respuesta.read(10_000_000).decode("utf-8", "replace"))
    ruedas = json.loads(ARCHIVO.read_text(encoding="utf-8"))["ruedas"] if ARCHIVO.exists() else {}
    ruedas[fecha] = precios
    ruedas = dict(sorted(ruedas.items())[-RUEDAS:])
    ARCHIVO.write_text(json.dumps({"camara": CAMARA, "unidad": "pesos por tonelada", "fuente": PAGINA, "ruedas": ruedas},
                                  ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(fecha, precios)
