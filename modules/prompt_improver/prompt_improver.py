import os
import re

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
# Subimos dos niveles para llegar a modules (modules/prompt_improver/../../modules)
MODULES_ROOT = os.path.abspath(os.path.join(CURRENT_DIR, ".."))

PROMPT_IMPROVER_TEMPLATE = os.path.join(CURRENT_DIR, "prompt_improver.prompt")

def log(msg):
    print(f"\033[95m[PROMPT_IMPROVER]\033[0m {msg}")

def identify_target_tool(user_input):
    """
    Heurística simple para saber qué prompt editar.
    Busca palabras clave en el input del usuario.
    """
    user_input = user_input.lower()
    
    # Mapeo de palabras clave a carpetas
    mapping = {
        "traducir": "translator", "traductor": "translator", "translator": "translator",
        "crear archivo": "file_creator", "file creator": "file_creator", "creador": "file_creator",
        "comando": "command_executor", "executor": "command_executor", "ejecutar": "command_executor",
        "planificador": "planning", "planner": "planning", "arquitecto": "planning", # Caso especial: root
        "clasificador": "classification", "classifier": "classification" # Caso especial: root
    }
    
    for key, value in mapping.items():
        if key in user_input:
            return value
    return None

def get_prompt_path(tool_name):
    """Devuelve la ruta absoluta del archivo .prompt para la herramienta"""
    
    # Caso especial: Archivos en la raíz
    if tool_name in ["planning", "classification"]:
        # Asumiendo que agent.py está en la raíz, subimos 2 niveles desde modules/prompt_improver
        root_dir = os.path.abspath(os.path.join(MODULES_ROOT, ".."))
        return os.path.join(root_dir, f"{tool_name}.prompt")
    
    # Caso normal: Módulos
    return os.path.join(MODULES_ROOT, tool_name, f"{tool_name}.prompt")

def run(user_input, api_func):
    log(f"Iniciando mejora para: '{user_input}'")
    
    # 1. Identificar qué herramienta quiere mejorar el usuario
    target_tool = identify_target_tool(user_input)
    
    if not target_tool:
        return "❌ No pude identificar qué categoría o prompt quieres mejorar. Por favor menciona el nombre (ej: 'mejorar file_creator')."
    
    target_path = get_prompt_path(target_tool)
    log(f"Objetivo detectado: {target_tool} -> {target_path}")
    
    if not os.path.exists(target_path):
        return f"❌ El archivo de prompt no existe: {target_path}"
    
    # 2. Leer el prompt actual
    with open(target_path, "r", encoding="utf-8") as f:
        current_content = f.read()
        
    # 3. Leer la plantilla del ingeniero de prompts
    with open(PROMPT_IMPROVER_TEMPLATE, "r", encoding="utf-8") as f:
        improver_template = f.read()
        
    # 4. Construir el prompt para la IA
    # Usamos replace para evitar conflictos de llaves
    final_prompt = improver_template.replace("{current_content}", current_content)
    final_prompt = final_prompt.replace("{user_input}", user_input)
    
    # 5. Consultar a la IA
    log("Consultando a la IA para reescribir el prompt...")
    new_content = api_func([{"role": "user", "content": final_prompt}], temperature=0.5)
    
    # Limpieza básica por si la IA mete markdown
    if new_content.startswith("```"):
        new_content = re.sub(r'^```[a-zA-Z]*\n', '', new_content)
        new_content = re.sub(r'\n```$', '', new_content)
    
    # 6. Guardar (Backup opcional, aquí sobrescribimos a lo valiente)
    try:
        with open(target_path, "w", encoding="utf-8") as f:
            f.write(new_content)
        log("✅ Archivo sobrescrito con éxito.")
    except Exception as e:
        return f"❌ Error guardando el archivo: {e}"
        
    return f"✨ **¡Hecho!** He actualizado el prompt de `{target_tool}`.\n\n**Cambios aplicados:**\nEl agente ahora seguirá las nuevas instrucciones en el próximo uso."