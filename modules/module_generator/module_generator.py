import os
import json
import re
import subprocess
import sys

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.abspath(os.path.join(CURRENT_DIR, "..", ".."))
MODULES_DIR = os.path.join(ROOT_DIR, "modules")
CATEGORIES_FILE = os.path.join(ROOT_DIR, "categories.txt")
PLANNING_FILE = os.path.join(ROOT_DIR, "planning.prompt")

PROMPT_FILE = os.path.join(CURRENT_DIR, "module_generator.prompt")

def log(msg):
    print(f"\033[92m[MODULE_GEN]\033[0m {msg}")

def extract_json(text):
    match = re.search(r'(\{.*\})', text, re.DOTALL)
    if match: return match.group(1)
    return text

def install_dependencies(deps):
    if not deps: return
    log(f"Instalando dependencias: {deps}...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install"] + deps)
        log("Dependencias instaladas.")
    except Exception as e:
        log(f"Error instalando dependencias: {e}")

def update_planning_prompt(module_name, description):
    """Inserta la nueva herramienta en la lista de planning.prompt"""
    try:
        with open(PLANNING_FILE, "r", encoding="utf-8") as f:
            content = f.read()
        
        # Buscamos dónde insertar (después de module_generator o al final de la lista numérica)
        # Una estrategia simple es buscar el último número "N." y agregar "N+1."
        # O simplemente buscar una marca. Vamos a intentar añadirlo al final de la lista de herramientas.
        
        if module_name in content:
            return # Ya existe
            
        new_entry = f"\n   - {module_name}: {description}"
        
        # Insertamos antes de "SOLICITUD:"
        if "SOLICITUD:" in content:
            parts = content.split("SOLICITUD:")
            new_content = parts[0].strip() + new_entry + "\n\nSOLICITUD:" + parts[1]
        else:
            new_content = content + new_entry

        with open(PLANNING_FILE, "w", encoding="utf-8") as f:
            f.write(new_content)
        log(f"planning.prompt actualizado con {module_name}")
    except Exception as e:
        log(f"Error actualizando planning: {e}")

def run(user_instruction, api_func):
    log(f"Generando módulo para: {user_instruction}")
    
    # 1. Obtener especificaciones de la IA
    try:
        with open(PROMPT_FILE, "r", encoding="utf-8") as f:
            template = f.read()
    except:
        return "Error leyendo template."

    final_prompt = template.replace("{user_input}", user_instruction)
    response = api_func([{"role": "user", "content": final_prompt}], temperature=0.1)
    
    try:
        data = json.loads(extract_json(response))
        
        mod_name = data["module_name"]
        mod_desc = data["description_for_planner"]
        deps = data.get("pip_dependencies", [])
        prompt_content = data["prompt_content"]
        py_body = data["python_logic_body"]
        
    except Exception as e:
        return f"❌ Error parseando respuesta IA: {e}\nRaw: {response}"

    # 2. Crear Estructura de Carpetas
    new_mod_dir = os.path.join(MODULES_DIR, mod_name)
    os.makedirs(new_mod_dir, exist_ok=True)
    
    # 3. Crear archivo .prompt
    with open(os.path.join(new_mod_dir, f"{mod_name}.prompt"), "w", encoding="utf-8") as f:
        f.write(prompt_content)
        
    # 4. Crear archivo .py (Usando una plantilla robusta)
    # Aquí inyectamos el código generado por la IA dentro de una función run() segura
    py_template = f"""import os
import json
import re
import requests

# Dependencias dinamicas
try:
    import {mod_name.split('_')[0]} # Intento basico de import
except:
    pass

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROMPT_FILE = os.path.join(CURRENT_DIR, "{mod_name}.prompt")

def run(user_instruction, api_func):
    print(f"[{mod_name.upper()}] Ejecutando logic...")
    
    # --- LOGIC START ---
{py_body.replace(chr(10), chr(10) + "    ")}
    # --- LOGIC END ---
"""
    with open(os.path.join(new_mod_dir, f"{mod_name}.py"), "w", encoding="utf-8") as f:
        f.write(py_template)
        
    # 5. Instalar dependencias
    if deps:
        install_dependencies(deps)
        
    # 6. Actualizar categories.txt
    with open(CATEGORIES_FILE, "a", encoding="utf-8") as f:
        f.write(f"\n{mod_name}")
        
    # 7. Actualizar planning.prompt
    update_planning_prompt(mod_name, mod_desc)
    
    return f"✨ Módulo **{mod_name}** creado exitosamente.\n\n📂 Archivos generados en `modules/{mod_name}/`.\n📚 Dependencias instaladas: {deps}.\n🔄 Reinicia el agente para cargar el nuevo módulo."