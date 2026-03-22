"""
Rutas de administración y monitoreo.
"""

from flask import Blueprint, jsonify
import services.azure_agent as agent_svc
from config import AZURE_ENDPOINT, AGENT_ID

admin_bp = Blueprint("admin", __name__)


@admin_bp.get("/health")
def health():
    """Estado del servicio. Útil para monitoreo y para que orquestación verifique disponibilidad."""
    return jsonify({
        "ok":              True,
        "azure_connected": agent_svc.is_ready(),
        "endpoint":        AZURE_ENDPOINT,
        "agent_id":        AGENT_ID,
        "active_sessions": agent_svc.get_active_sessions()
    })