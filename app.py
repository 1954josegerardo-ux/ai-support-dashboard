# ============================================================================
#  AI SUPPORT DASHBOARD - Dashboard Interactivo de Análisis de Tickets con IA
#  Proyecto Nivel 2: De Script a Aplicación Web Profesional
#  Creado por: José Gerardo Blanco- AI Automation Specialist
# ============================================================================
import streamlit as st
import pandas as pd
from google import genai
import json
import time
import os
from dotenv import load_dotenv
import plotly.express as px
from datetime import datetime

# ======================== CONFIGURACIÓN INICIAL ========================
st.set_page_config(
    page_title="AI Support Dashboard",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY")
MODELO = "models/gemini-3.6-flash"

# ==================== INICIALIZAR CLIENTE DE IA ====================
@st.cache_resource
def init_ai_client():
    return genai.Client(api_key=API_KEY)

client = init_ai_client()

# ==================== INICIALIZAR VARIABLES DE SESIÓN ====================
if 'df_resultado' not in st.session_state:
    st.session_state.df_resultado = None
if 'analisis_completado' not in st.session_state:
    st.session_state.analisis_completado = False
if 'uploaded_file_name' not in st.session_state:
    st.session_state.uploaded_file_name = None

# ================== EL PROMPT ==================
PROMPT_BASE = """
You are a world-class Customer Support Manager with 20 years of experience. Your task is to analyze the following support ticket and provide a structured analysis. Be precise, objective, and follow the rules strictly.

# Ticket to analyze:
"{}"

# Analysis Rules:
1. **Category:** Classify the ticket into ONE of these options: 'Technical_Issue', 'General_Inquiry', 'Billing_Issue', 'Complaint', 'Appreciation'.
2. **Sentiment:** Determine the predominant sentiment: 'Positive', 'Negative', 'Neutral'.
3. **Urgency:** Evaluate the urgency: 'High', 'Medium', 'Low'.
4. **Suggested_Reply:** Write a professional, empathetic draft reply in English (2-4 sentences).

# MANDATORY Output Format:
Return EXCLUSIVELY a valid JSON object. No markdown, no extra text.

{{
  "categoria": "",
  "sentimiento": "",
  "urgencia": "",
  "respuesta_sugerida": ""
}}
"""

# ==================== FUNCIÓN DE ANÁLISIS ====================
# ==================== FUNCIÓN DE ANÁLISIS (BLINDADA) ====================
def limpiar_texto(texto):
    """Limpia el texto de caracteres problemáticos para JSON."""
    if not isinstance(texto, str):
        return ""
    # Eliminar saltos de línea, tabulaciones y caracteres no imprimibles
    texto = texto.replace('\n', ' ').replace('\r', ' ').replace('\t', ' ')
    texto = texto.replace('"', "'")  # Cambiar comillas dobles por simples
    texto = texto.replace('\\', '')  # Eliminar backslashes
    # Eliminar caracteres no ASCII que puedan romper el JSON
    texto = texto.encode('ascii', 'ignore').decode('ascii')
    return texto.strip()

def analizar_ticket(texto_ticket):
    if not texto_ticket or not isinstance(texto_ticket, str):
        return {
            "categoria": "Error",
            "sentimiento": "Error",
            "urgencia": "Error",
            "respuesta_sugerida": "Ticket vacío o inválido"
        }
    
    # Limpiar el texto antes de enviarlo
    texto_limpio = limpiar_texto(texto_ticket)
    
    if len(texto_limpio) < 5:
        return {
            "categoria": "Error",
            "sentimiento": "Error",
            "urgencia": "Error",
            "respuesta_sugerida": "Ticket demasiado corto"
        }
    
    prompt_completo = PROMPT_BASE.format(texto_limpio)
    
    for intento in range(3):
        try:
            response = client.models.generate_content(
                model=MODELO,
                contents=prompt_completo
            )
            respuesta_texto = response.text
            
            # Limpieza agresiva del JSON
            respuesta_limpia = respuesta_texto.strip()
            respuesta_limpia = respuesta_limpia.replace("```json", "").replace("```", "")
            respuesta_limpia = respuesta_limpia.replace("\n", " ").replace("\r", " ")
            
            # Intentar parsear el JSON
            resultado = json.loads(respuesta_limpia)
            
            if all(key in resultado for key in ["categoria", "sentimiento", "urgencia", "respuesta_sugerida"]):
                return resultado
            else:
                # Si falta alguna clave, intentar completar
                if "categoria" not in resultado:
                    resultado["categoria"] = "General_Inquiry"
                if "sentimiento" not in resultado:
                    resultado["sentimiento"] = "Neutral"
                if "urgencia" not in resultado:
                    resultado["urgencia"] = "Medium"
                if "respuesta_sugerida" not in resultado:
                    resultado["respuesta_sugerida"] = "Thank you for contacting us. We will review your request."
                return resultado
                
        except json.JSONDecodeError as e:
            if intento < 2:
                time.sleep(2)
            else:
                return {
                    "categoria": "Error_JSON",
                    "sentimiento": "Error_JSON",
                    "urgencia": "Error_JSON",
                    "respuesta_sugerida": f"Error al procesar: {str(e)[:50]}"
                }
        except Exception as e:
            error_str = str(e)
            if "429" in error_str:
                time.sleep(10 * (intento + 1))
            else:
                time.sleep(2)
    
    return {
        "categoria": "Error_API",
        "sentimiento": "Error_API",
        "urgencia": "Error_API",
        "respuesta_sugerida": "API no disponible tras 3 intentos"
    }

# ==================== FUNCIÓN PARA MOSTRAR RESULTADOS ====================
def mostrar_resultados(df):
    st.markdown("---")
    st.markdown("## 📊 Resultados del Análisis")
    
    # Métricas
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("📋 Total Tickets", len(df))
    with col2:
        st.metric("🔴 Alta Urgencia", len(df[df["Urgencia"] == "High"]))
    with col3:
        st.metric("😊 Sent. Positivo", len(df[df["Sentimiento"] == "Positive"]))
    with col4:
        st.metric("❌ Errores", len(df[df["Categoria"] == "Error"]))
    
    # Gráficos
    col_chart1, col_chart2 = st.columns(2)
    
    with col_chart1:
        st.markdown("### 📊 Distribución de Categorías")
        df_clean = df[df["Categoria"] != "Error"]
        if not df_clean.empty:
            fig_cat = px.pie(
                df_clean, 
                names="Categoria", 
                title="Categorías de Tickets",
                color_discrete_sequence=px.colors.qualitative.Set3
            )
            st.plotly_chart(fig_cat, use_container_width=True)
    
    with col_chart2:
        st.markdown("### ⚡ Niveles de Urgencia")
        df_urg = df["Urgencia"].value_counts().reset_index()
        df_urg.columns = ["Urgencia", "Cantidad"]
        fig_urg = px.bar(
            df_urg,
            x="Urgencia",
            y="Cantidad",
            title="Urgencia de Tickets",
            color="Urgencia",
            color_discrete_map={"High": "red", "Medium": "orange", "Low": "green"}
        )
        st.plotly_chart(fig_urg, use_container_width=True)
    
    # Sentimiento
    st.markdown("### 💭 Distribución de Sentimiento")
    df_sent = df["Sentimiento"].value_counts().reset_index()
    df_sent.columns = ["Sentimiento", "Cantidad"]
    fig_sent = px.pie(
        df_sent,
        names="Sentimiento",
        values="Cantidad",
        title="Sentimiento de los Clientes",
        color="Sentimiento",
        color_discrete_map={"Positive": "green", "Negative": "red", "Neutral": "gray"}
    )
    st.plotly_chart(fig_sent, use_container_width=True)
    
    # Tabla completa
    st.markdown("### 📋 Tabla Completa de Resultados")
    st.dataframe(df, use_container_width=True, height=400)
    
    # Descargar resultados
    st.markdown("### 💾 Descargar Resultados")
    
    from io import BytesIO
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False)
    output.seek(0)
    
    st.download_button(
        label="📥 Descargar Excel con resultados",
        data=output,
        file_name="tickets_analizados.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True
    )

# ==================== SIDEBAR ====================
with st.sidebar:
    st.title("🤖 AI Support Dashboard")
    st.markdown("---")
    st.markdown("### 📤 Sube tu archivo")
    st.markdown("Arrastra un archivo Excel con tickets de soporte.")
    st.markdown("Debe tener una columna con los textos a analizar.")
    st.markdown("---")
    st.markdown("### 🛠️ Tecnologías")
    st.markdown("🐍 Python + Streamlit")
    st.markdown("🧠 Google Gemini")
    st.markdown("📊 Plotly")
    st.markdown("---")
    st.markdown(f"⏰ {datetime.now().strftime('%H:%M')} | 📅 {datetime.now().strftime('%d/%m/%Y')}")

# ==================== CONTENIDO PRINCIPAL ====================
st.title("📊 AI Support Ticket Analyzer")
st.markdown("### Sube tu archivo Excel y la IA analizará automáticamente todos los tickets")

# Upload del archivo
uploaded_file = st.file_uploader(
    "Elige un archivo Excel (.xlsx o .xls)",
    type=["xlsx", "xls"],
    help="El archivo debe contener una columna con los textos de los tickets",
    key="file_uploader"
)

# Si se sube un archivo nuevo, limpiar resultados anteriores
if uploaded_file is not None:
    if st.session_state.uploaded_file_name != uploaded_file.name:
        st.session_state.df_resultado = None
        st.session_state.analisis_completado = False
        st.session_state.uploaded_file_name = uploaded_file.name
    
    try:
        df = pd.read_excel(uploaded_file)
        st.success(f"✅ Archivo cargado: {len(df)} tickets encontrados")
        
        # Seleccionar columna
        st.markdown("### 🔍 Configuración del análisis")
        columna_texto = st.selectbox(
            "Selecciona la columna que contiene los tickets:",
            df.columns.tolist()
        )
        
        # Vista previa
        with st.expander("👀 Vista previa de los primeros tickets"):
            st.dataframe(df[[columna_texto]].head(), use_container_width=True)
        
        # Botones
        col_boton1, col_boton2 = st.columns(2)
        
        with col_boton1:
            if st.button("🚀 Analizar con IA", type="primary", use_container_width=True):
                progress_bar = st.progress(0)
                status_text = st.empty()
                
                categorias, sentimientos, urgencias, respuestas = [], [], [], []
                total = len(df)
                
                for idx, fila in df.iterrows():
                    porcentaje = (idx + 1) / total
                    progress_bar.progress(porcentaje)
                    status_text.text(f"Analizando ticket {idx + 1} de {total}... ({porcentaje*100:.0f}%)")
                    
                    resultado = analizar_ticket(fila[columna_texto])
                    if resultado:
                        categorias.append(resultado["categoria"])
                        sentimientos.append(resultado["sentimiento"])
                        urgencias.append(resultado["urgencia"])
                        respuestas.append(resultado["respuesta_sugerida"])
                    else:
                        categorias.append("Error")
                        sentimientos.append("Error")
                        urgencias.append("Error")
                        respuestas.append("Error")
                    
                    time.sleep(0.3)
                
                # Guardar resultados
                df["Categoria"] = categorias
                df["Sentimiento"] = sentimientos
                df["Urgencia"] = urgencias
                df["Respuesta_Sugerida"] = respuestas
                
                progress_bar.progress(100)
                status_text.text("✅ ¡Análisis completado!")
                
                st.session_state.df_resultado = df
                st.session_state.analisis_completado = True
                st.balloons()
                st.rerun()
        
        with col_boton2:
            if st.button("🗑️ Limpiar resultados", use_container_width=True):
                st.session_state.df_resultado = None
                st.session_state.analisis_completado = False
                st.success("✅ Resultados limpiados.")
                st.rerun()
    
    except Exception as e:
        st.error(f"❌ Error al leer el archivo: {e}")

# Mostrar resultados si existen
if st.session_state.analisis_completado and st.session_state.df_resultado is not None:
    mostrar_resultados(st.session_state.df_resultado)
else:
    st.info("👆 Sube un archivo Excel y haz clic en 'Analizar con IA' para comenzar.")
    
    with st.expander("ℹ️ ¿Cómo funciona?"):
        st.markdown("""
        1. **Prepara tu archivo Excel** con una columna que contenga los tickets de soporte.
        2. **Súbelo aquí** y selecciona la columna correcta.
        3. **Haz clic en 'Analizar con IA'** y observa la magia.
        4. **Explora los gráficos** interactivos con los resultados.
        5. **Descarga el Excel** con las columnas añadidas: Categoría, Sentimiento, Urgencia y Respuesta Sugerida.
        """)