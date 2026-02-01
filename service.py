import asyncio
import os
import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import gradio as gr
from mlx_lm import load, generate

# ==========================================
# 🔑 CONFIGURACIÓN
# ==========================================
def get_hf_token():
    # Construimos la ruta al archivo
    token_path = os.path.join(".env", "hf.token")
    
    try:
        with open(token_path, "r") as f:
            return f.read().strip()
    except FileNotFoundError:
        print("Error: No se encontró el archivo .env/hf.token")
        return None

# Ahora lo usas así:
HF_TOKEN = get_hf_token()
os.environ["HF_TOKEN"] = HF_TOKEN
MODEL_ID = "mlx-community/gemma-3-27b-it-4bit"
SSL_CERT = "cert.pem"
SSL_KEY = "key.pem"

# ==========================================
# 🧠 CARGA DEL MODELO (Global)
# ==========================================
print(f"🍏 Iniciando Servidor MLX (Modo API + UI)...")
try:
    model, tokenizer = load(MODEL_ID)
    print("✅ Modelo cargado en memoria RAM.")
except Exception as e:
    print(f"❌ Error cargando: {e}")
    exit()

# ==========================================
# 🧱 ESTRUCTURAS DE DATOS (Para la API)
# ==========================================
# Esto define qué espera recibir el servicio desde el agente
class Message(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    messages: List[Message]
    max_tokens: int = 4096
    temperature: float = 0.7

# ==========================================
# ⚙️ LÓGICA CENTRAL DE GENERACIÓN
# ==========================================
def core_generate(messages_list: List[Dict[str, str]], max_tokens, temperature):
    """Función pura que usa el modelo, compartida por API y UI"""
    
    # Aplicar chat template
    if hasattr(tokenizer, "apply_chat_template") and tokenizer.chat_template:
        prompt = tokenizer.apply_chat_template(messages_list, tokenize=False, add_generation_prompt=True)
    else:
        # Fallback básico si falla el template
        prompt = f"User: {messages_list[-1]['content']}\nAssistant:"

    print(f"🤖 Generando... (Input tokens aprox: {len(prompt)/4})")

    try:
        response = generate(
            model,
            tokenizer,
            prompt=prompt,
            verbose=True, # Muestra output en la consola del servidor
            max_tokens=max_tokens,
            temperature=temperature
        )
    except TypeError:
        # Fallback para versiones viejas de mlx_lm
        response = generate(
            model,
            tokenizer,
            prompt=prompt,
            verbose=True,
            max_tokens=max_tokens
        )
    return response

# ==========================================
# 🚀 APLICACIÓN FASTAPI
# ==========================================
app = FastAPI(title="Servidor Gemma 3 MLX")

MODEL_LOCK = asyncio.Lock()

@app.post("/chat")
async def api_chat(request: ChatRequest):
    try:
        messages_data = [msg.model_dump() for msg in request.messages]
        
        # 3. USAR EL CANDADO AQUÍ
        # Esto pone en "espera" a cualquier otra petición mientras se genera esta
        async with MODEL_LOCK:
            response_text = core_generate(
                messages_data, 
                request.max_tokens, 
                request.temperature
            )
        
        return {"response": response_text, "status": "success"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ==========================================
# 🎨 UI GRADIO (Adaptada)
# ==========================================
def gradio_wrapper(message, history):
    # Convertimos el formato de Gradio al formato estándar de lista de diccionarios
    messages = []
    for turn in history:
         # Manejo flexible de historial (tuplas o dicts)
        if isinstance(turn, (list, tuple)):
            if turn[0]: messages.append({"role": "user", "content": str(turn[0])})
            if turn[1]: messages.append({"role": "model", "content": str(turn[1])})
        elif isinstance(turn, dict):
            messages.append(turn)
            
    messages.append({"role": "user", "content": message})
    print(messages)
    return core_generate(messages, 4096, 0.7)

with gr.Blocks() as demo:
    gr.Markdown("# 🤖 Gemma 3 (27B) - API & UI")
    chatbot = gr.Chatbot()
    msg = gr.Textbox(label="Mensaje")
    clear = gr.ClearButton([msg, chatbot])
    msg.submit(gradio_wrapper, [msg, chatbot], chatbot)

# Montamos Gradio DENTRO de FastAPI en la ruta /ui
app = gr.mount_gradio_app(app, demo, path="/ui")

# ==========================================
# 🏁 ARRANQUE
# ==========================================
if __name__ == "__main__":
    # Corremos todo con Uvicorn
    # Nota: Si usas SSL, agrega ssl_keyfile y ssl_certfile aquí
    uvicorn.run(
        app, 
        host="0.0.0.0", 
        port=7860,
        ssl_keyfile=SSL_KEY, 
        ssl_certfile=SSL_CERT
    )