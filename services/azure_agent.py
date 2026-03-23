"""
Capa de inteligencia - Servicio Azure AI Agent.

Responsabilidades:
- Mantener la conexión con Azure AI
- Gestionar threads de conversación por session_id
- Enviar mensajes y retornar respuestas crudas

NO conoce Dialogflow. Solo recibe texto y devuelve texto.
"""

from azure.ai.agents import AgentsClient
from azure.ai.agents.models import ListSortOrder
import os
from azure.identity import DefaultAzureCredential, ManagedIdentityCredential, AzureCliCredential

from config import AZURE_ENDPOINT, AGENT_ID

# ── Conexión ──────────────────────────────────────────────────────────────────

_client: AgentsClient | None = None
_agent = None

def _get_credential():
    """
    Usa ManagedIdentity en producción (Azure App Service)
    y AzureCli en local automáticamente.
    """
    if os.getenv("WEBSITE_INSTANCE_ID"):  # Variable que Azure App Service siempre tiene
        print("☁️  Entorno Azure detectado → usando ManagedIdentityCredential")
        return ManagedIdentityCredential()
    else:
        print("💻 Entorno local detectado → usando AzureCliCredential")
        return AzureCliCredential()

def init_client():
    """Inicializa el cliente Azure AI. Llamar una sola vez al arrancar."""
    global _client, _agent
    try:
        credential = _get_credential() 
        print("🔧 Conectando a Azure AI...")
        print(f"   Endpoint : {AZURE_ENDPOINT}")
        print(f"   Agent ID : {AGENT_ID}")

        _client = AgentsClient(
            endpoint=AZURE_ENDPOINT,
            credential = credential
        )
        _agent = _client.get_agent(AGENT_ID)
        print(f"✅ Agente listo → {_agent.id} ({_agent.name})")

    except Exception as e:
        print(f"❌ Error al conectar con Azure: {e}")
        _client = None
        _agent  = None


def is_ready() -> bool:
    """Devuelve True si el cliente y el agente están disponibles."""
    return _client is not None and _agent is not None


# ── Gestión de sesiones (threads) ─────────────────────────────────────────────

_sessions: dict = {}   # { session_id: thread }


def session_exists(session_id: str) -> bool:
    return session_id in _sessions


def get_active_sessions() -> int:
    return len(_sessions)


def clear_session(session_id: str) -> bool:
    """Elimina un thread específico. Retorna True si existía."""
    if session_id in _sessions:
        del _sessions[session_id]
        return True
    return False


def clear_all_sessions() -> int:
    """Elimina todos los threads. Retorna la cantidad eliminada."""
    count = len(_sessions)
    _sessions.clear()
    return count


def get_thread_id(session_id: str) -> str | None:
    thread = _sessions.get(session_id)
    return thread.id if thread else None


# ── Envío de mensajes ─────────────────────────────────────────────────────────

def send_message(user_message: str, session_id: str = "default") -> dict:
    """
    Envía un mensaje al agente Azure y devuelve la respuesta.

    Args:
        user_message: Texto del usuario.
        session_id:   Identificador de la conversación (e.g. ID de sesión de Dialogflow).

    Returns:
        {
            "ok":        bool,
            "response":  str | None,   # Texto de respuesta del agente
            "thread_id": str | None,   # ID del thread Azure usado
            "is_new":    bool,         # True si se creó un thread nuevo
            "error":     str | None    # Mensaje de error si ok=False
        }
    """
    if not is_ready():
        return _err("Servicio Azure no disponible.")

    is_new = session_id not in _sessions

    try:
        # Obtener o crear thread
        if is_new:
            thread = _client.threads.create()
            _sessions[session_id] = thread
            print(f"📝 Nuevo thread {thread.id[:20]}… → sesión {session_id[-20:]}")
        else:
            thread = _sessions[session_id]
            print(f"♻️  Thread existente {thread.id[:20]}…")

        # Enviar mensaje
        _client.messages.create(
            thread_id=thread.id,
            role="user",
            content=user_message
        )

        # Ejecutar agente
        run = _client.runs.create_and_process(
            thread_id=thread.id,
            agent_id=_agent.id
        )

        if run.status == "failed":
            error_msg = str(getattr(run, "last_error", "Error desconocido"))
            print(f"❌ Run fallido: {error_msg}")
            return _err(error_msg, thread.id)

        # Obtener respuesta más reciente del asistente
        messages = _client.messages.list(
            thread_id=thread.id,
            order=ListSortOrder.DESCENDING
        )

        for msg in messages:
            if msg.role == "assistant" and msg.text_messages:
                response_text = msg.text_messages[-1].text.value
                print(f"✅ Respuesta ({len(response_text)} chars)")
                return {
                    "ok":        True,
                    "response":  response_text,
                    "thread_id": thread.id,
                    "is_new":    is_new,
                    "error":     None
                }

        return _err("El agente no generó respuesta.", thread.id)

    except Exception as e:
        import traceback
        traceback.print_exc()
        return _err(str(e))


def get_history(session_id: str) -> dict:
    """
    Retorna el historial de mensajes de una sesión.

    Returns:
        {
            "ok":       bool,
            "thread_id": str,
            "messages": [ { "role": str, "content": str } ],
            "total":    int,
            "error":    str | None
        }
    """
    if session_id not in _sessions:
        return _err(f"Sesión '{session_id}' no encontrada.")

    try:
        thread = _sessions[session_id]
        raw = _client.messages.list(
            thread_id=thread.id,
            order=ListSortOrder.ASCENDING
        )
        messages = [
            {"role": msg.role, "content": msg.text_messages[-1].text.value}
            for msg in raw if msg.text_messages
        ]
        return {
            "ok":        True,
            "thread_id": thread.id,
            "messages":  messages,
            "total":     len(messages),
            "error":     None
        }
    except Exception as e:
        return _err(str(e))


# ── Helpers ───────────────────────────────────────────────────────────────────

def _err(msg: str, thread_id: str | None = None) -> dict:
    return {
        "ok":        False,
        "response":  None,
        "thread_id": thread_id,
        "is_new":    False,
        "error":     msg
    }