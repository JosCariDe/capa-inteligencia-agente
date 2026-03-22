# 📡 API Reference — Capa de Inteligencia

Referencia completa de los endpoints que expone este servicio.
Destinada a la **capa de orquestación** que integra con Dialogflow Fulfillment.

> **Base URL local:** `http://localhost:5000`
> **Base URL producción:** `https://<APP_NAME>.azurewebsites.net`

---

## Convención de respuestas

Todas las respuestas incluyen el campo `"ok": bool` para indicar éxito o fallo.
Los errores siempre tienen el campo `"error": string` con la descripción.

```json
// Éxito
{ "ok": true, ... }

// Error
{ "ok": false, "error": "descripción del problema" }
```

---

## POST `/chat`

Envía un mensaje al agente Azure AI y retorna su respuesta.
Este es el **endpoint principal** que debe llamar la capa de orquestación.

### Request

```http
POST /chat
Content-Type: application/json
```

```json
{
  "message":    "¿Cuánto cuesta el semestre?",
  "session_id": "projects/mi-proyecto/agent/sessions/abc123"
}
```

| Campo        | Tipo   | Requerido | Descripción |
|--------------|--------|-----------|-------------|
| `message`    | string | ✅ Sí     | Texto del usuario |
| `session_id` | string | ❌ No     | ID de sesión para mantener contexto. Se recomienda pasar el `session` de Dialogflow directamente. Default: `"default"` |

### Respuesta exitosa `200`

```json
{
  "ok":        true,
  "response":  "El semestre tiene un costo de $X según el programa...",
  "thread_id": "thread_abc123xyz",
  "is_new":    false
}
```

| Campo       | Tipo    | Descripción |
|-------------|---------|-------------|
| `response`  | string  | Texto de respuesta del agente Azure |
| `thread_id` | string  | ID del thread Azure usado (útil para debug) |
| `is_new`    | bool    | `true` si se creó un thread nuevo para esta sesión |

### Errores

| Código | Causa |
|--------|-------|
| `400`  | `message` vacío o no enviado |
| `500`  | Error interno al comunicarse con Azure |
| `503`  | Servicio Azure no disponible (problema de conexión al iniciar) |

### Ejemplo — cómo usarlo desde la capa de orquestación

```javascript
// Recibiendo el webhook de Dialogflow
const sessionId  = req.body.session;          // ID único por usuario
const userText   = req.body.queryResult.queryText;

const res = await fetch("http://localhost:5000/chat", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ message: userText, session_id: sessionId })
});

const data = await res.json();

// Mapear al formato Dialogflow fulfillment (responsabilidad de orquestación)
return {
  fulfillmentText: data.ok ? data.response : "Lo siento, hubo un error."
};
```

---

## POST `/chat/reset`

Elimina el thread de una sesión específica o de todas las sesiones activas.
Útil cuando el usuario quiere empezar una conversación nueva desde cero.

### Request — limpiar sesión específica

```http
POST /chat/reset
Content-Type: application/json
```

```json
{
  "session_id": "projects/mi-proyecto/agent/sessions/abc123"
}
```

### Request — limpiar todas las sesiones

```json
{}
```

### Respuesta `200`

```json
{
  "ok":      true,
  "cleared": 1
}
```

| Campo     | Tipo | Descripción |
|-----------|------|-------------|
| `cleared` | int  | Número de sesiones eliminadas (`0` si la sesión no existía) |

---

## GET `/chat/history`

Retorna el historial completo de mensajes de una sesión.

### Request

```http
GET /chat/history?session_id=projects/mi-proyecto/agent/sessions/abc123
```

| Parámetro    | Requerido | Default     |
|--------------|-----------|-------------|
| `session_id` | ❌ No     | `"default"` |

### Respuesta exitosa `200`

```json
{
  "ok":        true,
  "thread_id": "thread_abc123xyz",
  "messages": [
    { "role": "user",      "content": "¿Cuánto cuesta el semestre?" },
    { "role": "assistant", "content": "El semestre tiene un costo de..." },
    { "role": "user",      "content": "¿Y hay descuentos?" },
    { "role": "assistant", "content": "Sí, existen los siguientes descuentos..." }
  ],
  "total": 4
}
```

### Error `404`

```json
{
  "ok":    false,
  "error": "Sesión 'xyz' no encontrada."
}
```

> La sesión solo existe si se ha enviado al menos un mensaje con ese `session_id` desde que el servidor arrancó. Las sesiones no persisten entre reinicios del servidor.

---

## GET `/health`

Estado del servicio. Útil para monitoreo y para que la orquestación verifique disponibilidad antes de llamar a `/chat`.

### Request

```http
GET /health
```

### Respuesta `200`

```json
{
  "ok":              true,
  "azure_connected": true,
  "endpoint":        "https://jdnar-mgoofqnv-eastus2.services.ai.azure.com/...",
  "agent_id":        "asst_GYQxes4ermiA2RDOyXXHjsXR",
  "active_sessions": 3
}
```

| Campo             | Tipo   | Descripción |
|-------------------|--------|-------------|
| `azure_connected` | bool   | `false` si hubo error al iniciar el cliente Azure |
| `active_sessions` | int    | Número de threads de conversación activos en memoria |

---

## 📌 Notas de integración para la capa de orquestación

### Manejo del `session_id`

El `session_id` que Dialogflow envía en cada webhook request tiene este formato:

```
projects/{project-id}/agent/sessions/{session-id}
```

Pásalo directamente al campo `session_id` de `/chat`. Este servicio lo usa como clave para identificar el thread de conversación de cada usuario, manteniendo el contexto entre turnos.


### Timeouts

El agente Azure puede tardar entre 3-8 segundos dependiendo de la complejidad. Si se producen timeouts frecuentes, considera implementar respuestas asíncronas o un mensaje intermedio.
