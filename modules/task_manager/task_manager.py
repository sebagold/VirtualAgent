import os
import json
import re
from datetime import datetime

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.abspath(os.path.join(CURRENT_DIR, "..", ".."))
TASKS_FILE = os.path.join(ROOT_DIR, "tasks.json") # Archivo persistente
PROMPT_FILE = os.path.join(CURRENT_DIR, "task_manager.prompt")

def log(msg):
    print(f"\033[94m[TASK_MANAGER]\033[0m {msg}")

def load_tasks():
    if not os.path.exists(TASKS_FILE):
        return []
    try:
        with open(TASKS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return []

def save_tasks(tasks):
    with open(TASKS_FILE, "w", encoding="utf-8") as f:
        json.dump(tasks, f, indent=4, ensure_ascii=False)

def extract_json(text):
    match = re.search(r'(\{.*\})', text, re.DOTALL)
    if match: return match.group(1)
    return text

def run(user_instruction, api_func):
    log(f"Procesando: {user_instruction}")
    
    # 1. Preparar Prompt con la HORA ACTUAL (Crucial para la IA)
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    try:
        with open(PROMPT_FILE, "r", encoding="utf-8") as f:
            template = f.read()
    except:
        return "Error: Falta task_manager.prompt"

    # Inyectamos la hora actual en el prompt
    final_prompt = template.replace("{user_input}", user_instruction)
    final_prompt = final_prompt.replace("{current_time}", now_str)
    
    # 2. Consultar IA
    response = api_func([{"role": "user", "content": final_prompt}], temperature=0.1)
    
    try:
        clean_json = extract_json(response)
        data = json.loads(clean_json)
        action = data.get("action")
        
        current_tasks = load_tasks()
        output_msg = ""

        # --- ACCIÓN: AGREGAR ---
        if action == "add":
            new_tasks = data.get("tasks", [])
            for t in new_tasks:
                t["status"] = "pending"
                t["created_at"] = now_str
                current_tasks.append(t)
            save_tasks(current_tasks)
            return f"✅ Tarea(s) guardada(s). Total pendientes: {len(current_tasks)}"

        # --- ACCIÓN: LISTAR ---
        elif action == "list":
            if not current_tasks:
                return "📂 No tienes tareas pendientes."
            
            report = ["**📋 Lista de Tareas:**"]
            for idx, t in enumerate(current_tasks):
                alert_icon = "⏰" if t.get("due_date") else "📌"
                time_str = f" (Para: {t['due_date']})" if t.get("due_date") else ""
                report.append(f"{idx+1}. {alert_icon} **{t['description']}**{time_str}")
            return "\n\n".join(report)

        # --- ACCIÓN: BORRAR ---
        elif action == "delete":
            keyword = data.get("keyword", "").lower()
            initial_count = len(current_tasks)
            # Filtramos las que NO coincidan
            current_tasks = [t for t in current_tasks if keyword not in t['description'].lower()]
            deleted_count = initial_count - len(current_tasks)
            save_tasks(current_tasks)
            return f"🗑️ Se eliminaron {deleted_count} tareas que contenían '{keyword}'."

        else:
            return f"⚠️ Acción desconocida: {action}"

    except Exception as e:
        return f"❌ Error gestionando tareas: {e}\nRaw: {response}"