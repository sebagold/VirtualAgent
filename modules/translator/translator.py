import os

# Ruta relativa al archivo prompt dentro del módulo
CURRENT_DIR = os.path.dirname(__file__)
PROMPT_FILE = os.path.join(CURRENT_DIR, "translator.prompt")

def run(user_input, api_func):
    # 1. Leer prompt
    with open(PROMPT_FILE, "r", encoding="utf-8") as f:
        prompt_template = f.read()
    
    # 2. Rellenar prompt
    final_prompt = prompt_template.format(user_input=user_input)
    
    # 3. Llamar a la IA
    response = api_func([{"role": "user", "content": final_prompt}])
    
    return response