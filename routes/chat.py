"""
Rutas principales de la capa de inteligencia.

Contrato con la capa de orquestación:
────────────────────────────────────────────────────────────────────────────────
POST /chat
  Body:  { "message": str, "session_id": str (opcional) }
  200:   { "ok": true,  "response": str, "thread_id": str, "is_new": bool }
  400:   { "ok": false, "error": str }
  503:   { "ok": false, "error": str }

POST /chat/reset
  Body:  { "session_id": str } | {}       (vacío = limpiar todas)
  200:   { "ok": true, "cleared": int }

GET  /chat/history?session_id=<id>
  200:   { "ok": true, "thread_id": str, "messages": [...], "total": int }
  404:   { "ok": false, "error": str }
────────────────────────────────────────────────────────────────────────────────
"""

from flask import Blueprint, request, jsonify
import services.azure_agent as agent_svc

chat_bp = Blueprint("chat", __name__, url_prefix="/chat")


@chat_bp.post("")
def chat():
    """
    Endpoint principal.
    Recibe un mensaje y session_id, devuelve la respuesta del agente.
    La capa de orquestación es responsable de mapear esto a Dialogflow fulfillment.
    """
    data = request.get_json(force=True) or {}

    message    = data.get("message", "").strip()
    session_id = data.get("session_id", "default")

    if not message:
        return jsonify({"ok": False, "error": "El campo 'message' es requerido."}), 400

    if not agent_svc.is_ready():
        return jsonify({"ok": False, "error": "Servicio Azure no disponible."}), 503

    result = agent_svc.send_message(message, session_id)

    if not result["ok"]:
        return jsonify({"ok": False, "error": result["error"]}), 500

    return jsonify({
        "ok":        True,
        "response":  result["response"],
        "thread_id": result["thread_id"],
        "is_new":    result["is_new"]
    })


@chat_bp.post("/reset")
def reset():
    """Limpia una sesión específica o todas."""
    data       = request.get_json(force=True) or {}
    session_id = data.get("session_id")

    if session_id:
        removed = agent_svc.clear_session(session_id)
        return jsonify({"ok": True, "cleared": 1 if removed else 0})

    count = agent_svc.clear_all_sessions()
    return jsonify({"ok": True, "cleared": count})


@chat_bp.get("/history")
def history():
    """Retorna el historial de mensajes de una sesión."""
    session_id = request.args.get("session_id", "default")
    result     = agent_svc.get_history(session_id)

    if not result["ok"]:
        return jsonify({"ok": False, "error": result["error"]}), 404

    return jsonify(result)