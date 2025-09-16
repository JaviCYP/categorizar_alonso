import pandas as pd
import requests
from bs4 import BeautifulSoup
import openai
from dotenv import load_dotenv
import os
import time
import json
from googlesearch import search
import csv
from urllib.parse import quote

# Cargar variables de entorno
load_dotenv()

class CompanyCategorizer:
    def __init__(self, openai_api_key=None, use_google_search=True):
        """
        Inicializa el categorizador de empresas
        
        Args:
            openai_api_key (str): Clave API de OpenAI. Si no se proporciona, se busca en variables de entorno.
            use_google_search (bool): Si usar búsquedas de Google o solo ChatGPT
        """
        # Configurar opciones
        self.use_google_search = use_google_search
        
        # Configurar OpenAI
        if openai_api_key:
            openai.api_key = openai_api_key
        else:
            openai.api_key = os.getenv('OPENAI_API_KEY')
        
        if not openai.api_key:
            print("⚠️  ADVERTENCIA: No se encontró la clave API de OpenAI.")
            print("   Puedes configurarla de las siguientes maneras:")
            print("   1. Crear un archivo .env con: OPENAI_API_KEY=tu_clave_aqui")
            print("   2. Pasar la clave como parámetro al crear el objeto")
            print("   3. Configurar la variable de entorno OPENAI_API_KEY")
        
        # Mostrar configuración
        google_status = "✅ ACTIVADO" if self.use_google_search else "❌ DESACTIVADO"
        print(f"🔧 Configuración: Google Search {google_status}")
    
    def read_csv(self, csv_path):
        """
        Lee el archivo CSV de contactos de LinkedIn
        
        Args:
            csv_path (str): Ruta al archivo CSV
            
        Returns:
            pd.DataFrame: DataFrame con los datos del CSV
        """
        try:
            # Leer el CSV manejando comillas correctamente para valores con comas internas
            df = pd.read_csv(
                csv_path, 
                sep=',',
                quotechar='"',  # Maneja campos con comillas que contienen comas
                skipinitialspace=True,  # Ignora espacios después de separadores
                encoding='utf-8'
            )
            
            # Limpiar puntos y coma del final de las columnas si existen
            # (la última columna a veces tiene ; al final)
            last_col = df.columns[-1]
            if ';' in last_col:
                df = df.rename(columns={last_col: last_col.replace(';', '')})
            
            # Limpiar puntos y coma del final de los valores en todas las columnas
            for col in df.columns:
                if df[col].dtype == 'object':
                    df[col] = df[col].astype(str).str.replace(';$', '', regex=True)
                    df[col] = df[col].replace('nan', '')  # Limpiar 'nan' strings
            
            print(f"✅ CSV leído correctamente. {len(df)} contactos encontrados.")
            print(f"📋 Columnas encontradas: {list(df.columns)}")
            
            # Mostrar algunos ejemplos de empresas para verificar
            companies_sample = df['Company'].dropna().head(5).tolist()
            print(f"🏢 Ejemplos de empresas: {companies_sample}")
            
            return df
            
        except Exception as e:
            print(f"❌ Error al leer el CSV: {e}")
            print(f"   Intentando método alternativo...")
            
            try:
                # Método alternativo: usar python engine que es más flexible
                df = pd.read_csv(
                    csv_path, 
                    sep=',',
                    quotechar='"',
                    engine='python',  # Motor más flexible
                    encoding='utf-8',
                    on_bad_lines='skip'  # Saltar líneas problemáticas
                )
                
                print(f"✅ CSV leído correctamente (método alternativo). {len(df)} contactos encontrados.")
                print(f"📋 Columnas encontradas: {list(df.columns)}")
                return df
                
            except Exception as e2:
                print(f"❌ Error también con método alternativo: {e2}")
                return None
    
    def extract_companies(self, df):
        """
        Extrae las empresas únicas de la columna Company
        
        Args:
            df (pd.DataFrame): DataFrame con los datos
            
        Returns:
            list: Lista de empresas únicas
        """
        if 'Company' not in df.columns:
            print("❌ No se encontró la columna 'Company' en el CSV")
            return []
        
        # Obtener empresas únicas, excluyendo valores nulos y vacíos
        companies = df['Company'].dropna().unique()
        companies = [comp.strip() for comp in companies if comp.strip()]
        
        print(f"✅ {len(companies)} empresas únicas encontradas.")
        return companies
    
    def google_search_company(self, company_name, num_results=3):
        """
        Busca información de la empresa en Google (con pausas largas para evitar bloqueos)
        
        Args:
            company_name (str): Nombre de la empresa
            num_results (int): Número de resultados a obtener
            
        Returns:
            list: Lista de URLs encontradas
        """
        # Si Google Search está desactivado, retornar lista vacía
        if not self.use_google_search:
            print(f"🔍 Saltando búsqueda de Google para: {company_name} (desactivado)")
            return []
        
        try:
            query = f'"{company_name}" empresa company información'
            search_results = []
            
            print(f"🔍 Buscando información sobre: {company_name}")
            
            # Usar la función search correctamente (sin el parámetro 'stop')
            for url in search(query, num_results=num_results, lang='es'):
                # Filtrar URLs no válidas
                if url and isinstance(url, str):
                    # Saltar URLs de Google, relativas o no válidas
                    if (url.startswith('http') and 
                        not url.startswith('https://www.google.') and 
                        not '/search?' in url and
                        not url.startswith('/')):
                        search_results.append(url)
                        
                if len(search_results) >= num_results:
                    break
            
            print(f"   ✅ Encontradas {len(search_results)} URLs válidas")
            time.sleep(10)  # Pausa MUCHO más larga para evitar ser bloqueado (aumentado de 5 a 10 segundos)
            return search_results
            
        except Exception as e:
            print(f"❌ Error en búsqueda de Google para {company_name}: {e}")
            print(f"   ⚠️  Continuando sin información de Google...")
            time.sleep(5)  # Pausa más larga incluso en caso de error (aumentado de 3 a 5 segundos)
            return []
    
    def scrape_website_info(self, url, max_chars=1000):
        """
        Extrae información básica de un sitio web
        
        Args:
            url (str): URL del sitio web
            max_chars (int): Máximo número de caracteres a extraer
            
        Returns:
            str: Texto extraído del sitio web
        """
        try:
            # Validar y corregir la URL
            if not url.startswith(('http://', 'https://')):
                if url.startswith('/'):
                    # URL relativa, probablemente de Google
                    print(f"   ⚠️  URL relativa detectada, saltando: {url}")
                    return ""
                else:
                    # Añadir https:// si no tiene esquema
                    url = 'https://' + url
            
            # Validar que sea una URL válida
            if '/search?' in url or 'google.com' in url:
                print(f"   ⚠️  URL de Google detectada, saltando: {url}")
                return ""
            
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
            }
            
            print(f"   🌐 Extrayendo info de: {url}")
            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Extraer texto de elementos importantes
            text_elements = []
            
            # Título
            title = soup.find('title')
            if title:
                text_elements.append(f"Título: {title.get_text().strip()}")
            
            # Meta descripción
            meta_desc = soup.find('meta', attrs={'name': 'description'})
            if meta_desc:
                text_elements.append(f"Descripción: {meta_desc.get('content', '').strip()}")
            
            # Párrafos principales
            paragraphs = soup.find_all('p')[:5]  # Primeros 5 párrafos
            for p in paragraphs:
                text = p.get_text().strip()
                if len(text) > 50:  # Solo párrafos con contenido sustancial
                    text_elements.append(text)
            
            # Unir todo el texto
            full_text = ' | '.join(text_elements)
            
            # Limitar longitud
            if len(full_text) > max_chars:
                full_text = full_text[:max_chars] + "..."
            
            print(f"   ✅ Info extraída: {len(full_text)} caracteres")
            return full_text
            
        except Exception as e:
            print(f"   ⚠️  Error al extraer info de {url}: {e}")
            return ""
    
    def categorize_with_chatgpt(self, company_name, web_info=""):
        """
        Utiliza ChatGPT para categorizar la empresa
        
        Args:
            company_name (str): Nombre de la empresa
            web_info (str): Información web adicional
            
        Returns:
            dict: Información categorizada de la empresa
        """
        if not openai.api_key:
            return {
                "company": company_name,
                "category": "No disponible",
                "description": "API key de OpenAI no configurada",
                "industry": "Desconocido",
                "error": "No API key"
            }
        
        try:
            prompt = f"""
            Analiza la siguiente empresa y proporciona una categorización detallada:
            
            Empresa: {company_name}
            Información adicional: {web_info}
            
            Por favor, proporciona la respuesta en formato JSON con la siguiente estructura:
            {{
                "company": "{company_name}",
                "category": "Categoría principal (ej: Tecnología, Automoción, Consultoría, etc.)",
                "industry": "Industria específica",
                "description": "Descripción breve de qué hace la empresa (máximo 100 palabras)",
                "business_type": "Tipo de negocio (B2B, B2C, B2B2C)",
                "size_estimate": "Estimación del tamaño (Startup, Pequeña, Mediana, Grande, Multinacional)",
                "main_services": ["servicio1", "servicio2", "servicio3"],
                "is_spanish_company": "Indica si es empresa española o tiene sede en España (Sí/No/No determinado)"
            }}
            
            Para determinar si es empresa española:
            - "Sí" si la empresa es de origen español, tiene sede principal en España, o es claramente una empresa española
            - "No" si es claramente una empresa extranjera sin sede principal en España
            - "No determinado" si no tienes información suficiente para determinarlo
            
            Si no tienes información suficiente, indica "Información insuficiente" en los campos correspondientes.
            """
            
            response = openai.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": "Eres un experto analista de empresas que ayuda a categorizar compañías basándote en información disponible."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=500
            )
            
            # Extraer y parsear la respuesta JSON
            response_text = response.choices[0].message.content.strip()
            
            # Limpiar la respuesta para extraer solo el JSON
            if "```json" in response_text:
                response_text = response_text.split("```json")[1].split("```")[0]
            elif "```" in response_text:
                response_text = response_text.split("```")[1]
            
            result = json.loads(response_text)
            print(f"   ✅ Categorización completada para {company_name}")
            
            return result
            
        except json.JSONDecodeError as e:
            print(f"   ❌ Error al parsear JSON para {company_name}: {e}")
            return {
                "company": company_name,
                "category": "Error de procesamiento",
                "description": f"Error al procesar respuesta de ChatGPT: {response_text[:100]}...",
                "industry": "Desconocido",
                "error": "JSON parse error"
            }
        except Exception as e:
            print(f"   ❌ Error con ChatGPT para {company_name}: {e}")
            return {
                "company": company_name,
                "category": "Error",
                "description": f"Error al consultar ChatGPT: {str(e)}",
                "industry": "Desconocido",
                "error": str(e)
            }
    
    def process_companies(self, companies, max_companies=None, batch_size=50):
        """
        Procesa todas las empresas en lotes: busca en Google y categoriza con ChatGPT
        
        Args:
            companies (list): Lista de empresas
            max_companies (int): Máximo número de empresas a procesar (para pruebas)
            batch_size (int): Tamaño del lote (por defecto 50)
            
        Returns:
            list: Lista de diccionarios con información categorizada
        """
        results = []
        
        if max_companies:
            companies = companies[:max_companies]
            print(f"🔬 Modo de prueba: procesando solo {max_companies} empresas")
        
        total = len(companies)
        
        # Dividir en lotes
        for batch_num in range(0, total, batch_size):
            batch_end = min(batch_num + batch_size, total)
            batch_companies = companies[batch_num:batch_end]
            
            print(f"\n🔄 PROCESANDO LOTE {(batch_num//batch_size)+1} ({batch_num+1}-{batch_end} de {total})")
            print(f"📦 Empresas en este lote: {len(batch_companies)}")
            
            # Procesar cada empresa del lote
            for i, company in enumerate(batch_companies, batch_num + 1):
                print(f"\n📊 Procesando {i}/{total}: {company}")
                
                # Buscar en Google
                search_results = self.google_search_company(company)
                
                # Extraer información web
                web_info = ""
                for url in search_results[:2]:  # Solo los primeros 2 resultados
                    info = self.scrape_website_info(url)
                    if info:
                        web_info += f" {info}"
                
                # Categorizar con ChatGPT
                categorization = self.categorize_with_chatgpt(company, web_info)
                
                # Añadir información adicional
                categorization['batch_number'] = (batch_num//batch_size)+1
                results.append(categorization)
                
                # Pausa entre empresas (ajustada según si usa Google o no)
                if self.use_google_search:
                    time.sleep(12)  # 12 segundos si usa Google (aumentado de 8)
                else:
                    time.sleep(3)   # 3 segundos si solo usa ChatGPT
            
            # Pausa entre lotes para dar un respiro al sistema
            if batch_end < total:
                print(f"\n⏸️  Pausa entre lotes... (30 segundos)")
                time.sleep(30)
                
        return results
    
    def save_results(self, results, output_file='empresas_categorizadas.csv'):
        """
        Guarda los resultados en un archivo CSV
        
        Args:
            results (list): Lista de resultados
            output_file (str): Nombre del archivo de salida
        """
        try:
            # Convertir a DataFrame
            df = pd.DataFrame(results)
            
            # Manejar listas en main_services
            if 'main_services' in df.columns:
                df['main_services'] = df['main_services'].apply(
                    lambda x: ', '.join(x) if isinstance(x, list) else str(x)
                )
            
            # Manejar listas en search_urls
            if 'search_urls' in df.columns:
                df['search_urls'] = df['search_urls'].apply(
                    lambda x: ' | '.join(x) if isinstance(x, list) else str(x)
                )
            
            # Guardar CSV
            df.to_csv(output_file, index=False, encoding='utf-8-sig')
            print(f"\n✅ Resultados guardados en: {output_file}")
            
            # Mostrar resumen
            print(f"\n📈 RESUMEN:")
            print(f"   Total empresas procesadas: {len(results)}")
            
            if 'category' in df.columns:
                category_counts = df['category'].value_counts()
                print(f"   Categorías encontradas:")
                for category, count in category_counts.head(10).items():
                    print(f"      - {category}: {count}")
            
        except Exception as e:
            print(f"❌ Error al guardar resultados: {e}")
    
    def add_categories_to_original_csv(self, original_df, categorization_results, output_file='contactos_linkedin_alonso_categorizado.csv'):
        """
        Añade las categorías al CSV original como nuevas columnas
        
        Args:
            original_df (pd.DataFrame): DataFrame original del CSV
            categorization_results (list): Resultados de la categorización
            output_file (str): Nombre del archivo de salida
        """
        try:
            # Crear diccionario de categorización para lookup rápido
            category_dict = {}
            for result in categorization_results:
                company_name = result['company']
                category_dict[company_name] = {
                    'Category': result.get('category', 'No categorizado'),
                    'Description': result.get('description', 'Sin descripción')[:200] + '...' if len(result.get('description', '')) > 200 else result.get('description', 'Sin descripción'),
                    'Main_Services': ', '.join(result.get('main_services', [])) if isinstance(result.get('main_services'), list) else result.get('main_services', 'No especificado'),
                    'Company_Size': result.get('size_estimate', 'No determinado'),
                    'Is_Spanish_Company': result.get('is_spanish_company', 'No determinado')
                }
            
            # Crear copia del DataFrame original
            df_enriched = original_df.copy()
            
            # Añadir nuevas columnas
            df_enriched['Category'] = ''
            df_enriched['Company_Description'] = ''
            df_enriched['Main_Services'] = ''
            df_enriched['Company_Size'] = ''
            df_enriched['Is_Spanish_Company'] = ''
            
            print(f"🔍 Debug: Procesando {len(df_enriched)} contactos...")
            print(f"🔍 Debug: Empresas categorizadas disponibles: {len(category_dict)}")
            
            # Rellenar las nuevas columnas basándose en la empresa
            for index, row in df_enriched.iterrows():
                company = row.get('Company', '')
                
                # Manejar valores NaN y convertir a string
                if pd.isna(company) or company is None:
                    company = ''
                else:
                    company = str(company).strip()
                
                if company and company in category_dict:
                    df_enriched.at[index, 'Category'] = category_dict[company]['Category']
                    df_enriched.at[index, 'Company_Description'] = category_dict[company]['Description']
                    df_enriched.at[index, 'Main_Services'] = category_dict[company]['Main_Services']
                    df_enriched.at[index, 'Company_Size'] = category_dict[company]['Company_Size']
                    df_enriched.at[index, 'Is_Spanish_Company'] = category_dict[company]['Is_Spanish_Company']
                else:
                    df_enriched.at[index, 'Category'] = 'No procesado'
                    df_enriched.at[index, 'Company_Description'] = 'No procesado'
                    df_enriched.at[index, 'Main_Services'] = 'No procesado'
                    df_enriched.at[index, 'Company_Size'] = 'No procesado'
                    df_enriched.at[index, 'Is_Spanish_Company'] = 'No procesado'
            
            # Guardar el CSV enriquecido con el mismo separador que el original (comas)
            df_enriched.to_csv(output_file, index=False, encoding='utf-8-sig', sep=',')
            print(f"\n✅ CSV original actualizado guardado en: {output_file}")
            
            # Mostrar estadísticas
            print(f"\n📊 ESTADÍSTICAS DEL CSV ENRIQUECIDO:")
            print(f"   Total de contactos: {len(df_enriched)}")
            print(f"   Empresas categorizadas: {len([c for c in df_enriched['Category'] if c not in ['', 'No procesado']])}")
            print(f"   Empresas sin categorizar: {len([c for c in df_enriched['Category'] if c in ['', 'No procesado']])}")
            
            # Estadísticas de empresas españolas
            spanish_companies = df_enriched['Is_Spanish_Company'].value_counts()
            print(f"\n   🇪🇸 Empresas españolas:")
            for status, count in spanish_companies.items():
                if status not in ['', 'No procesado']:
                    print(f"      - {status}: {count} contactos")
            
            # Estadísticas de tamaño de empresas
            company_sizes = df_enriched['Company_Size'].value_counts()
            print(f"\n   📏 Tamaño de empresas:")
            for size, count in company_sizes.items():
                if size not in ['', 'No procesado']:
                    print(f"      - {size}: {count} contactos")
            
            # Mostrar distribución de categorías
            category_counts = df_enriched['Category'].value_counts()
            print(f"\n   📈 Distribución de categorías:")
            for category, count in category_counts.head(10).items():
                if category not in ['', 'No procesado']:
                    print(f"      - {category}: {count} contactos")
            
            return df_enriched
            
        except Exception as e:
            print(f"❌ Error al enriquecer el CSV original: {e}")
            return None

def main():
    """
    Función principal del script - Versión para múltiples CSV
    """
    print("🚀 CATEGORIZADOR DE EMPRESAS DE LINKEDIN - MÚLTIPLES ARCHIVOS")
    print("="*65)
    
    # Configurar rutas de los archivos CSV
    csv_files = [
        "Connections_v3.csv", 
        "Connections_V2.csv"
    ]
    
    # Verificar que existen los archivos
    existing_files = []
    for csv_file in csv_files:
        if os.path.exists(csv_file):
            existing_files.append(csv_file)
            print(f"✅ Encontrado: {csv_file}")
        else:
            print(f"❌ No encontrado: {csv_file}")
    
    if not existing_files:
        print("❌ No se encontraron archivos CSV para procesar.")
        return
    
    print(f"\n📁 Se procesarán {len(existing_files)} archivos CSV")
    
    # Configurar opciones
    print(f"\n⚙️  CONFIGURACIÓN:")
    print("   1. Usar Google Search + ChatGPT (más preciso, más lento)")
    print("   2. Solo ChatGPT (más rápido, menos información web)")
    
    search_choice = input("\nSelecciona modo de búsqueda (1-2): ").strip()
    use_google = search_choice == "1"
    
    # Crear categorizador
    categorizer = CompanyCategorizer(use_google_search=use_google)
    
    # Variables para consolidar información
    all_companies = set()  # Usar set para evitar duplicados
    combined_df = pd.DataFrame()
    
    # Procesar cada archivo CSV
    for i, csv_file in enumerate(existing_files, 1):
        print(f"\n{'='*50}")
        print(f"📋 PROCESANDO ARCHIVO {i}/{len(existing_files)}: {csv_file}")
        print(f"{'='*50}")
        
        # Leer CSV
        df = categorizer.read_csv(csv_file)
        if df is None:
            print(f"⚠️  Saltando {csv_file} por error en lectura")
            continue
        
        # Añadir columna origen para tracking
        df['archivo_origen'] = csv_file
        
        # Combinar con el DataFrame consolidado
        if combined_df.empty:
            combined_df = df.copy()
        else:
            combined_df = pd.concat([combined_df, df], ignore_index=True)
        
        # Extraer empresas de este archivo
        companies_from_file = categorizer.extract_companies(df)
        print(f"   📊 {len(companies_from_file)} empresas encontradas en {csv_file}")
        
        # Añadir al set global (automáticamente elimina duplicados)
        all_companies.update(companies_from_file)
    
    # Convertir set a lista
    unique_companies = list(all_companies)
    
    print(f"\n📈 RESUMEN CONSOLIDADO:")
    print(f"   Total contactos: {len(combined_df)}")
    print(f"   Total empresas únicas: {len(unique_companies)}")
    print(f"   Archivos procesados: {len(existing_files)}")
    
    # Mostrar algunas empresas de ejemplo
    print(f"\n📋 Primeras 10 empresas únicas a categorizar:")
    for i, company in enumerate(unique_companies[:10], 1):
        print(f"   {i}. {company}")
    
    if len(unique_companies) > 10:
        print(f"   ... y {len(unique_companies) - 10} más")
    
    # Calcular tiempo estimado
    if use_google:
        time_per_company = 15
        batch_pause = 30
    else:
        time_per_company = 5
        batch_pause = 30
    
    total_time_mins = (len(unique_companies) * time_per_company + (len(unique_companies)//50) * batch_pause) / 60
    print(f"\n⏱️  Tiempo estimado: ~{total_time_mins:.1f} minutos para {len(unique_companies)} empresas únicas")
    print(f"📦 Se procesarán en lotes de 50 empresas")
    
    # Preguntar si proceder
    print(f"\n¿Deseas procesar las {len(unique_companies)} empresas únicas?")
    print("   1. Sí, procesar todas")
    print("   2. Modo prueba (solo 5 empresas)")
    print("   3. Cancelar")
    
    try:
        choice = input("\nSelecciona una opción (1-3): ").strip()
        
        if choice == "1":
            results = categorizer.process_companies(unique_companies)
        elif choice == "2":
            results = categorizer.process_companies(unique_companies, max_companies=5)
        elif choice == "3":
            print("❌ Operación cancelada.")
            return
        else:
            print("❌ Opción no válida.")
            return
        
        # Preguntar formato de salida
        print(f"\n📁 ¿Cómo quieres guardar los resultados?")
        print("   1. CSV combinado con categorías (RECOMENDADO)")
        print("   2. Solo archivo de categorías")
        print("   3. Ambas opciones")
        
        output_choice = input("\nSelecciona una opción (1-3): ").strip()
        
        if output_choice in ["1", "3"]:
            # Crear CSV combinado con categorías
            output_filename = f"contactos_linkedin_CONSOLIDADO_categorizado.csv"
            categorizer.add_categories_to_original_csv(combined_df, results, output_filename)
        
        if output_choice in ["2", "3"]:
            # Guardar archivo solo de categorías
            categories_filename = f"empresas_categorizadas_empresas.csv"
            categorizer.save_results(results, categories_filename)
        
        if output_choice not in ["1", "2", "3"]:
            print("❌ Opción no válida, guardando CSV combinado...")
            output_filename = f"contactos_linkedin_CONSOLIDADO_categorizado.csv"
            categorizer.add_categories_to_original_csv(combined_df, results, output_filename)
        
        print(f"\n🎉 ¡Proceso completado exitosamente!")
        print(f"📊 Se procesaron {len(existing_files)} archivos CSV")
        print(f"📈 Se categorizaron {len(unique_companies)} empresas únicas")
        print(f"👥 Se consolidaron {len(combined_df)} contactos totales")
        
    except KeyboardInterrupt:
        print(f"\n⚠️  Proceso interrumpido por el usuario.")
    except Exception as e:
        print(f"\n❌ Error durante la ejecución: {e}")

if __name__ == "__main__":
    main()