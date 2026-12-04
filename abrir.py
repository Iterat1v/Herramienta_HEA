# abre el buscador: levanta un servidor en mi computadora y lo muestra en el navegador.
# no necesita internet. para cerrarlo, se cierra esta ventana.
import functools
import http.server
import webbrowser
from pathlib import Path

PUERTO = 8600
carpeta = str(Path(__file__).parent)
Manejador = functools.partial(http.server.SimpleHTTPRequestHandler, directory=carpeta)
servidor = http.server.ThreadingHTTPServer(("127.0.0.1", PUERTO), Manejador)
print(f"Buscador abierto en http://localhost:{PUERTO}  (no cierres esta ventana)")
webbrowser.open(f"http://localhost:{PUERTO}")
servidor.serve_forever()
