import streamlit as st
import requests
import uuid
import urllib3
import importlib
import json
import re
import sys
import os  # <--- ESTE ES EL QUE FALTABA O SE PERDIÓ
import time
import threading
import subprocess
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor

# Configuración
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
API_URL = "https://localhost:7860/chat"

# ==========================================
# 📟 LOGGING EN CONSOLA (Para que veas qué pasa)
# ==========================================
def log_console(msg, type="info"):
    """Imprime en la terminal donde corre streamlit"""
    colors = {
        "info": "\033[94m🔵 [INFO]\033[0m",    # Azul
        "success": "\033[92m✅ [OK]\033[0m",    # Verde
        "warn": "\033[93m⚠️ [WARN]\033[0m",    # Amarillo
        "error": "\033[91m❌ [ERROR]\033[0m",  # Rojo
        "ai": "\033[95m🤖 [AI]\033[0m",        # Magenta
    }
    prefix = colors.get(type, "[LOG]")
    print(f"{prefix} {msg}")
    sys.stdout.flush()

# ==========================================
# 🛠️ UTILIDADES
# ==========================================

def extract_json(text):
    """Intenta extraer un bloque JSON de un texto sucio"""
    # 1. Buscar bloques ```json
    match = re.search(r'```json\s*([\s\S]*?)\s*```', text)
    if match: return match.group(1)
    
    # 2. Buscar bloques ``` genéricos
    match_code = re.search(r'```\s*([\s\S]*?)\s*```', text)
    if match_code: return match_code.group(1)
    
    # 3. Buscar estructura de lista [...] o dict {...}
    match_list = re.search(r'(\[\s*\{.*\}\s*\])', text, re.DOTALL)
    if match_list: return match_list.group(1)
    
    return text

def call_ai_api(messages, max_tokens=2048, temperature=0.7):
    log_console(f"Enviando a API ({len(messages)} msgs)...", "ai")
    payload = {"messages": messages, "max_tokens": max_tokens, "temperature": temperature}
    try:
        response = requests.post(API_URL, json=payload, verify=False)
        if response.status_code == 200:
            res_text = response.json().get("response").strip()
            log_console("Respuesta recibida.", "ai")
            return res_text
        else:
            log_console(f"Error API: {response.status_code}", "error")
            return None
    except Exception as e:
        log_console(f"Exception API: {e}", "error")
        return None

def generate_plan(user_input):
    """Genera el plan de acción usando el prompt de planificación"""
    log_console(f"Planificando para: '{user_input}'", "info")
    
    try:
        with open("planning.prompt", "r", encoding="utf-8") as f:
            template = f.read()
    except FileNotFoundError:
        # Fallback de emergencia
        return [{"tool": "general_chat", "instruction": user_input, "description": "Chat directo"}]

    # ---------------------------------------------------------
    # CORRECCIÓN AQUÍ: Usamos .replace en vez de .format
    # para evitar conflictos con las llaves {} del JSON en el prompt
    # ---------------------------------------------------------
    prompt = template.replace("{user_input}", user_input)
    
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    input_with_time = f"{user_input} (Contexto Temporal: {now_str})"
    
    prompt = template.replace("{input_with_time}", input_with_time)

    response = call_ai_api([{"role": "user", "content": prompt}], temperature=0.2)
    
    if not response:
        return None

    try:
        json_str = extract_json(response)
        plan = json.loads(json_str)
        if isinstance(plan, list):
            log_console(f"Plan generado: {len(plan)} pasos.", "success")
            return plan
        else:
            log_console("El plan no es una lista válida.", "error")
            return None
    except Exception as e:
        log_console(f"Error parseando plan: {e}\nRaw: {response}", "error")
        return None

def execute_step(step_data):
    """Carga el módulo dinámicamente y ejecuta un paso"""
    tool = step_data.get("tool")
    instruction = step_data.get("instruction")
    
    log_console(f"Ejecutando herramienta: {tool}", "info")
    
    if tool == "general_chat":
        return call_ai_api([{"role": "user", "content": instruction}])

    try:
        module_name = f"modules.{tool}.{tool}"
        module = importlib.import_module(module_name)
        # Recargamos el módulo por si editaste el código sin reiniciar streamlit
        importlib.reload(module) 
        
        result = module.run(instruction, call_ai_api)
        log_console(f"Resultado {tool}: OK", "success")
        return result
    except Exception as e:
        log_console(f"Fallo en {tool}: {e}", "error")
        return f"❌ Error ejecutando {tool}: {str(e)}"


# ==========================================
# ⏰ SISTEMA DE ALERTAS (Background)
# ==========================================
def play_alert_sound(text):
    """Reproduce un sonido o habla en Mac/Linux"""
    try:
        # Intenta usar 'say' en Mac para hablar la alerta
        subprocess.run(["say", f"Alerta: {text}"], check=False)
        # O un sonido de sistema
        # subprocess.run(["afplay", "/System/Library/Sounds/Glass.aiff"], check=False) 
    except:
        # Fallback (beep de terminal)
        print('\a')

def background_task_checker():
    """
    Revisa tasks.json cada 10 segundos.
    Si encuentra una tarea con due_date cumplido y alert=true, avisa.
    Maneja archivos vacíos o corruptos automáticamente.
    """
    # Importante: Asegúrate de que esta ruta coincida con donde lo crea el task_manager
    # Si usas .created_files, ajusta la ruta aquí:
    # tasks_file = os.path.join(".created_files", "tasks.json")
    # Si lo tienes en la raíz:
    tasks_file = "tasks.json" 
    
    while True:
        try:
            if os.path.exists(tasks_file):
                # Intentamos leer
                try:
                    with open(tasks_file, "r", encoding="utf-8") as f:
                        content = f.read().strip()
                        if not content:
                            tasks = [] # Archivo vacío
                        else:
                            tasks = json.loads(content)
                except json.JSONDecodeError:
                    # Si el JSON está roto, asumimos lista vacía para no romper el loop
                    tasks = []

                # Si no había lista válida, inicializamos el archivo para arreglar el error futuro
                if not isinstance(tasks, list):
                    tasks = []
                    with open(tasks_file, "w", encoding="utf-8") as f:
                        json.dump(tasks, f)

                # --- Lógica de Alerta ---
                now = datetime.now()
                updated = False
                
                for task in tasks:
                    # Si tiene fecha, está pendiente y quiere alerta
                    if task.get("due_date") and task.get("status") == "pending" and task.get("alert"):
                        try:
                            due = datetime.strptime(task["due_date"], "%Y-%m-%d %H:%M:%S")
                            
                            # Si ya pasó la hora
                            if now >= due:
                                msg = f"⏰ ALERTA: {task['description']}"
                                print(f"\n\033[91m{msg}\033[0m")
                                play_alert_sound(task['description'])
                                
                                # Marcar como "notified"
                                task["status"] = "notified" 
                                updated = True
                        except ValueError:
                            # Fecha mal formateada, ignorar
                            pass
                
                # Solo escribimos si hubo cambios (alertas disparadas)
                if updated:
                    with open(tasks_file, "w", encoding="utf-8") as f:
                        json.dump(tasks, f, indent=4, ensure_ascii=False)
                        
        except Exception as e:
            # Loguear el error pero no detener el hilo
            print(f"Error en background checker: {e}")
            
        time.sleep(10) # Revisar cada 10 segundos

# ==========================================
# 🧠 GESTIÓN DE ESTADO
# ==========================================
if "messages" not in st.session_state:
    st.session_state.messages = []
if "executor" not in st.session_state:
    st.session_state.executor = ThreadPoolExecutor(max_workers=1)

# Variables de flujo
if "current_plan" not in st.session_state:
    st.session_state.current_plan = None # Lista de pasos
if "awaiting_confirmation" not in st.session_state:
    st.session_state.awaiting_confirmation = False
if "executing_plan" not in st.session_state:
    st.session_state.executing_plan = False
if "execution_logs" not in st.session_state:
    st.session_state.execution_logs = []

# ==========================================
# ⚡️ INICIO DEL temporizador de tareas (Modificado)
# ==========================================
if "background_thread_started" not in st.session_state:
    t = threading.Thread(target=background_task_checker, daemon=True)
    t.start()
    st.session_state.background_thread_started = True
    print("⏰ Hilo de alertas iniciado.")

# ==========================================
# 🎨 UI STREAMLIT
# ==========================================
st.set_page_config(page_title="Agente Planificador", page_icon="🏗️", layout="wide")
st.title("🏗️ Agente Arquitecto")

# 1. MOSTRAR HISTORIAL
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# 2. ZONA DE PLANIFICACIÓN (Solo visible si hay un plan pendiente de confirmación)
if st.session_state.awaiting_confirmation and st.session_state.current_plan:
    with st.container(border=True):
        st.subheader("📋 Plan Propuesto")
        st.info("El agente sugiere realizar las siguientes acciones:")
        
        for i, step in enumerate(st.session_state.current_plan):
            st.markdown(f"**{i+1}. {step.get('description', 'Acción')}** (`{step['tool']}`)")
            with st.expander("Ver detalle técnico"):
                st.code(step['instruction'])
        
        col1, col2 = st.columns(2)
        if col1.button("✅ Aprobar y Ejecutar", type="primary", use_container_width=True):
            st.session_state.awaiting_confirmation = False
            st.session_state.executing_plan = True
            st.rerun()
        
        if col2.button("❌ Cancelar", type="secondary", use_container_width=True):
            st.session_state.current_plan = None
            st.session_state.awaiting_confirmation = False
            st.session_state.messages.append({"role": "assistant", "content": "Plan cancelado."})
            st.rerun()

# 3. ZONA DE EJECUCIÓN (Ejecuta en UI para ver progreso real)
if st.session_state.executing_plan:
    with st.status("Ejecutando plan...", expanded=True) as status:
        full_report = []
        for i, step in enumerate(st.session_state.current_plan):
            st.write(f"⚙️ **Paso {i+1}:** {step['description']}...")
            
            # Ejecución síncrona para que el usuario vea el progreso paso a paso
            output = execute_step(step)
            
            st.write(f"📄 Resultado:")
            st.code(output)
            full_report.append(f"### Paso {i+1}: {step['description']}\n{output}")
        
        status.update(label="¡Plan Completado!", state="complete", expanded=False)
        
        # Guardar resultado final
        final_response = "\n\n".join(full_report)
        st.session_state.messages.append({"role": "assistant", "content": final_response})
        
        # Limpiar estado
        st.session_state.current_plan = None
        st.session_state.executing_plan = False
        st.rerun()

# 4. INPUT DE USUARIO
if not st.session_state.awaiting_confirmation and not st.session_state.executing_plan:
    if prompt := st.chat_input("¿Qué hacemos hoy?"):
        st.session_state.messages.append({"role": "user", "content": prompt})
        
        # Generamos el plan (Esto podría ir en hilo, pero es rápido)
        with st.spinner("Analizando requerimientos y diseñando plan..."):
            plan = generate_plan(prompt)
        
        if plan:
            st.session_state.current_plan = plan
            # Si es solo charla, ejecutamos directo
            if len(plan) == 1 and plan[0]["tool"] == "general_chat":
                st.session_state.executing_plan = True
            else:
                # Si son acciones complejas, pedimos permiso
                st.session_state.awaiting_confirmation = True
        else:
            st.error("No se pudo generar un plan. Revisa la consola.")
            
        st.rerun()