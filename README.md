## 🛠️ Instalación y Configuración

Sigue estos pasos para preparar el entorno de desarrollo:

1. **Clonar el repositorio:**
   ```bash
   git clone [https://github.com/tu-usuario/SEAT.git](https://github.com/tu-usuario/SEAT.git)
   cd SEAT
2. **Ejecutar el script de instalación:**
    **En Linux/macOS:**

        chmod +x setup_linmac.sh
        ./setup_linmac.sh

    **En Windows:**

        setupwin.bat

3. **Configurar claves API:**
Edita el archivo config/.env con tus credenciales de exchange (Alpaca, Binance, etc.).

4. **Activar el entorno virtual:**

-Linux/macOS: source venv/bin/activate

-Windows: venv\Scripts\activate


### ¿Por qué esto es importante?
Al usar un **Entorno Virtual (venv)**, te aseguras de que si instalas otra IAdiferente en el futuro en otro proyecto, las versiones de las librerías no choquen entre sí. Es la forma "limpia" de trabajar en Python.