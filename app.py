"""
Punto de entrada de la Capa de Inteligencia.

Arquitectura:
  [Usuario / Canal]
       ↓
  [Dialogflow ES]         ← detecta intents
       ↓
  [Capa de Orquestación]  ← mapea a/desde Dialogflow fulfillment  (compañero)
       ↓
  [Capa de Inteligencia]  ← este servicio, comunica con Azure AI   (tú)
       ↓
  [Azure AI Agent]
"""

from flask import Flask
from flask_cors import CORS

from config import AZURE_ENDPOINT, AGENT_ID
import services.azure_agent as agent_svc
from routes.chat  import chat_bp
from routes.admin import admin_bp

app = Flask(__name__)
CORS(app)

# Registrar blueprints
app.register_blueprint(chat_bp)
app.register_blueprint(admin_bp)

# ── Inicializar Azure AI ──────────────────────────────────────────────────────
# Se llama aquí (a nivel de módulo) para que funcione tanto con
# 'python app.py' (local) como con gunicorn en producción (Azure App Service)
agent_svc.init_client()

# ── Arranque local ────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("\n" + "=" * 55)
    print("  🧠 CAPA DE INTELIGENCIA  —  Azure AI Agent")
    print("=" * 55)
    print(f"  Endpoint : {AZURE_ENDPOINT}")
    print(f"  Agent ID : {AGENT_ID}")
    print(f"  Azure OK : {agent_svc.is_ready()}")
    print()
    print("  Endpoints expuestos (para capa de orquestación):")
    print("    POST  /chat            → enviar mensaje")
    print("    POST  /chat/reset      → limpiar sesión(es)")
    print("    GET   /chat/history    → historial de sesión")
    print("    GET   /health          → estado del servicio")
    print("=" * 55 + "\n")

    app.run(debug=True, port=5000, host="0.0.0.0")