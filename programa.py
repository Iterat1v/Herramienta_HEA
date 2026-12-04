# =====================================================
#  buscador de aleaciones de alta entropia
#  ingenieria de materiales - etapa 3
#  todo el programa esta en python (corre en la pagina con brython).
#  los datos vienen de datos.json (dataset 3, ya limpio).
# =====================================================
import json
import math
import re

from browser import document, window


# ---------- Datos fijos ----------

# electrones de valencia (vec) de cada elemento, para la calculadora
VEC_ELEMENTOS = {
    "Li": 1, "Mg": 2, "Al": 3, "B": 3, "Sc": 3, "Y": 3, "Ga": 3,
    "Si": 4, "C": 4, "Ti": 4, "Zr": 4, "Hf": 4, "Sn": 4, "Ge": 4,
    "V": 5, "Nb": 5, "Ta": 5, "N": 5,
    "Cr": 6, "Mo": 6, "W": 6,
    "Mn": 7, "Re": 7,
    "Fe": 8, "Ru": 8, "Os": 8,
    "Co": 9, "Rh": 9, "Ir": 9,
    "Ni": 10, "Pd": 10, "Pt": 10,
    "Cu": 11, "Ag": 11, "Au": 11,
    "Zn": 12,
}

G = 9.807  # para la regla de tabor (ys = hv * 9.807 / 3)

# un color para cada familia de fases
COLORES = {
    "FCC": "#66c7f4",
    "BCC/B2": "#ff7099",
    "FCC + BCC": "#b9a3f0",
    "FCC + IM": "#8e90d0",
    "BCC + IM": "#d9d2c4",
    "Otras": "#8be8cb",
    "Sin dato": "#7ea2aa",
}
FAMILIAS = list(COLORES)

aleaciones = []      # todos los registros
resultados = []      # lo que salio en la ultima busqueda
filtrados = []       # lo que se ve en "tabla de datos"
pagina = 0
FILAS_POR_PAGINA = 25


# ---------- Funciones de apoyo ----------

# atajo para agarrar un elemento de la pagina por su id
def el(nombre):
    return document[nombre]


# cada registro viene como lista; lo paso a diccionario para usar nombres
def convertir_fila(f):
    nombres = ["formula", "familia", "fases", "ruta", "sintesis", "ensayo", "temp", "ys",
               "uts", "elong", "hv", "grano", "densidad", "vec", "doi", "extra",
               "comentario", "composicion"]
    return dict(zip(nombres, f))


# me quedo con lo que se midio entre 15 y 30 grados
def es_ambiente(a):
    return a["temp"] is not None and 15 <= a["temp"] <= 30


# escribo el numero con comas de miles. si no hay dato pongo una raya
def formato(n, decimales=0):
    if n is None:
        return "—"
    return "{:,.{}f}".format(float(n), decimales)


# ordeno los valores y tomo el de en medio
def mediana(lista):
    if not lista:
        return None
    o = sorted(lista)
    mitad = len(o) // 2
    if len(o) % 2 == 1:
        return o[mitad]
    return (o[mitad - 1] + o[mitad]) / 2


# leo una casilla del formulario. si esta vacia regreso none
def leer_numero(nombre):
    texto = el(nombre).value.strip()
    if texto == "":
        return None
    try:
        return float(texto)
    except ValueError:
        return None


# regla de tabor: con la dureza estimo el esfuerzo de cedencia
def tabor(hv):
    return hv * G / 3


# el cuadrito de color con el nombre de la fase
def etiqueta_fase(familia):
    color = COLORES.get(familia, "#718096")
    return f'<span class="etiqueta-fase" style="background:{color}">{familia}</span>'


# divido el ys medido entre el de tabor y saco la mediana por familia
def calcular_razones():
    por_familia = {}
    for a in aleaciones:
        if es_ambiente(a) and a["ys"] is not None and a["hv"] is not None:
            por_familia.setdefault(a["familia"], []).append(a["ys"] / tabor(a["hv"]))
    return {f: (mediana(v), len(v)) for f, v in por_familia.items()}


# ---------- Animaciones ----------

reducido = window.matchMedia("(prefers-reduced-motion: reduce)").matches
sin_animacion = False   # se prende al cambiar el tamano de la ventana
turnos = {}             # para cancelar una animacion vieja de la misma grafica
document.documentElement.classList.add("js")


# las cifras de inicio cuentan desde 0 hasta su valor
def contar_hasta(elemento, final):
    if reducido:
        elemento.textContent = formato(final)
        return
    inicio = None

    def cuadro(t):
        nonlocal inicio
        if inicio is None:
            inicio = t
        avance = min(1, (t - inicio) / 1500)
        elemento.textContent = formato(final * (1 - (1 - avance) ** 4))
        if avance < 1:
            window.requestAnimationFrame(cuadro)

    window.requestAnimationFrame(cuadro)


# dibujo la grafica varias veces con un avance de 0 a 1
def animar(nombre, pintar):
    turnos[nombre] = turnos.get(nombre, 0) + 1
    mio = turnos[nombre]
    if sin_animacion or reducido:
        pintar(1)
        return
    inicio = None

    def cuadro(t):
        nonlocal inicio
        if turnos[nombre] != mio:
            return
        if inicio is None:
            inicio = t
        avance = min(1, (t - inicio) / 900)
        pintar(1 - (1 - avance) ** 3)
        if avance < 1:
            window.requestAnimationFrame(cuadro)

    window.requestAnimationFrame(cuadro)


# las cajas aparecen suavemente cuando entran a la pantalla
def preparar_aparicion():
    elementos = document.select(".caja, .cifra")
    if reducido:
        for e in elementos:
            e.classList.add("visto")
        return

    def revisar(entradas, observador):
        for e in entradas:
            if e.isIntersecting:
                e.target.classList.add("visto")
                observador.unobserve(e.target)

    vigilante = window.IntersectionObserver.new(revisar, {"threshold": 0.08})
    for e in elementos:
        e.classList.add("aparece")
        vigilante.observe(e)


# ---------- Menu ----------

# enseno la pestana que se pidio y escondo las demas
def mostrar_pestana(nombre):
    for p in document.select(".pestana"):
        p.classList.remove("visible")
    for boton in document.select("#menu button"):
        boton.classList.remove("activo")
        if boton.attrs["data-pestana"] == nombre:
            boton.classList.add("activo")
    el(nombre).classList.add("visible")
    window.history.replaceState("", "", "#" + nombre)
    if nombre == "graficas":
        dibujar_graficas()


# ---------- Inicio ----------

# pongo los numeros grandes de la portada
def llenar_cifras():
    datos = [
        (len(aleaciones), "registros"),
        (len({a["doi"] for a in aleaciones if a["doi"] is not None}), "artículos de origen"),
        (sum(1 for a in aleaciones if a["ys"] is not None), "con esfuerzo de cedencia"),
        (sum(1 for a in aleaciones if a["hv"] is not None), "con dureza"),
    ]
    el("cifras-inicio").innerHTML = "".join(
        f'<div class="cifra"><b data-final="{n}">{formato(n)}</b><span>{texto}</span></div>'
        for n, texto in datos)
    for numero in document.select("#cifras-inicio b"):
        contar_hasta(numero, int(numero.attrs["data-final"]))


# ---------- Buscar ----------

# lleno las listas desplegables de familia
def llenar_familias():
    opciones = "".join(f'<option value="{f}">{f}</option>' for f in FAMILIAS)
    el("b-fam").innerHTML = '<option value="">Todas</option>' + opciones
    el("d-fam").innerHTML = '<option value="">Todas</option>' + opciones
    el("t-fam").innerHTML = opciones


# reviso que la aleacion traiga todos los elementos que escribi
def tiene_elementos(a, lista):
    presentes = [parte.split(" ")[0] for parte in (a["composicion"] or [])]
    return all(e in presentes for e in lista)


# la principal: reviso cada aleacion, quito las que no cumplen y ordeno
def buscar(evento=None):
    global resultados
    ys_min = leer_numero("b-ys")
    hv_min = leer_numero("b-hv")
    rho_max = leer_numero("b-rho")
    familia = el("b-fam").value
    ensayo = el("b-ens").value
    solo_ambiente = el("b-amb").checked
    orden = el("b-orden").value
    elementos = [e for e in re.split(r"[\s,]+", el("b-elem").value) if e]

    lista = []
    for a in aleaciones:
        if solo_ambiente and not es_ambiente(a):
            continue
        if familia != "" and a["familia"] != familia:
            continue
        if ensayo != "" and a["ensayo"] != ensayo:
            continue
        # si no tiene el dato no pasa, no lo tomo como cero
        if ys_min is not None and (a["ys"] is None or a["ys"] < ys_min):
            continue
        if hv_min is not None and (a["hv"] is None or a["hv"] < hv_min):
            continue
        if rho_max is not None and (a["densidad"] is None or a["densidad"] > rho_max):
            continue
        if not tiene_elementos(a, elementos):
            continue
        lista.append(a)

    # los que no tienen el dato se van al final
    if orden == "ys":
        lista.sort(key=lambda a: -(a["ys"] or -1))
    elif orden == "hv":
        lista.sort(key=lambda a: -(a["hv"] or -1))
    else:
        lista.sort(key=lambda a: a["densidad"] or 999)

    resultados = lista[:50]
    el("b-resumen").textContent = (
        f"Se encontraron {formato(len(lista))} registros. Aquí están los primeros "
        f"{len(resultados)}. Haz clic en una fila para ver el detalle.")
    pintar_tabla("b-tabla", resultados, True)
    el("detalle").classList.remove("visible")


# dejo el formulario como al principio
def limpiar_busqueda(evento):
    global resultados
    for nombre in ["b-ys", "b-hv", "b-rho", "b-fam", "b-ens", "b-elem"]:
        el(nombre).value = ""
    el("b-orden").value = "ys"
    el("b-amb").checked = True
    resultados = []
    el("b-tabla").innerHTML = ""
    el("b-resumen").textContent = "Aún no has buscado nada."
    el("detalle").classList.remove("visible")


# armo una tabla de aleaciones
def pintar_tabla(nombre, lista, con_clic):
    html = ("<tr><th>Fórmula</th><th>Fase</th><th>Proceso</th><th>Ensayo</th>"
            "<th>YS (MPa)</th><th>HV</th><th>Densidad</th><th>VEC</th></tr>")
    clase = "fila" if con_clic else ""
    for i, a in enumerate(lista):
        html += (f'<tr class="{clase}" data-i="{i}"><td>{a["formula"]}</td>'
                 f'<td>{etiqueta_fase(a["familia"])}</td><td>{a["ruta"] or "—"}</td>'
                 f'<td>{a["ensayo"] or "—"}</td><td>{formato(a["ys"])}</td>'
                 f'<td>{formato(a["hv"])}</td><td>{formato(a["densidad"], 2)}</td>'
                 f'<td>{formato(a["vec"], 2)}</td></tr>')
    if not lista:
        html += '<tr><td colspan="8">No hay aleaciones con esas condiciones. Prueba con valores menos exigentes.</td></tr>'
    el(nombre).innerHTML = html


# si le doy clic a una fila, abro su detalle
def clic_en_tabla(evento):
    try:
        fila = evento.target.closest("tr.fila")
    except KeyError:   # el clic no fue en una fila
        return
    if fila is not None:
        mostrar_detalle(resultados[int(fila.getAttribute("data-i"))])


# enseno todo lo que se sabe de una aleacion, con su articulo
def mostrar_detalle(a):
    elementos = ", ".join(a["composicion"]) if a["composicion"] else "—"
    texto_tabor = formato(tabor(a["hv"])) + " MPa" if a["hv"] is not None else "—"
    enlace = f'<a href="https://doi.org/{a["doi"]}" target="_blank">{a["doi"]}</a>' if a["doi"] else "—"
    filas = [
        ("Fases reportadas", a["fases"] or "—"), ("Proceso", a["ruta"] or "—"),
        ("Síntesis", a["sintesis"] or "—"), ("Ensayo", a["ensayo"] or "—"),
        ("Temperatura (°C)", formato(a["temp"])), ("YS (MPa)", formato(a["ys"])),
        ("UTS (MPa)", formato(a["uts"])), ("Elongación (%)", formato(a["elong"], 1)),
        ("Dureza (HV)", formato(a["hv"])), ("YS según Tabor", texto_tabor),
        ("Tamaño de grano (µm)", formato(a["grano"], 1)),
        ("Densidad (g/cm³)", formato(a["densidad"], 2)), ("VEC", formato(a["vec"], 2)),
        ("Composición (% atómico)", elementos), ("Artículo (DOI)", enlace),
    ]
    html = f'<h3>{a["formula"]} {etiqueta_fase(a["familia"])}</h3><dl>'
    html += "".join(f"<dt>{t}</dt><dd>{v}</dd>" for t, v in filas) + "</dl>"
    if a["comentario"]:
        html += f'<p class="nota">Comentario del dataset: {a["comentario"]}</p>'
    el("detalle").innerHTML = html
    el("detalle").classList.add("visible")
    el("detalle").scrollIntoView({"block": "nearest"})


# ---------- Calculadoras ----------

# separo la formula en elementos y cantidades. sin numero vale 1
def leer_formula(texto):
    limpio = re.sub(r"\s", "", texto)
    if limpio == "":
        raise ValueError("Escribe una fórmula.")
    composicion = {}
    reconocido = ""
    for m in re.finditer(r"([A-Z][a-z]?)(\d*\.?\d*)", limpio):
        elemento, numero = m.group(1), m.group(2)
        if elemento not in VEC_ELEMENTOS:
            raise ValueError(f'No tengo el VEC del elemento "{elemento}".')
        composicion[elemento] = composicion.get(elemento, 0) + (float(numero) if numero else 1)
        reconocido += m.group(0)
    if reconocido != limpio:
        raise ValueError("No pude entender la fórmula. Usa símbolos con mayúscula, por ejemplo CoCrFeMnNi o Al0.5CoCrFeNi.")
    return composicion


# promedio ponderado de los electrones de valencia
def calcular_vec(composicion):
    suma = sum(n * VEC_ELEMENTOS[e] for e, n in composicion.items())
    return suma / sum(composicion.values())


# boton de la primera calculadora: vec y fase probable (regla de guo)
def calculadora_vec(evento):
    salida = el("c-vec-salida")
    try:
        comp = leer_formula(el("c-formula").value)
        vec = calcular_vec(comp)
    except (ValueError, ZeroDivisionError) as error:
        salida.innerHTML = f'<div class="resultado error">{error}</div>'
        return

    if vec >= 8:
        fase = "FCC"
    elif vec < 6.87:
        fase = "BCC"
    else:
        fase = "mezcla FCC + BCC"

    total = sum(comp.values())
    fracciones = " · ".join(f"{e} {100 * n / total:.1f} %" for e, n in comp.items())

    # veo si esa formula ya esta en los datos para comparar
    escrita = re.sub(r"\s", "", el("c-formula").value)
    iguales = [a for a in aleaciones if a["formula"] == escrita]
    if iguales:
        familias = list(dict.fromkeys(a["familia"] for a in iguales))
        comparacion = (f"<p>En el dataset hay <b>{len(iguales)}</b> registro(s) de esta aleación. "
                       f"Fase reportada: <b>{', '.join(familias)}</b>.</p>")
    else:
        comparacion = '<p class="nota">Esta fórmula exacta no está en el dataset, así que no hay fase medida para comparar.</p>'

    salida.innerHTML = (
        f'<div class="resultado"><p><b>VEC = {vec:.2f}</b></p>'
        f"<p>Fase probable según la regla de Guo: <b>{fase}</b></p>"
        f'<p class="nota">Composición: {fracciones}</p>{comparacion}'
        '<p class="nota">La regla acierta alrededor del 77 % de las veces en este dataset; '
        "falla más en aleaciones con aluminio.</p></div>")


# boton de la segunda calculadora: de dureza a ys, y corregido por familia
def calculadora_tabor(evento):
    hv = leer_numero("t-hv")
    familia = el("t-fam").value
    salida = el("t-salida")
    if hv is None or hv <= 0:
        salida.innerHTML = '<div class="resultado error">Escribe una dureza mayor que cero.</div>'
        return
    base = tabor(hv)
    razones = calcular_razones()
    html = f'<div class="resultado"><p>YS según Tabor: <b>{formato(base)} MPa</b></p>'
    if familia in razones:
        razon, n = razones[familia]
        html += (f"<p>Corregido para la familia {familia}: <b>{formato(base * razon)} MPa</b> "
                 f'<span class="nota">(razón mediana {razon:.2f} con {n} aleaciones)</span></p>')
        if n < 15:
            html += '<p class="nota">Ojo: hay pocas aleaciones de esta familia con YS y dureza, tómalo solo como idea aproximada.</p>'
    else:
        html += '<p class="nota">No hay aleaciones de esa familia con YS y dureza a temperatura ambiente para corregir.</p>'
    salida.innerHTML = html + "</div>"


# ---------- Graficas ----------

# escojo marcas redondas para los ejes (de 1, 2 o 5)
def marcas_eje(minimo, maximo):
    rango = maximo - minimo
    paso = 10 ** math.floor(math.log10(rango / 5))
    for m in [1, 2, 5, 10]:
        if rango / (paso * m) <= 7:
            paso = paso * m
            break
    marcas = []
    v = math.ceil(minimo / paso) * paso
    while v <= maximo + 0.0001:
        marcas.append(v)
        v += paso
    return marcas


# ajusto el tamano del lienzo para que se vea nitido
def preparar_canvas(nombre):
    canvas = el(nombre)
    escala = window.devicePixelRatio or 1
    ancho, alto = canvas.clientWidth, canvas.clientHeight
    canvas.attrs["width"] = int(ancho * escala)
    canvas.attrs["height"] = int(alto * escala)
    ctx = canvas.getContext("2d")
    ctx.setTransform(escala, 0, 0, escala, 0, 0)
    ctx.clearRect(0, 0, ancho, alto)
    return ctx, ancho, alto


# dibujo una recta
def linea(ctx, x1, y1, x2, y2):
    ctx.beginPath()
    ctx.moveTo(x1, y1)
    ctx.lineTo(x2, y2)
    ctx.stroke()


# dibujo los ejes y regreso dos funciones: de valor a posicion en pantalla
def dibujar_ejes(ctx, ancho, alto, m, x_min, x_max, y_max, titulo_x, titulo_y):
    area_ancho = ancho - m["izq"] - m["der"]
    area_alto = alto - m["arr"] - m["abajo"]

    def px(x):
        return m["izq"] + (x - x_min) / (x_max - x_min) * area_ancho

    def py(y):  # se resta porque en pantalla la y crece hacia abajo
        return alto - m["abajo"] - y / y_max * area_alto

    ctx.font = "12px Arial"
    ctx.fillStyle = "#d9c9d6"
    ctx.strokeStyle = "rgba(246,241,232,0.13)"
    ctx.lineWidth = 1
    ctx.textAlign = "right"
    for v in marcas_eje(0, y_max):
        linea(ctx, m["izq"], py(v), ancho - m["der"], py(v))
        ctx.fillText(formato(v, 1 if v < 10 and v % 1 != 0 else 0), m["izq"] - 6, py(v) + 4)
    if x_max is not None:
        ctx.textAlign = "center"
        for v in marcas_eje(x_min, x_max):
            linea(ctx, px(v), m["arr"], px(v), alto - m["abajo"])
            ctx.fillText(formato(v, 1 if v % 1 != 0 else 0), px(v), alto - m["abajo"] + 16)

    ctx.strokeStyle = "#9c8499"
    ctx.beginPath()
    ctx.moveTo(m["izq"], m["arr"])
    ctx.lineTo(m["izq"], alto - m["abajo"])
    ctx.lineTo(ancho - m["der"], alto - m["abajo"])
    ctx.stroke()

    ctx.fillStyle = "#f6f1e8"
    ctx.font = "13px Arial"
    ctx.textAlign = "center"
    if titulo_x:
        ctx.fillText(titulo_x, m["izq"] + area_ancho / 2, alto - 8)
    ctx.save()
    ctx.translate(14, m["arr"] + area_alto / 2)
    ctx.rotate(-math.pi / 2)
    ctx.fillText(titulo_y, 0, 0)
    ctx.restore()
    return px, py


# al pasar el mouse enseno el punto mas cercano (a menos de 12 pixeles)
def activar_info(nombre, id_info, puntos):
    def mover(evento):
        caja = el(nombre).getBoundingClientRect()
        mx = evento.clientX - caja.left
        my = evento.clientY - caja.top
        mejor, distancia = "", 12
        for x, y, texto in puntos:
            d = math.hypot(x - mx, y - my)
            if d < distancia:
                mejor, distancia = texto, d
        el(id_info).textContent = mejor

    el(nombre).unbind("mousemove")
    el(nombre).bind("mousemove", mover)


# grafica de puntos contra ys, con las lineas de referencia
def dibujar_dispersion(nombre, id_info, datos, x_min, titulo_x, lineas):
    x_max = max(p[0] for p in datos) * 1.04
    y_max = max(p[1] for p in datos) * 1.04

    def pintar(avance):
        ctx, ancho, alto = preparar_canvas(nombre)
        m = {"izq": 62, "der": 16, "arr": 14, "abajo": 46}
        px, py = dibujar_ejes(ctx, ancho, alto, m, x_min, x_max, y_max, titulo_x, "YS (MPa)")
        ctx.save()
        ctx.beginPath()
        ctx.rect(m["izq"], m["arr"], ancho - m["izq"] - m["der"], alto - m["arr"] - m["abajo"])
        ctx.clip()
        ctx.strokeStyle = "#f6f1e8"
        ctx.lineWidth = 2
        for x1, y1, x2, y2, punteada in lineas:
            ctx.setLineDash([6, 5] if punteada else [])
            linea(ctx, px(x1), py(y1), px(x2), py(y2))
        ctx.setLineDash([])
        ctx.restore()
        en_pantalla = []
        for x, y, familia, texto in datos:
            ctx.fillStyle = COLORES.get(familia, "#718096")
            ctx.globalAlpha = 0.7 * avance
            ctx.beginPath()
            ctx.arc(px(x), py(y), 3.5 * avance + 0.1, 0, math.pi * 2)
            ctx.fill()
            en_pantalla.append((px(x), py(y), texto))
        ctx.globalAlpha = 1
        if avance >= 1:
            activar_info(nombre, id_info, en_pantalla)

    animar(nombre, pintar)


# barras del ys mediano por familia
def dibujar_barras(nombre, id_info, barras):
    y_max = max(b[1] for b in barras) * 1.1

    def pintar(avance):
        ctx, ancho, alto = preparar_canvas(nombre)
        m = {"izq": 62, "der": 16, "arr": 14, "abajo": 46}
        angosto = (ancho - m["izq"] - m["der"]) / len(barras) < 72  # celular
        if angosto:
            m["abajo"] = 92
        px, py = dibujar_ejes(ctx, ancho, alto, m, 0, None, y_max, "", "YS mediano (MPa)")
        espacio = (ancho - m["izq"] - m["der"]) / len(barras)
        base = alto - m["abajo"]
        en_pantalla = []
        for i, (familia, valor, n) in enumerate(barras):
            x = m["izq"] + i * espacio + espacio * 0.15
            w = espacio * 0.7
            y = base - (base - py(valor)) * avance
            ctx.fillStyle = COLORES.get(familia, "#718096")
            ctx.fillRect(x, y, w, base - y)
            ctx.fillStyle = "#f6f1e8"
            ctx.font = "12px Arial"
            ctx.textAlign = "center"
            ctx.fillText(formato(valor * avance), x + w / 2, y - 5)
            if angosto:
                ctx.save()
                ctx.translate(x + w / 2 + 4, base + 12)
                ctx.rotate(-math.pi / 4)
                ctx.textAlign = "right"
                ctx.fillText(f"{familia}  (n = {n})", 0, 0)
                ctx.restore()
            else:
                ctx.fillText(familia, x + w / 2, base + 16)
                ctx.fillStyle = "#c9b6c6"
                ctx.fillText(f"n = {n}", x + w / 2, base + 31)
            en_pantalla.append((x + w / 2, y + 10, f"{familia}: mediana {formato(valor)} MPa con {n} registros"))
        if avance >= 1:
            activar_info(nombre, id_info, en_pantalla)

    animar(nombre, pintar)


# los colores debajo de la grafica
def escribir_leyenda(nombre):
    el(nombre).innerHTML = "".join(
        f'<span><i style="background:{COLORES[f]}"></i>{f}</span>' for f in FAMILIAS)


# armo las tres graficas y la tabla de razones de tabor
def dibujar_graficas():
    ambiente = [a for a in aleaciones if es_ambiente(a) and a["ys"] is not None]

    barras = []
    for f in FAMILIAS:
        valores = [a["ys"] for a in ambiente if a["familia"] == f]
        if valores:
            barras.append((f, mediana(valores), len(valores)))
    dibujar_barras("g-barras", "g-barras-info", barras)

    puntos = [(a["hv"], a["ys"], a["familia"],
               f'{a["formula"]} ({a["familia"]}): HV {formato(a["hv"])}, YS {formato(a["ys"])} MPa')
              for a in ambiente if a["hv"] is not None]
    tope = max(p[0] for p in puntos) * 1.1
    dibujar_dispersion("g-tabor", "g-tabor-info", puntos, 0, "Dureza (HV)",
                       [(0, 0, tope, tabor(tope), False)])
    escribir_leyenda("g-tabor-ley")

    puntos = [(a["vec"], a["ys"], a["familia"],
               f'{a["formula"]} ({a["familia"]}): VEC {formato(a["vec"], 2)}, YS {formato(a["ys"])} MPa')
              for a in ambiente if a["vec"] is not None]
    dibujar_dispersion("g-vec", "g-vec-info", puntos, 3, "VEC (electrones por átomo)",
                       [(6.87, 0, 6.87, 99999, True), (8, 0, 8, 99999, True)])
    escribir_leyenda("g-vec-ley")

    razones = calcular_razones()
    html = "<tr><th>Familia</th><th>Razón mediana YS ÷ Tabor</th><th>Aleaciones</th></tr>"
    for f in FAMILIAS:
        if f in razones:
            html += f"<tr><td>{etiqueta_fase(f)}</td><td>{razones[f][0]:.2f}</td><td>{razones[f][1]}</td></tr>"
    el("g-razones").innerHTML = html


# ---------- Tabla de datos ----------

# aplico el buscador y la familia, y regreso a la pagina 1
def filtrar_tabla(evento=None):
    global filtrados, pagina
    texto = el("d-texto").value.strip().lower()
    familia = el("d-fam").value
    filtrados = [a for a in aleaciones
                 if (familia == "" or a["familia"] == familia)
                 and (texto == "" or texto in a["formula"].lower())]
    pagina = 0
    mostrar_pagina()


# enseno 25 filas por pagina
def mostrar_pagina():
    global pagina
    total = max(1, math.ceil(len(filtrados) / FILAS_POR_PAGINA))
    pagina = min(max(pagina, 0), total - 1)
    inicio = pagina * FILAS_POR_PAGINA
    pintar_tabla("d-tabla", filtrados[inicio:inicio + FILAS_POR_PAGINA], False)
    el("d-resumen").textContent = f"{formato(len(filtrados))} registros."
    el("d-pagina").textContent = f"Página {pagina + 1} de {total}"


# botones de anterior y siguiente
def cambiar_pagina(cuanto):
    global pagina
    pagina += cuanto
    mostrar_pagina()


# armo un csv con lo filtrado y lo descargo
def descargar_csv(evento):
    columnas = ["formula", "familia", "fases", "ruta", "sintesis", "ensayo", "temp", "ys", "uts",
                "elong", "hv", "grano", "densidad", "vec", "doi"]
    lineas = [",".join(columnas)]
    for a in filtrados:
        celdas = ["" if a[c] is None else '"' + str(a[c]).replace('"', '""') + '"' for c in columnas]
        lineas.append(",".join(celdas))
    archivo = window.Blob.new(["﻿" + "\n".join(lineas)], {"type": "text/csv;charset=utf-8"})
    enlace = document.createElement("a")
    enlace.href = window.URL.createObjectURL(archivo)
    enlace.attrs["download"] = "aleaciones_HEA.csv"
    enlace.click()


# ---------- Arranque ----------

# si cambia la ventana, redibujo las graficas sin animacion
def al_cambiar_tamano(evento):
    global sin_animacion
    if el("graficas").classList.contains("visible"):
        sin_animacion = True
        dibujar_graficas()
        sin_animacion = False


# cargo los datos, lleno la pagina y conecto los botones
def iniciar():
    with open("datos.json", encoding="utf-8") as archivo:
        for fila in json.load(archivo):
            aleaciones.append(convertir_fila(fila))
    llenar_cifras()
    llenar_familias()
    preparar_aparicion()

    for boton in document.select("#menu button"):
        boton.bind("click", lambda ev: mostrar_pestana(ev.currentTarget.attrs["data-pestana"]))

    el("b-boton").bind("click", buscar)
    el("b-limpiar").bind("click", limpiar_busqueda)
    el("b-tabla").bind("click", clic_en_tabla)
    el("c-vec-boton").bind("click", calculadora_vec)
    el("t-boton").bind("click", calculadora_tabor)
    el("t-fam").value = "BCC/B2"
    el("d-texto").bind("input", filtrar_tabla)
    el("d-fam").bind("change", filtrar_tabla)
    el("d-ant").bind("click", lambda ev: cambiar_pagina(-1))
    el("d-sig").bind("click", lambda ev: cambiar_pagina(1))
    el("d-csv").bind("click", descargar_csv)
    filtrar_tabla()
    window.bind("resize", al_cambiar_tamano)

    inicial = window.location.hash.replace("#", "")
    if inicial not in [p.id for p in document.select(".pestana")]:
        inicial = "inicio"
    mostrar_pestana(inicial)


iniciar()
