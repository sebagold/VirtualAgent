import os
import json
import re
import subprocess

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROMPT_FILE = os.path.join(CURRENT_DIR, "command_executor.prompt")

def log(msg):
    print(f"\033[93m[CMD_EXECUTOR]\033[0m {msg}")

def extract_json(text):
    match = re.search(r'(\[.*\])', text, re.DOTALL)
    if match: return match.group(1)
    return text

def run(user_instruction, api_func):
    log(f"Iniciando: {user_instruction}")
    
    try:
        with open(PROMPT_FILE, "r", encoding="utf-8") as f:
            template = f.read()
    except Exception as e:
        return f"Error prompt: {e}"

    # 🔴 CORRECCIÓN CRÍTICA
    final_prompt = template.replace("{user_input}", user_instruction)
    
    response = api_func([{"role": "user", "content": final_prompt}], temperature=0.1)
    
    output_log = []
    try:
        clean_json = extract_json(response)
        commands = json.loads(clean_json)
        
        if not isinstance(commands, list): commands = [commands]

        for cmd in commands:
            log(f"Ejecutando: {cmd}")
            # Ejecución real
            try:
                process = subprocess.run(cmd, shell=True, capture_output=True, text=True)
                if process.returncode == 0:
                    output_log.append(f"✅ `{cmd}`\n{process.stdout.strip()}")
                else:
                    output_log.append(f"❌ `{cmd}`\n{process.stderr.strip()}")
            except Exception as e:
                output_log.append(f"❌ Error crítico en `{cmd}`: {e}")

    except Exception as e:
        return f"Error interpretando comandos: {e}. Respuesta: {response}"
    
    return "\n\n".join(output_log)