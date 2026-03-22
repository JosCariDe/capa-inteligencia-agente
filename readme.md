# 🧠 Capa de Inteligencia — Azure AI Agent

Servicio Flask que actúa como **capa de inteligencia**.
Gestiona la comunicación con el agente Azure AI y expone endpoints simples para que la **capa de orquestación** (Dialogflow Fulfillment) los consuma.

```
[Usuario / Canal]
      ↓
[Dialogflow ES]          ← detecta intents
      ↓
[Capa de Orquestación]   ← mapea Dialogflow fulfillment  
      ↓
[Capa de Inteligencia]   ← este servicio                  
      ↓
[Azure AI Agent]
```

---

## 📁 Estructura del proyecto

```
webhook_dialogflow/
├── app.py                  # Entry point — arranca el servidor
├── config.py               # Variables de entorno
├── .env                    # Credenciales 
├── requirements.txt
├── services/
│   └── azure_agent.py      # Lógica Azure AI (threads, mensajes, sesiones)
├── routes/
│   ├── chat.py             # POST /chat y auxiliares
│   └── admin.py            # GET /health
└── test_connection.py      # Script de diagnóstico
```

---

## ⚙️ Instalación y configuración

### 1. Entorno virtual

```powershell
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Mac/Linux
pip install -r requirements.txt
```

### 2. Variables de entorno

Crea un archivo `.env` en la raíz:

```env
AZURE_ENDPOINT=https://tu-proyecto.services.ai.azure.com/api/projects/tu-proyecto-id
AGENT_ID=asst_xxxxxxxxxxxxxxxx
```

### 3. Autenticación Azure

```powershell
az login
az account show   # verificar cuenta activa
```

### 4. Arrancar el servidor

```powershell
python app.py
```

Deberías ver:

```
🧠 CAPA DE INTELIGENCIA  —  Azure AI Agent
Endpoint : https://...
Agent ID : asst_...
Azure OK : True
```

---

## 🔌 Endpoints expuestos

Documentación detallada → [`API_REFERENCE.md`](./API_REFERENCE.md)

| Método | Ruta            | Descripción                          |
|--------|-----------------|--------------------------------------|
| POST   | `/chat`         | Enviar mensaje, obtener respuesta    |
| POST   | `/chat/reset`   | Limpiar sesión(es)                   |
| GET    | `/chat/history` | Historial de mensajes de una sesión  |
| GET    | `/health`       | Estado del servicio                  |

---

## 🧪 Prueba rápida

```powershell
# Verificar que el servicio está vivo
curl http://localhost:5000/health

# Enviar un mensaje
curl -X POST http://localhost:5000/chat `
  -H "Content-Type: application/json" `
  -d '{"message": "Hola", "session_id": "test-001"}'
```

