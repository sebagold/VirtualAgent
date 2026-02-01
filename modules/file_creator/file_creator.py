import os
import json
import re

# 1. Definimos las rutas relativas al proyecto
# modules/file_creator/file_creator.py -> (dirname) -> modules/file_creator
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
# Subimos 2 niveles para llegar al ROOT (donde está agent.py)
ROOT_DIR = os.path.abspath(os.path.join(CURRENT_DIR, "..", ".."))
# Definimos la carpeta de destino obligatoria
OUTPUT_FOLDER = os.path.join(ROOT_DIR, ".created_files")

PROMPT_FILE = os.path.join(CURRENT_DIR, "file_creator.prompt")

def log(msg):
    print(f"\033[96m[FILE_CREATOR]\033[0m {msg}")

def extract_json(text):
    match = re.search(r'(\[\s*\{.*\}\s*\])', text, re.DOTALL)
    if match: return match.group(1)
    match_md = re.search(r'```json\s*([\s\S]*?)\s*```', text)
    if match_md: return match_md.group(1)
    return text

def run(user_instruction, api_func):
    log(f"Iniciando tarea: {user_instruction[:50]}...")
    
    # Aseguramos que la carpeta destino exista
    if not os.path.exists(OUTPUT_FOLDER):
        os.makedirs(OUTPUT_FOLDER)
        log(f"Carpeta creada: {OUTPUT_FOLDER}")
    
    try:
        with open(PROMPT_FILE, "r", encoding="utf-8") as f:
            template = f.read()
    except Exception as e:
        return f"Error leyendo prompt: {e}"
    
    # Usamos .replace por seguridad
    final_prompt = template.replace("{user_input}", user_instruction)
    
    response = api_func([{"role": "user", "content": final_prompt}], temperature=0.2)
    log("Respuesta IA recibida")
    
    created_files = []
    
    try:
        clean_response = extract_json(response)
        data = json.loads(clean_response)
        
        if isinstance(data, dict): data = [data]

        for item in data:
            raw_path = item.get("path")
            content = item.get("content")
            
            if not raw_path or content is None: continue
            
            # ============================================================
            # 🔒 LÓGICA DE SEGURIDAD Y ENRUTAMIENTO
            # ============================================================
            # 1. Limpiamos la ruta de intentos de salir del directorio (../)
            safe_filename = raw_path.replace("..", "").strip("/\\")
            
            # 2. Si la IA mandó rutas absolutas, nos quedamos con la estructura relativa
            # Ej: "/home/user/script.py" -> "home/user/script.py"
            if os.path.isabs(safe_filename):
                 safe_filename = os.path.relpath(safe_filename, "/")

            # 3. Construimos la ruta FINAL forzada dentro de .created_files
            final_path = os.path.join(OUTPUT_FOLDER, safe_filename)
            
            # Crear subdirectorios internos si la IA pidió una estructura (ej: .created_files/src/main.py)
            os.makedirs(os.path.dirname(final_path), exist_ok=True)
            
            with open(final_path, "w", encoding="utf-8") as f:
                f.write(content)
            
            # Mostramos la ruta relativa para que el usuario sepa dónde está
            relative_display_path = os.path.relpath(final_path, ROOT_DIR)
            created_files.append(f"✅ Archivo guardado en: `{relative_display_path}`")
            log(f"Escrito: {final_path}")

    except json.JSONDecodeError as e:
        log(f"Error JSON: {e}")
        return f"❌ Error de formato JSON. Raw: {response}"
    except Exception as e:
        log(f"Error: {e}")
        return f"❌ Error: {e}"

    if not created_files:
        return "⚠️ No se generaron archivos."
        
    return "\n".join(created_files)