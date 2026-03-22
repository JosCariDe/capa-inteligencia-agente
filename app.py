# app.py
from flask import Flask, request, jsonify
from flask_cors import CORS
from azure.ai.agents import AgentsClient
from azure.ai.agents.models import ListSortOrder
from azure.identity import AzureCliCredential
import os
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
CORS(app)

AZURE_ENDPOINT = os.getenv("AZURE_ENDPOINT")
AGENT_ID = os.getenv("AGENT_ID")

print("🔧 Configurando conexión a Azure...")
print(f"📍 Endpoint: {AZURE_ENDPOINT}")
print(f"🤖 Agent ID: {AGENT_ID}")

try:
    credential = AzureCliCredential()
    client = AgentsClient(
        endpoint=AZURE_ENDPOINT,
        credential=credential
    )

    agent = client.get_agent(AGENT_ID)
    print(f"✅ Agente cargado: {agent.id} | Nombre: {agent.name}")

except Exception as e:
    print(f"❌ Error al conectar: {e}")
    client = None
    agent = None

# Diccionario para almacenar threads por sesión
sessions = {}


# ============================================================
# FUNCIÓN: Enviar mensaje al agente
# ============================================================

def send_message_to_agent(user_message, session_id="default"):
    global sessions

    try:
        # Obtener o crear thread para esta sesión
        if session_id in sessions:
            thread = sessions[session_id]
            print(f"♻️  Reutilizando thread: {thread.id}")
        else:
            thread = client.threads.create()
            sessions[session_id] = thread
            print(f"📝 Nuevo thread: {thread.id} para sesión: {session_id[-20:]}")

        # Enviar mensaje del usuario
        print(f"💬 Enviando: {user_message[:50]}...")
        client.messages.create(
            thread_id=thread.id,
            role="user",
            content=user_message
        )

        # Ejecutar el agente
        print("🤖 Ejecutando agente...")
        run = client.runs.create_and_process(
            thread_id=thread.id,
            agent_id=agent.id
        )

        if run.status == "failed":
            error_msg = str(run.last_error) if hasattr(run, 'last_error') else "Error desconocido"
            print(f"❌ El agente falló: {error_msg}")
            return None, error_msg

        print(f"✅ Estado: {run.status}")

        # Obtener la respuesta más reciente
        messages = client.messages.list(
            thread_id=thread.id,
            order=ListSortOrder.DESCENDING
        )

        for msg in messages:
            if msg.role == "assistant" and msg.text_messages:
                response_text = msg.text_messages[-1].text.value
                print(f"✅ Respuesta: {response_text[:100]}...")
                return response_text, None

        return None, "No se recibió respuesta del agente"

    except Exception as e:
        print(f"❌ Error: {str(e)}")
        import traceback
        traceback.print_exc()
        return None, str(e)


# ============================================================
# ENDPOINT: Webhook para Dialogflow
# ============================================================

@app.route('/webhook', methods=['POST'])
def dialogflow_webhook():
    try:
        if client is None or agent is None:
            return jsonify({
                "fulfillmentText": "⚠️ Servicio no disponible. Intenta más tarde."
            })

        req = request.get_json(force=True)

        session_id = req.get('session', 'dialogflow-default')
        query_result = req.get('queryResult', {})
        user_message = query_result.get('queryText', '')
        intent_name = query_result.get('intent', {}).get('displayName', 'unknown')

        print(f"\n{'='*50}")
        print(f"📨 DIALOGFLOW WEBHOOK")
        print(f"🎯 Intent: {intent_name}")
        print(f"💬 Mensaje: {user_message}")
        print(f"🔑 Session: ...{session_id[-25:]}")
        print(f"{'='*50}")

        response_text, error = send_message_to_agent(user_message, session_id)

        if error:
            print(f"❌ Error: {error}")
            response_text = "Disculpa, tuve un problema. ¿Puedes intentar de nuevo?"

        print(f"📤 Respuesta a Dialogflow: {response_text[:80]}...\n")

        return jsonify({"fulfillmentText": response_text})

    except Exception as e:
        print(f"❌ Error en webhook: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"fulfillmentText": "Ocurrió un error. Intenta de nuevo."})


# ============================================================
# ENDPOINT: Chat directo
# ============================================================

@app.route('/chat', methods=['POST'])
def chat():
    try:
        if client is None or agent is None:
            return jsonify({"error": "Azure no conectado"}), 500

        data = request.json
        user_message = data.get('message', '')

        if not user_message:
            return jsonify({"error": "No se proporcionó mensaje"}), 400

        response_text, error = send_message_to_agent(user_message, "direct-chat")

        if error:
            return jsonify({"error": error}), 500

        return jsonify({
            "response": response_text,
            "thread_id": sessions.get("direct-chat").id if "direct-chat" in sessions else None
        })

    except Exception as e:
        print(f"❌ Error: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# ============================================================
# ENDPOINTS AUXILIARES
# ============================================================

@app.route('/reset', methods=['POST'])
def reset_conversation():
    data = request.get_json(force=True) if request.data else {}
    session_id = data.get('session_id')

    if session_id and session_id in sessions:
        del sessions[session_id]
        return jsonify({"message": "Sesión eliminada"})
    else:
        count = len(sessions)
        sessions.clear()
        return jsonify({"message": f"{count} sesiones eliminadas"})


@app.route('/history', methods=['GET'])
def get_history():
    session_id = request.args.get('session_id', 'direct-chat')

    if session_id not in sessions:
        return jsonify({"error": "Sesión no encontrada"}), 404

    try:
        thread = sessions[session_id]
        messages = client.messages.list(
            thread_id=thread.id,
            order=ListSortOrder.ASCENDING
        )

        history = []
        for msg in messages:
            if msg.text_messages:
                history.append({
                    "role": msg.role,
                    "content": msg.text_messages[-1].text.value
                })

        return jsonify({
            "thread_id": thread.id,
            "messages": history,
            "total": len(history)
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/health', methods=['GET'])
def health():
    return jsonify({
        "status": "ok",
        "azure_connected": client is not None and agent is not None,
        "endpoint": AZURE_ENDPOINT,
        "agent_id": AGENT_ID,
        "active_sessions": len(sessions)
    })


# ============================================================
# MAIN
# ============================================================

if __name__ == '__main__':
    print("\n" + "="*60)
    print("🚀 SERVIDOR FLASK + DIALOGFLOW WEBHOOK")
    print("="*60)
    print(f"📍 Endpoint: {AZURE_ENDPOINT}")
    print(f"🤖 Agent ID: {AGENT_ID}")
    print(f"🔐 Azure conectado: {client is not None and agent is not None}")
    print(f"\n📝 Endpoints:")
    print(f"   POST /webhook  - Para Dialogflow ⭐")
    print(f"   POST /chat     - Chat directo")
    print(f"   POST /reset    - Reiniciar sesiones")
    print(f"   GET  /history  - Ver historial")
    print(f"   GET  /health   - Estado del servidor")
    print(f"\n🌐 Servidor: http://localhost:5000")
    print("="*60 + "\n")

    app.run(debug=True, port=5000, host='0.0.0.0')