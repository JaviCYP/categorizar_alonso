# Categorizador de Empresas de LinkedIn

Este script analiza el archivo CSV de contactos de LinkedIn, extrae las empresas y las categoriza usando búsquedas en Google y ChatGPT.

## Funcionalidades

✅ **Lectura de CSV**: Lee el archivo `contactos_linkedin_alonso.csv`
✅ **Extracción de empresas**: Obtiene empresas únicas de la columna "Company"
✅ **Búsqueda en Google**: Busca información sobre cada empresa
✅ **Web Scraping**: Extrae información básica de los sitios web encontrados
✅ **Categorización con ChatGPT**: Usa OpenAI API para categorizar cada empresa
✅ **Exportación**: Guarda los resultados en `empresas_categorizadas.csv`

## Configuración

### 1. Instalar dependencias

Las dependencias ya están instaladas en el entorno virtual.

### 2. Configurar API Key de OpenAI

1. Copia el archivo `.env.example` a `.env`:

   ```
   copy .env.example .env
   ```

2. Edita el archivo `.env` y añade tu clave API de OpenAI:

   ```
   OPENAI_API_KEY=sk-proj-tu_clave_aqui
   ```

3. Para obtener una clave API:
   - Ve a https://platform.openai.com/api-keys
   - Crea una nueva clave API
   - Cópiala al archivo `.env`

## Uso

### Ejecutar el script completo:

```bash
python script.py
```

### Opciones disponibles:

1. **Procesar todas las empresas**: Analiza todas las empresas del CSV
2. **Modo prueba**: Procesa solo 5 empresas para probar
3. **Cancelar**: Salir sin procesar

## Resultados

El script genera un archivo `empresas_categorizadas.csv` con las siguientes columnas:

- `company`: Nombre de la empresa
- `category`: Categoría principal (ej: Tecnología, Automoción, etc.)
- `industry`: Industria específica
- `description`: Descripción de qué hace la empresa
- `business_type`: Tipo de negocio (B2B, B2C, B2B2C)
- `size_estimate`: Estimación del tamaño de la empresa
- `main_services`: Principales servicios (separados por comas)
- `search_urls`: URLs encontradas en Google (separadas por |)
- `processed_at`: Fecha y hora de procesamiento

## Ejemplo de salida

```csv
company,category,industry,description,business_type,size_estimate,main_services,search_urls,processed_at
SEAT S.A.,Automoción,Fabricación de automóviles,Fabricante español de automóviles...,B2C,Grande,Fabricación de automóviles...,https://seat.es|...,2025-08-07 10:30:15
```

## Notas importantes

- ⏱️ **Tiempo de procesamiento**: El script incluye pausas para evitar ser bloqueado por Google
- 💰 **Costos**: Cada consulta a ChatGPT tiene un costo (mínimo con GPT-3.5-turbo)
- 🔄 **Interrupciones**: Puedes interrumpir el proceso con Ctrl+C
- 📊 **Progreso**: El script muestra el progreso en tiempo real

## Solución de problemas

### Error: "No se encontró la clave API de OpenAI"

- Verifica que el archivo `.env` existe y tiene la clave correcta
- Asegúrate de que la clave API es válida y tiene créditos

### Error: "Error en búsqueda de Google"

- Las búsquedas pueden fallar temporalmente
- El script continuará con la siguiente empresa

### Error: "Error al extraer info de URL"

- Algunos sitios web bloquean el scraping
- El script usará solo la información disponible
