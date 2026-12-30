import sys
import os
import traceback
from http.server import BaseHTTPRequestHandler

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-type', 'text/plain; charset=utf-8')
        self.end_headers()
        
        diag = []
        diag.append(f"Python Version : {sys.version}")
        diag.append(f"Platform       : {sys.platform}")
        diag.append(f"Current Dir    : {os.getcwd()}")
        diag.append(f"Files in Dir   : {os.listdir('.')}")
        
        # Test de l'import de FastAPI
        try:
            import fastapi
            diag.append(f"FastAPI import : OK (Version {fastapi.__version__})")
        except Exception as e:
            diag.append(f"FastAPI import : FAILED -> {e}")
            diag.append(traceback.format_exc())

        # Test de l'import de Pydantic
        try:
            import pydantic
            diag.append(f"Pydantic import: OK (Version {pydantic.__version__})")
        except Exception as e:
            diag.append(f"Pydantic import: FAILED -> {e}")
            diag.append(traceback.format_exc())

        report = "\n".join(diag)
        self.wfile.write(report.encode('utf-8'))
