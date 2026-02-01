# AI Agent Assistant 🤖

Este es un agente de IA modular diseñado para tareas de productividad personal y laboral. El agente utiliza modelos de lenguaje para automatizar flujos de trabajo técnicos y administrativos.

## 🚀 Capacidades Actuales
* **Translator:** Traducción de textos multi-idioma.
* **File Creator:** Generación automática de documentos y archivos.
* **Command Executor:** Ejecución de comandos de sistema controlados.
* **Module Generator:** Creación de nuevos módulos de código.
* **Task Manager:** Gestión de prioridades y pendientes.

## 🛠️ Requisitos
- Python 3.10+
- Token de Hugging Face (almacenado en `.env/hf.token`)

## ⚙️ Configuración
1. Clona el repositorio.
2. Crea una carpeta `.env` en la raíz.
3. Guarda tu token de Hugging Face en `.env/hf.token`.
4. Ejecuta el agente con `python main.py` (o tu archivo principal).

## 📝 Notas de Seguridad
Este proyecto ignora automáticamente archivos de configuración sensibles mediante el `.gitignore`. Nunca subas tus claves API al repositorio remoto.