# © 2026 Martín Viera. Todos los derechos reservados.

"""
app.py — MV SQL NLP
==================================================================
Tu base de datos, en tu idioma. Consultá cualquier base SQL en
lenguaje natural, sin saber código.

  - Multi-IA: Claude, GPT, Gemini, Groq, Mistral, DeepSeek, Grok,
    Ollama local o cualquier endpoint compatible (elige el cliente)
  - Multi-BD: SQLite, SQL Server, MySQL/MariaDB, PostgreSQL
  - SQL optimizado con CTEs + validación contra el esquema real
  - Intervalo de confianza en cada respuesta
  - Consultas guardadas con nombre + generación de stored procedures
  - Exportación a Excel, CSV, PDF y HTML
  - Interfaz en español, inglés y portugués

Correr:  streamlit run app.py
==================================================================
"""

import base64
import html
import io
import os
import uuid

import pandas as pd
import plotly.express as px
import streamlit as st
from PIL import Image

from conectores import ConexionBD, MOTORES
import conector_aas
import tablas_externas
from eula import eula_aceptado, registrar_aceptacion, texto_eula
from exportar import a_csv, a_excel, a_pdf, a_html, a_json
from licencia import (TRIAL_DIAS, renovar_si_corresponde, verificar_acceso,
                       funciones_avanzadas_habilitadas)
from motor import MotorMVSQL
from proveedores_ia import ErrorProveedor, PROVEEDORES, cargar_licencia_creditos, listar_modelos, probar_conexion
import auditoria
import control_resultado
import cuadernos
import equipo
import esquema_visual
import frescura
import fuente
import guardadas

# ──────────────────────────────────────────────────────────────
# IDIOMAS
# ──────────────────────────────────────────────────────────────
T = {
    "es": {
        "titulo": "MV SQL NLP", "sub": "Tu base de datos, en tu idioma. Preguntá en lenguaje natural — la IA genera SQL optimizado, lo valida contra tu esquema y te devuelve tablas, gráficos y análisis.",
        "config": "Configuración", "idioma": "Idioma", "ia": "Proveedor de IA",
        "modelo": "Modelo", "apikey": "API key", "probar": "Probar conexión",
        "actualizar_modelos": "Actualizar modelos",
        "actualizando_modelos": "Consultando los modelos disponibles…",
        "modelos_actualizados": "Se encontraron {n} modelos — ya podés elegir entre las últimas versiones.",
        "modelos_sin_cambios": "El proveedor no devolvió modelos nuevos.",
        "modelos_falta_key": "Poné tu API key antes de actualizar los modelos.",
        "privacidad": "Modo privacidad estricta",
        "privacidad_ayuda": "Activado: ninguna fila de tus datos viaja a la IA — solo tu pregunta y los nombres de tablas/columnas relevantes. Te quedás sin el análisis escrito del resultado (la tabla y el gráfico siguen igual). Desactivado: para el análisis viaja una muestra de hasta 20 filas del resultado. Con Ollama local nada sale de tu máquina en ningún caso.",
        "privacidad_nota": "Modo privacidad estricta: el análisis escrito está desactivado para que ninguna fila viaje a la IA. La tabla y el gráfico no cambian.",
        "bd": "Base de datos", "motor_bd": "Motor", "conectar": "Conectar",
        "tablas_ok": "tablas cargadas", "ver_esquema": "Ver esquema",
        "pregunta_ph": "Ej: ¿cuánto facturamos por mes este año, por sucursal?",
        "tu_pregunta": "Tu pregunta", "consultar": "Consultar",
        "ejemplos": "Ejemplos", "generando": "Generando SQL con IA y validando contra tu esquema…",
        "tablas_rag": "Tablas relevantes detectadas", "sql_gen": "SQL generado",
        "validado": "SQL validado contra el esquema real (sin nombres inventados)",
        "confianza": "Confianza", "supuestos": "Supuestos del modelo",
        # La barra de confianza tenía estas tres palabras escritas a mano en
        # castellano dentro del HTML, así que se leían igual con la app en
        # inglés o portugués — y es de lo más visible de la pantalla.
        "conf_intervalo": "intervalo", "conf_modelo": "modelo",
        "conf_validacion": "validación",
        "conf_ejecucion": "ejecución",
        # Fracción de los JOIN del SQL que siguen una relación del mapa semántico.
        "conf_joins": "JOINs del mapa",
        # El pie decía "tu esquema nunca sale sin tu permiso, los datos
        # jamás". Lo segundo no es cierto: con el análisis escrito activado
        # viaja una muestra del resultado (ver tests/test_privacidad.py) —
        # es la misma sobre-promesa que se corrigió en la narración del
        # video. Acá dice lo que el producto hace de verdad.
        "pie": "MV SQL NLP · vos decidís qué viaja a la IA: el esquema para generar "
               "el SQL, y ni una fila de datos con el modo privacidad activado · "
               "solo SELECT · CTEs optimizados · mvsqlnlp.com",
        "resultado": "Resultado", "filas": "Filas", "columnas": "Columnas",
        "tabla": "Tabla", "grafico": "Gráfico", "analisis": "Análisis",
        "exportar": "Exportar", "guardar": "Guardar consulta",
        "nombre_consulta": "Nombre de la consulta", "guardada": "Consulta guardada",
        "biblioteca": "Consultas guardadas", "ejecutar": "Ejecutar",
        "borrar": "Borrar", "sin_guardadas": "Todavía no guardaste consultas.",
        "sp": "Generar stored procedure", "sp_nombre": "Nombre del procedure",
        "optimizar": "Optimizar SQL (CTE)", "falta_key": "Configurá el proveedor de IA en la barra lateral.",
        "falta_bd": "Conectá una base de datos en la barra lateral.",
        "historial": "Historial", "descargar": "Descargar",
        "err_valid": "La validación encontró problemas:", "advertencias": "Advertencias",
        "sin_grafico": "No hay un gráfico automático para esta forma de datos.",
        "demo_hint": "¿Sin base propia? Usá la demo: motor SQLite, ruta cartera_demo.db (se genera con: python generar_db_demo.py).",
        "fuente_activa": "Fuente activa",
        "fuente_demo": "Datos de demostración (base sintética). Conectá tu archivo o tu base y toda la app pasa a usarla.",
        "fuente_usuario": "Tus datos: {nombre}. Todas las secciones usan esta fuente; la demo no se muestra.",
        "fuente_volver": "Volver a la demo",
        "fuente_ninguna": "Sin fuente de datos",
        "ej_contar": "¿Cuántos registros tiene {tabla}?",
        "ej_primeras": "Mostrame las primeras 10 filas de {tabla}",
        "creditos_activos": "Créditos activos — {n} incluidos ({plan})",
        "creditos_licencia": "Licencia de {email} · vence {vence}",
        "creditos_falta": "No se encontró licencia_mvsql.json en esta carpeta. Este proveedor solo funciona en el zip comprado con créditos embebidos.",
        "creditos_comprar": "[Comprar créditos]({url})",
        "fmt_titulo": "Formato de números", "fmt_dec": "Decimales",
        "fmt_miles": "Separador de miles", "fmt_estilo": "Estilo",
        "fmt_pct_dec": "Decimales en porcentajes", "fmt_moneda": "Moneda",
        "fmt_sin_moneda": "(sin moneda)",
        "fmt_moneda_todas": "Aplicar moneda a todas las columnas numéricas",
        "fmt_hint": "Se aplica a tablas, gráficos y a la respuesta de la IA.",
        "tipo_grafico": "Tipo de gráfico", "eje_x": "Eje X", "eje_y": "Eje Y",
        "g_auto": "Automático (según los datos)", "g_barras": "Barras",
        "g_barras_h": "Barras horizontales", "g_linea": "Línea", "g_area": "Área",
        "g_torta": "Torta", "g_dispersion": "Dispersión", "g_histo": "Histograma",
        "archivo": "Archivo (CSV / Excel / Parquet)",
        "fab_auth": "Cómo entrar",
        "fab_auth_interactivo": "Con mi cuenta (abre el navegador)",
        "fab_auth_spn": "Service principal (agente o proceso desatendido)",
        "fab_auth_automatico": "Automática (notebook de Fabric, az login)",
        "fab_servidor": "SQL connection string del endpoint",
        "fab_base": "Lakehouse o Warehouse",
        "fab_usuario": "Application (client) ID",
        "fab_password": "Secreto del app registration",
        "fab_mail": "Tu mail (opcional)",
        "fab_hint": "Copiá el servidor del portal: en el Lakehouse o Warehouse, Settings → SQL analytics endpoint → SQL connection string. Fabric no acepta usuario y contraseña de SQL: la conexión va siempre por Entra ID y cifrada.",
        "subir_archivo": "Subí tu archivo",
        "archivo_hint": "El archivo se convierte a una base consultable al instante y queda en caché: la próxima carga es inmediata. Excel: cada hoja se vuelve una tabla.",
        "archivo_falta": "Subí un archivo primero.",
        "aas": "Azure Analysis Services / MDW",
        "aas_hint": "Analysis Services habla DAX, no SQL: conectate abajo y sus tablas quedan como una base consultable en SQL, en solo lectura.",
        "aas_usar": "Usar las {n} tabla(s) que trajo la suite",
        "aas_listo": "Fuente: {etiqueta} ({n} tablas, convertidas a una base consultable de solo lectura).",
        "aas_servidor": "Servidor",
        "aas_modelo": "Modelo (base del MDW)",
        "aas_ver_modelos": "🔎 Ver los modelos del servidor",
        "aas_modelo_lista": "Modelo (base del MDW): elegilo de la lista",
        "aas_modelo_mano": "…o escribilo a mano",
        "aas_auth": "Cómo entrar",
        "aas_auth_usuario": "Usuario y contraseña de la empresa",
        "aas_auth_ventana": "Ventana de Microsoft (con MFA)",
        "aas_auth_token": "Token",
        "aas_usuario": "Usuario (mail de la empresa)",
        "aas_clave": "Contraseña",
        "aas_token": "Token de acceso",
        "aas_tope": "Tope de filas por tabla (0 = sin tope)",
        "aas_ver_tablas": "Ver las tablas del modelo",
        "aas_tablas": "Tablas a traer (vacío = todas)",
        "aas_conectar": "Conectar a Analysis Services",
        "aas_hint_directo": "Se lee en solo lectura (sólo EVALUATE) y queda como una base consultable en SQL. La contraseña no se guarda.",
        "explorar": "Explorar", "eda_fuente": "Analizar",
        "eda_resultado": "El resultado actual",
        "eda_corr": "Correlación entre variables",
        "eda_infl": "Influencia de variables", "eda_objetivo": "Variable objetivo",
        "eda_infl_hint": "Importancia calculada con Random Forest sobre una muestra (hasta 5.000 filas): cuánto ayuda cada variable a predecir la variable objetivo.",
        "eda_pocas": "Se necesitan al menos 2 columnas numéricas con variación para este análisis.",
        "eda_shap_hint": "Valores SHAP sobre Random Forest (muestra de hasta 1.500 filas): el largo de la barra es cuánto influye; ▲ verde = al subir esa variable, sube {objetivo}; ▼ rojo = la reduce.",
        "eda_shap_falta": "Instalá el paquete 'shap' (pip install shap) para ver además la dirección del efecto.",
        "login_titulo": "Iniciar sesión", "login_usuario": "Usuario",
        "login_pin": "PIN", "login_entrar": "Entrar", "login_salir": "Salir",
        "login_error": "Usuario o PIN incorrecto.",
        "login_espera": "Demasiados intentos con ese usuario. Probá de nuevo en {seg} segundos.",
        "login_ayuda": "Esta instalación tiene control de acceso por usuario. Cada consulta queda registrada.",
        "sin_permiso": "No tenés permiso para consultar: {tablas}. El intento quedó registrado.",
        "sin_exportar": "Tu rol no permite exportar datos. Pedile a un administrador que te cambie el rol.",
        "sin_sp": "Tu rol no permite generar stored procedures.",
        "sin_sp_plan": "Disponible desde el plan Profesional. Mejorá tu licencia en mvsqlnlp.com.",
        "sin_optimizar_plan": "El optimizador de CTE está disponible desde el plan Profesional. Mejorá tu licencia en mvsqlnlp.com.",
        "aud_titulo": "Auditoría", "aud_total": "Consultas (30 días)",
        "aud_rechazadas": "Rechazadas", "aud_errores": "Con error",
        "aud_confianza": "Confianza media", "aud_por_usuario": "Consultas por usuario",
        "aud_usuario": "Usuario", "aud_consultas": "Consultas",
        "aud_tablas": "Tablas más consultadas", "aud_ultimas": "Últimas consultas",
        "aud_exportar": "Exportar registro (CSV)", "aud_vacio": "Todavía no hay consultas registradas.",
        "aud_pie": "El registro se guarda solo en esta computadora (auditoria.db). No sale de tu red.",
        "eq_titulo": "Equipo y permisos", "eq_abierto": "Sin usuarios creados, la app funciona en modo abierto: cualquiera que la abra ve toda la base. Creá el primer usuario para activar el control de acceso.",
        "eq_agregar": "Agregar usuario", "eq_nombre": "Nombre", "eq_rol": "Rol",
        # Nombre y descripción de cada rol. Viven acá y no en equipo.ROLES
        # porque ese diccionario es lógica de permisos (compartida con la
        # auditoría y el recorte del catálogo), no texto de pantalla: con
        # la app en inglés se leía "Administrador · Acceso total. Gestiona
        # el equipo y ve la auditoría." en medio de una interfaz en inglés.
        "rol_admin": "Administrador", "rol_analista": "Analista", "rol_lector": "Lector",
        "rold_admin": "Acceso total. Gestiona el equipo y ve la auditoría.",
        "rold_analista": "Consulta y exporta las tablas asignadas.",
        "rold_lector": "Solo consulta. No exporta ni genera procedures.",
        "eq_pin": "PIN (mínimo 4 dígitos)", "eq_crear": "Crear usuario",
        "eq_creado": "Usuario {nombre} creado.", "eq_todas": "todas las tablas",
        "eq_tablas": "tablas", "eq_todas_check": "Acceso a todas las tablas",
        "eq_tablas_sel": "Tablas que puede consultar",
        "eq_conecta_primero": "Conectá una base primero para elegir tablas.",
        "eq_ayuda": "Los PIN se guardan cifrados. La IA solo recibe el esquema de las tablas permitidas para cada usuario.",
        "eq_topes_titulo": "Tope de filas por rol",
        "eq_topes_ayuda": "0 = sin tope (trae todas las filas). Si un tope recorta un resultado, se avisa con el total real.",
        "eq_topes_guardar": "Guardar topes", "eq_topes_ok": "Topes de filas guardados.",
        "tope_recorte": "El resultado se recortó a {n} de {total} filas por el tope de filas de tu rol. Todo lo que aparece abajo —gráfico, análisis y exportes— sale de estas {n} filas.",
        "tope_recorte_sin_total": "El resultado se recortó a {n} filas por el tope de filas de tu rol y la consulta devuelve más. Todo lo que aparece abajo —gráfico, análisis y exportes— sale de estas {n} filas.",
        # Pestaña Control: ¿el resultado es confiable? (control_resultado.py)
        "ctl_titulo": "Control",
        "ctl_intro": "La validación garantiza que la consulta es de solo lectura y que las tablas existen. Esto revisa si el NÚMERO es confiable: columnas con defectos y joins que duplican o descartan filas.",
        "ctl_ok": "Sin señales de problemas en el resultado.",
        "ctl_revisar": "Hay cosas para revisar antes de usar este número.",
        "ctl_error": "El resultado tiene un error: un join está duplicando filas y los totales salen inflados.",
        "ctl_duplicadas": "Filas duplicadas", "ctl_con_alertas": "Columnas con alertas",
        "ctl_perfil": "Perfil de cada columna",
        "ctl_col_columna": "Columna", "ctl_col_tipo": "Tipo", "ctl_col_filas": "Filas",
        "ctl_col_nulos": "Nulos", "ctl_col_pct_nulos": "% nulos", "ctl_col_distintos": "Distintos",
        "ctl_col_minimo": "Mínimo", "ctl_col_maximo": "Máximo", "ctl_col_suma": "Suma",
        "ctl_col_negativos": "Negativos", "ctl_col_frecuente": "Más frecuente", "ctl_col_alertas": "Alertas",
        "ctl_tipo_numero": "número", "ctl_tipo_fecha": "fecha", "ctl_tipo_texto": "texto", "ctl_tipo_booleano": "sí/no",
        "ctl_al_vacia": "vacía: todas las filas en nulo",
        "ctl_al_nulos_altos": "muchos nulos",
        "ctl_al_fecha_centinela": "fechas centinela (1900 / 9999): 'sin fecha' cargado como fecha",
        "ctl_al_constante": "valor único en todas las filas",
        "ctl_al_negativos": "tiene negativos (¿devoluciones o notas de crédito?)",
        "ctl_al_texto_numerico": "números guardados como texto: no se pueden sumar",
        "ctl_al_espacios": "espacios al principio o al final: rompen cruces por texto",
        "ctl_dup_aviso": "{n} filas son copia exacta de otra. Si no las esperabas, un join o la falta de un GROUP BY las está duplicando.",
        "ctl_joins": "Joins de la consulta",
        "ctl_joins_ayuda": "Para cada JOIN se pregunta a la base (solo lectura, sobre las tablas completas) si la clave de cada lado es única y cuántas filas quedan sin pareja. En tablas grandes puede tardar.",
        "ctl_verificar": "Verificar joins contra la base",
        "ctl_sin_joins": "La consulta no une tablas: no hay joins para verificar.",
        "ctl_sin_base": "Conectate a una base para verificar los joins.",
        "ctl_j_join": "Join", "ctl_j_relacion": "Relación", "ctl_j_rep_base": "Claves repetidas (tabla base)",
        "ctl_j_rep_unida": "Claves repetidas (tabla unida)", "ctl_j_huerfanas": "Filas sin pareja",
        "ctl_j_estado": "Estado", "ctl_j_diagnostico": "Diagnóstico",
        "ctl_est_ok": "ok", "ctl_est_revisar": "revisar", "ctl_est_error": "error", "ctl_est_no_verificable": "no verificable",
        "ctl_mot_ok": "Bien: cada fila encuentra una sola pareja.",
        "ctl_mot_1n": "Relación 1 a N: las columnas de {base} se repiten por cada fila de {unida}. Sumarlas infla el total.",
        "ctl_mot_nn": "La clave está repetida en las dos tablas: el join multiplica filas y los totales salen inflados.",
        "ctl_mot_huerfanas_inner": "{n} filas de {base} no tienen pareja en {unida} y el INNER JOIN las descarta: el total sale corto. ¿Correspondía LEFT JOIN?",
        "ctl_mot_huerfanas_left": "{n} filas de {base} no tienen pareja en {unida}: aparecen con las columnas de {unida} en nulo.",
        "ctl_mot_cte": "Une un CTE o una subconsulta: no es una tabla de la base para preguntarle.",
        "ctl_mot_fuera_catalogo": "La tabla o la columna no está en el catálogo visible: no se consultó.",
        "ctl_mot_error_motor": "La base devolvió un error al verificar: {error}",
        "ctl_mot_on_complejo": "El ON tiene condiciones que no son solo claves (vigencias, OR, funciones): no se verifica para no dar un diagnóstico falso.",
        "ctl_mot_no_leido": "No se pudo leer este join (USING, NATURAL, subconsulta o FROM a, b): revisalo a mano.",
        "ctl_no_verificables": "{n} join(s) no se pueden verificar automáticamente: revisalos a mano.",
        "ctl_fallo": "El control no pudo analizar este resultado: {error}",
        "ctl_descargar": "Descargar el control (CSV)",
        "json_hint": "JSON listo para consumir desde otro sistema o API.",
        "plan_titulo": "Plan de ejecución (por qué tarda lo que tarda)",
        "plan_costo": "Costo estimado", "plan_liviano": "liviano",
        "plan_medio": "medio", "plan_pesado": "pesado",
        "plan_sin_problemas": "El motor resuelve esta consulta sin escaneos completos.",
        "plan_no_disponible": "Este motor no expone el plan de ejecución desde acá.",
        "plan_pie": "Lectura del plan que devuelve tu motor de base de datos. No se ejecutó la consulta de nuevo.",
        "diagrama": "Diagrama de relaciones", "diagrama_tablas": "Tablas a mostrar",
        # Panel de frescura: cuándo se cargó por última vez cada tabla.
        "fr_titulo": "Frescura de los datos",
        "fr_ayuda": "Última carga de cada tabla del esquema. Una consulta impecable "
                    "sobre una tabla que no se actualiza hace cinco días devuelve un "
                    "número impecable y equivocado.",
        "fr_frecuencia": "Frecuencia de carga esperada",
        "fr_diaria": "Diaria", "fr_semanal": "Semanal", "fr_mensual": "Mensual",
        "fr_revisar": "Revisar ahora",
        "fr_corriendo": "Consultando la última carga de cada tabla…",
        "fr_tabla": "Tabla", "fr_columna": "Columna de fecha",
        "fr_ultima": "Última carga", "fr_antiguedad": "Antigüedad",
        "fr_filas": "Filas", "fr_estado": "Estado",
        "fr_al_dia": "Al día", "fr_atrasada": "Atrasada",
        "fr_sin_fecha": "Sin fecha", "fr_error": "Error", "fr_futura": "Fecha futura",
        "fr_aprox": "aproximada",
        "fr_aprox_ayuda": "La columna es de fecha, pero su nombre no indica que sea "
                          "una marca de carga: tomalo como referencia, no como dato firme.",
        "fr_sin_conexion": "Conectate a una base para ver la frescura de sus tablas.",
        "fr_nada": "Ninguna tabla del esquema tiene una columna de fecha, así que no "
                   "hay de dónde deducir cuándo se cargó.",
        "fr_nota_futura": "Hay tablas con fecha posterior a hoy: revisá el reloj del "
                          "servidor o si la carga usa fecha proyectada.",
        "diagrama_pie": "Línea continua: clave foránea declarada. Línea punteada: relación deducida del nombre "
                        "de las columnas (mapa semántico) — es la que la IA usa para unir esas tablas.",
        "diagrama_rel": "Relaciones detectadas", "diagrama_desde": "Desde",
        "diagrama_col": "Columna", "diagrama_hacia": "Hacia", "diagrama_col_dest": "Columna destino",
        "diagrama_sin_rel": "No se detectaron relaciones en esta base: ni claves foráneas declaradas ni "
                            "columnas que se puedan unir por el nombre.",
        "diagrama_sueltas": "Sin relaciones: {tablas}",
        "cua_titulo": "Cuadernos", "cua_vacio": "Todavía no creaste cuadernos. Un cuaderno es un informe reutilizable: texto, preguntas y SQL con variables que cambiás cada mes.",
        "cua_nuevo": "Nuevo cuaderno", "cua_nombre": "Nombre del cuaderno",
        "cua_desc": "Descripción (opcional)", "cua_crear": "Crear",
        "cua_creado": "Cuaderno creado.", "cua_abrir": "Abrir",
        "cua_cerrar": "Cerrar", "cua_exportar": "Exportar cuaderno (Markdown)",
        "cua_faltan": "Faltan valores para: {vars}",
        "cua_error_celda": "Error en la celda {n}",
        "cua_ayuda": "Si tenés una consulta hecha, el cuaderno arranca con ella. Escribí {{mes}} o {{sucursal}} en el SQL para convertirlo en variable.",
    },
    "en": {
        "titulo": "MV SQL NLP", "sub": "Your database, in your language. Ask in plain words — AI generates optimized SQL, validates it against your schema, and returns tables, charts and analysis.",
        "config": "Settings", "idioma": "Language", "ia": "AI provider",
        "modelo": "Model", "apikey": "API key", "probar": "Test connection",
        "actualizar_modelos": "Refresh models",
        "actualizando_modelos": "Checking available models…",
        "modelos_actualizados": "Found {n} models — you can now pick the latest versions.",
        "modelos_sin_cambios": "The provider didn't return any new models.",
        "modelos_falta_key": "Enter your API key before refreshing the models.",
        "privacidad": "Strict privacy mode",
        "privacidad_ayuda": "On: no row of your data ever travels to the AI — only your question and the relevant table/column names. You give up the written analysis of the result (table and chart stay the same). Off: a sample of up to 20 result rows travels for the analysis. With local Ollama nothing leaves your machine either way.",
        "privacidad_nota": "Strict privacy mode: the written analysis is off so that no row travels to the AI. Table and chart are unaffected.",
        "bd": "Database", "motor_bd": "Engine", "conectar": "Connect",
        "tablas_ok": "tables loaded", "ver_esquema": "View schema",
        "pregunta_ph": "E.g.: monthly revenue this year, by branch?",
        "tu_pregunta": "Your question", "consultar": "Run",
        "ejemplos": "Examples", "generando": "Generating SQL with AI and validating against your schema…",
        "tablas_rag": "Relevant tables detected", "sql_gen": "Generated SQL",
        "validado": "SQL validated against the real schema (no invented names)",
        "confianza": "Confidence", "supuestos": "Model assumptions",
        "conf_intervalo": "range", "conf_modelo": "model",
        "conf_validacion": "validation",
        "conf_ejecucion": "execution",
        "conf_joins": "map JOINs",
        "pie": "MV SQL NLP · you decide what travels to the AI: the schema to write "
               "the SQL, and not a single row of data with strict privacy mode on · "
               "SELECT only · optimized CTEs · mvsqlnlp.com",
        "resultado": "Result", "filas": "Rows", "columnas": "Columns",
        "tabla": "Table", "grafico": "Chart", "analisis": "Analysis",
        "exportar": "Export", "guardar": "Save query",
        "nombre_consulta": "Query name", "guardada": "Query saved",
        "biblioteca": "Saved queries", "ejecutar": "Run",
        "borrar": "Delete", "sin_guardadas": "No saved queries yet.",
        "sp": "Generate stored procedure", "sp_nombre": "Procedure name",
        "optimizar": "Optimize SQL (CTE)", "falta_key": "Set up the AI provider in the sidebar.",
        "falta_bd": "Connect a database in the sidebar.",
        "historial": "History", "descargar": "Download",
        "err_valid": "Validation found problems:", "advertencias": "Warnings",
        "sin_grafico": "No automatic chart for this data shape.",
        "demo_hint": "No database yet? Use the demo: SQLite engine, path cartera_demo.db (generate it with: python generar_db_demo.py).",
        "fuente_activa": "Active source",
        "fuente_demo": "Demo data (synthetic database). Connect your file or database and the whole app switches to it.",
        "fuente_usuario": "Your data: {nombre}. Every section uses this source; the demo is hidden.",
        "fuente_volver": "Back to the demo",
        "fuente_ninguna": "No data source",
        "ej_contar": "How many records does {tabla} have?",
        "ej_primeras": "Show me the first 10 rows of {tabla}",
        "creditos_activos": "Active credits — {n} included ({plan})",
        "creditos_licencia": "License for {email} · expires {vence}",
        "creditos_falta": "licencia_mvsql.json not found in this folder. This provider only works in the zip purchased with embedded credits.",
        "creditos_comprar": "[Buy credits]({url})",
        "fmt_titulo": "Number format", "fmt_dec": "Decimals",
        "fmt_miles": "Thousands separator", "fmt_estilo": "Style",
        "fmt_pct_dec": "Decimals in percentages", "fmt_moneda": "Currency",
        "fmt_sin_moneda": "(no currency)",
        "fmt_moneda_todas": "Apply currency to every numeric column",
        "fmt_hint": "Applies to tables, charts and the AI answer.",
        "tipo_grafico": "Chart type", "eje_x": "X axis", "eje_y": "Y axis",
        "g_auto": "Automatic (based on the data)", "g_barras": "Bars",
        "g_barras_h": "Horizontal bars", "g_linea": "Line", "g_area": "Area",
        "g_torta": "Pie", "g_dispersion": "Scatter", "g_histo": "Histogram",
        "archivo": "File (CSV / Excel / Parquet)",
        "fab_auth": "How to sign in",
        "fab_auth_interactivo": "With my account (opens the browser)",
        "fab_auth_spn": "Service principal (agent or unattended process)",
        "fab_auth_automatico": "Automatic (Fabric notebook, az login)",
        "fab_servidor": "SQL connection string of the endpoint",
        "fab_base": "Lakehouse or Warehouse",
        "fab_usuario": "Application (client) ID",
        "fab_password": "App registration secret",
        "fab_mail": "Your email (optional)",
        "fab_hint": "Copy the server from the portal: in the Lakehouse or Warehouse, Settings → SQL analytics endpoint → SQL connection string. Fabric does not accept SQL username and password: the connection always goes through Entra ID, encrypted.",
        "subir_archivo": "Upload your file",
        "archivo_hint": "The file becomes an instantly queryable base and is cached: the next load is immediate. Excel: each sheet becomes a table.",
        "archivo_falta": "Upload a file first.",
        "aas": "Azure Analysis Services / MDW",
        "aas_hint": "Analysis Services speaks DAX, not SQL: connect below and its tables become a SQL-queryable base, read-only.",
        "aas_usar": "Use the {n} table(s) the suite brought",
        "aas_listo": "Source: {etiqueta} ({n} tables, turned into a read-only queryable base).",
        "aas_servidor": "Server",
        "aas_modelo": "Model (MDW database)",
        "aas_ver_modelos": "🔎 List the server's models",
        "aas_modelo_lista": "Model (MDW database): pick it from the list",
        "aas_modelo_mano": "…or type it in",
        "aas_auth": "How to sign in",
        "aas_auth_usuario": "Company user and password",
        "aas_auth_ventana": "Microsoft window (with MFA)",
        "aas_auth_token": "Token",
        "aas_usuario": "User (company email)",
        "aas_clave": "Password",
        "aas_token": "Access token",
        "aas_tope": "Row cap per table (0 = no cap)",
        "aas_ver_tablas": "List the model's tables",
        "aas_tablas": "Tables to bring (empty = all)",
        "aas_conectar": "Connect to Analysis Services",
        "aas_hint_directo": "Read-only (EVALUATE only) and kept as a SQL-queryable base. The password is not stored.",
        "explorar": "Explore", "eda_fuente": "Analyze",
        "eda_resultado": "Current result",
        "eda_corr": "Correlation between variables",
        "eda_infl": "Variable influence", "eda_objetivo": "Target variable",
        "eda_infl_hint": "Importance computed with a Random Forest on a sample (up to 5,000 rows): how much each variable helps predict the target.",
        "eda_pocas": "At least 2 numeric columns with variation are needed for this analysis.",
        "eda_shap_hint": "SHAP values on a Random Forest (sample of up to 1,500 rows): bar length is how much it influences; ▲ green = increasing that variable increases {objetivo}; ▼ red = it decreases it.",
        "eda_shap_falta": "Install the 'shap' package (pip install shap) to also see the direction of the effect.",
        "login_titulo": "Sign in", "login_usuario": "User",
        "login_pin": "PIN", "login_entrar": "Sign in", "login_salir": "Sign out",
        "login_error": "Wrong user or PIN.",
        "login_espera": "Too many attempts for that user. Try again in {seg} seconds.",
        "login_ayuda": "This installation has per-user access control. Every query is logged.",
        "sin_permiso": "You don't have permission to query: {tablas}. The attempt was logged.",
        "sin_exportar": "Your role can't export data. Ask an administrator to change your role.",
        "sin_sp": "Your role can't generate stored procedures.",
        "sin_sp_plan": "Available from the Professional plan. Upgrade your licence at mvsqlnlp.com.",
        "sin_optimizar_plan": "The CTE optimizer is available from the Professional plan. Upgrade your licence at mvsqlnlp.com.",
        "aud_titulo": "Audit", "aud_total": "Queries (30 days)",
        "aud_rechazadas": "Blocked", "aud_errores": "With errors",
        "aud_confianza": "Average confidence", "aud_por_usuario": "Queries per user",
        "aud_usuario": "User", "aud_consultas": "Queries",
        "aud_tablas": "Most queried tables", "aud_ultimas": "Latest queries",
        "aud_exportar": "Export log (CSV)", "aud_vacio": "No queries logged yet.",
        "aud_pie": "The log is stored only on this computer (auditoria.db). It never leaves your network.",
        "eq_titulo": "Team and permissions", "eq_abierto": "With no users created, the app runs in open mode: anyone who opens it sees the whole database. Create the first user to turn on access control.",
        "eq_agregar": "Add user", "eq_nombre": "Name", "eq_rol": "Role",
        "rol_admin": "Administrator", "rol_analista": "Analyst", "rol_lector": "Reader",
        "rold_admin": "Full access. Manages the team and sees the audit log.",
        "rold_analista": "Queries and exports the tables assigned to them.",
        "rold_lector": "Query only. Cannot export or generate procedures.",
        "eq_pin": "PIN (at least 4 digits)", "eq_crear": "Create user",
        "eq_creado": "User {nombre} created.", "eq_todas": "all tables",
        "eq_tablas": "tables", "eq_todas_check": "Access to all tables",
        "eq_tablas_sel": "Tables this user can query",
        "eq_conecta_primero": "Connect a database first to pick tables.",
        "eq_ayuda": "PINs are stored hashed. The AI only receives the schema of the tables each user is allowed to see.",
        "eq_topes_titulo": "Row cap per role",
        "eq_topes_ayuda": "0 = no cap (fetches every row). If a cap cuts a result, you are told the real total.",
        "eq_topes_guardar": "Save caps", "eq_topes_ok": "Row caps saved.",
        "tope_recorte": "The result was cut to {n} of {total} rows by your role's row cap. Everything below —chart, analysis and exports— comes from these {n} rows.",
        "tope_recorte_sin_total": "The result was cut to {n} rows by your role's row cap and the query returns more. Everything below —chart, analysis and exports— comes from these {n} rows.",
        # Control tab: is the result trustworthy? (control_resultado.py)
        "ctl_titulo": "Control",
        "ctl_intro": "Validation guarantees the query is read-only and that the tables exist. This checks whether the NUMBER can be trusted: defective columns and joins that duplicate or drop rows.",
        "ctl_ok": "No signs of problems in the result.",
        "ctl_revisar": "There are things to review before using this number.",
        "ctl_error": "The result has an error: a join is duplicating rows and the totals are inflated.",
        "ctl_duplicadas": "Duplicate rows", "ctl_con_alertas": "Columns with alerts",
        "ctl_perfil": "Profile of each column",
        "ctl_col_columna": "Column", "ctl_col_tipo": "Type", "ctl_col_filas": "Rows",
        "ctl_col_nulos": "Nulls", "ctl_col_pct_nulos": "% nulls", "ctl_col_distintos": "Distinct",
        "ctl_col_minimo": "Minimum", "ctl_col_maximo": "Maximum", "ctl_col_suma": "Sum",
        "ctl_col_negativos": "Negatives", "ctl_col_frecuente": "Most frequent", "ctl_col_alertas": "Alerts",
        "ctl_tipo_numero": "number", "ctl_tipo_fecha": "date", "ctl_tipo_texto": "text", "ctl_tipo_booleano": "yes/no",
        "ctl_al_vacia": "empty: every row is null",
        "ctl_al_nulos_altos": "many nulls",
        "ctl_al_fecha_centinela": "sentinel dates (1900 / 9999): 'no date' stored as a date",
        "ctl_al_constante": "same value in every row",
        "ctl_al_negativos": "has negatives (returns or credit notes?)",
        "ctl_al_texto_numerico": "numbers stored as text: they cannot be summed",
        "ctl_al_espacios": "leading or trailing spaces: they break text matches",
        "ctl_dup_aviso": "{n} rows are an exact copy of another one. If you did not expect them, a join or a missing GROUP BY is duplicating them.",
        "ctl_joins": "Joins in the query",
        "ctl_joins_ayuda": "For each JOIN the database is asked (read-only, over the full tables) whether each side's key is unique and how many rows have no match. It may take a while on large tables.",
        "ctl_verificar": "Check joins against the database",
        "ctl_sin_joins": "The query does not join tables: there are no joins to check.",
        "ctl_sin_base": "Connect to a database to check the joins.",
        "ctl_j_join": "Join", "ctl_j_relacion": "Relationship", "ctl_j_rep_base": "Repeated keys (base table)",
        "ctl_j_rep_unida": "Repeated keys (joined table)", "ctl_j_huerfanas": "Rows without a match",
        "ctl_j_estado": "Status", "ctl_j_diagnostico": "Diagnosis",
        "ctl_est_ok": "ok", "ctl_est_revisar": "review", "ctl_est_error": "error", "ctl_est_no_verificable": "not checkable",
        "ctl_mot_ok": "Fine: each row finds exactly one match.",
        "ctl_mot_1n": "One-to-many: the columns of {base} repeat for every row of {unida}. Summing them inflates the total.",
        "ctl_mot_nn": "The key is repeated in both tables: the join multiplies rows and the totals are inflated.",
        "ctl_mot_huerfanas_inner": "{n} rows of {base} have no match in {unida} and the INNER JOIN drops them: the total comes out short. Should it be a LEFT JOIN?",
        "ctl_mot_huerfanas_left": "{n} rows of {base} have no match in {unida}: they show up with the columns of {unida} as null.",
        "ctl_mot_cte": "It joins a CTE or a subquery: it is not a database table that can be asked.",
        "ctl_mot_fuera_catalogo": "The table or column is not in the visible catalog: it was not queried.",
        "ctl_mot_error_motor": "The database returned an error while checking: {error}",
        "ctl_mot_on_complejo": "The ON has conditions that are not just keys (validity ranges, OR, functions): it is not checked, to avoid a false diagnosis.",
        "ctl_mot_no_leido": "This join could not be read (USING, NATURAL, subquery or FROM a, b): review it by hand.",
        "ctl_no_verificables": "{n} join(s) cannot be checked automatically: review them by hand.",
        "ctl_fallo": "The control could not analyze this result: {error}",
        "ctl_descargar": "Download the control (CSV)",
        "json_hint": "JSON ready to consume from another system or API.",
        "plan_titulo": "Execution plan (why it takes what it takes)",
        "plan_costo": "Estimated cost", "plan_liviano": "light",
        "plan_medio": "medium", "plan_pesado": "heavy",
        "plan_sin_problemas": "The engine resolves this query without full scans.",
        "plan_no_disponible": "This engine doesn't expose the execution plan from here.",
        "plan_pie": "Reading of the plan your database engine returned. The query was not run again.",
        "diagrama": "Relationship diagram", "diagrama_tablas": "Tables to show",
        "fr_titulo": "Data freshness",
        "fr_ayuda": "Last load of every table in the schema. A flawless query against "
                    "a table that hasn't been refreshed in five days returns a flawless, "
                    "wrong number.",
        "fr_frecuencia": "Expected load frequency",
        "fr_diaria": "Daily", "fr_semanal": "Weekly", "fr_mensual": "Monthly",
        "fr_revisar": "Check now",
        "fr_corriendo": "Reading the last load of each table…",
        "fr_tabla": "Table", "fr_columna": "Date column",
        "fr_ultima": "Last load", "fr_antiguedad": "Age",
        "fr_filas": "Rows", "fr_estado": "Status",
        "fr_al_dia": "Up to date", "fr_atrasada": "Stale",
        "fr_sin_fecha": "No date", "fr_error": "Error", "fr_futura": "Future date",
        "fr_aprox": "approximate",
        "fr_aprox_ayuda": "The column is a date, but its name doesn't suggest it marks "
                          "a load: treat it as a hint, not a hard fact.",
        "fr_sin_conexion": "Connect to a database to see how fresh its tables are.",
        "fr_nada": "No table in the schema has a date column, so there is nothing to "
                   "infer the load time from.",
        "fr_nota_futura": "Some tables have a date later than today: check the server "
                          "clock, or whether the load uses a projected date.",
        "diagrama_pie": "Solid line: declared foreign key. Dashed line: relationship inferred from the column "
                        "names (semantic map) — the one the AI uses to join those tables.",
        "diagrama_rel": "Relationships found", "diagrama_desde": "From",
        "diagrama_col": "Column", "diagrama_hacia": "To", "diagrama_col_dest": "Target column",
        "diagrama_sin_rel": "No relationships were found in this database: no declared foreign keys and no "
                            "columns that can be joined by their names.",
        "diagrama_sueltas": "No relationships: {tablas}",
        "cua_titulo": "Notebooks", "cua_vacio": "No notebooks yet. A notebook is a reusable report: text, questions and SQL with variables you change every month.",
        "cua_nuevo": "New notebook", "cua_nombre": "Notebook name",
        "cua_desc": "Description (optional)", "cua_crear": "Create",
        "cua_creado": "Notebook created.", "cua_abrir": "Open",
        "cua_cerrar": "Close", "cua_exportar": "Export notebook (Markdown)",
        "cua_faltan": "Missing values for: {vars}",
        "cua_error_celda": "Error in cell {n}",
        "cua_ayuda": "If you already ran a query, the notebook starts with it. Write {{month}} or {{branch}} in the SQL to turn it into a variable.",
    },
    "pt": {
        "titulo": "MV SQL NLP", "sub": "Seu banco de dados, no seu idioma. Pergunte em linguagem natural — a IA gera SQL otimizado, valida contra seu esquema e devolve tabelas, gráficos e análises.",
        "config": "Configuração", "idioma": "Idioma", "ia": "Provedor de IA",
        "modelo": "Modelo", "apikey": "API key", "probar": "Testar conexão",
        "actualizar_modelos": "Atualizar modelos",
        "actualizando_modelos": "Consultando os modelos disponíveis…",
        "modelos_actualizados": "Foram encontrados {n} modelos — já dá para escolher as últimas versões.",
        "modelos_sin_cambios": "O provedor não retornou modelos novos.",
        "modelos_falta_key": "Coloque sua API key antes de atualizar os modelos.",
        "privacidad": "Modo privacidade estrita",
        "privacidad_ayuda": "Ativado: nenhuma linha dos seus dados viaja para a IA — só a sua pergunta e os nomes das tabelas/colunas relevantes. Você abre mão da análise escrita do resultado (a tabela e o gráfico continuam iguais). Desativado: para a análise viaja uma amostra de até 20 linhas do resultado. Com Ollama local nada sai da sua máquina em nenhum caso.",
        "privacidad_nota": "Modo privacidade estrita: a análise escrita está desativada para que nenhuma linha viaje para a IA. Tabela e gráfico não mudam.",
        "bd": "Banco de dados", "motor_bd": "Motor", "conectar": "Conectar",
        "tablas_ok": "tabelas carregadas", "ver_esquema": "Ver esquema",
        "pregunta_ph": "Ex.: quanto faturamos por mês este ano, por filial?",
        "tu_pregunta": "Sua pergunta", "consultar": "Consultar",
        "ejemplos": "Exemplos", "generando": "Gerando SQL com IA e validando contra seu esquema…",
        "tablas_rag": "Tabelas relevantes detectadas", "sql_gen": "SQL gerado",
        "validado": "SQL validado contra o esquema real (sem nomes inventados)",
        "confianza": "Confiança", "supuestos": "Suposições do modelo",
        "conf_intervalo": "intervalo", "conf_modelo": "modelo",
        "conf_validacion": "validação",
        "conf_ejecucion": "execução",
        "conf_joins": "JOINs do mapa",
        "pie": "MV SQL NLP · você decide o que viaja para a IA: o esquema para gerar "
               "o SQL, e nenhuma linha de dados com o modo privacidade ativado · "
               "somente SELECT · CTEs otimizados · mvsqlnlp.com",
        "resultado": "Resultado", "filas": "Linhas", "columnas": "Colunas",
        "tabla": "Tabela", "grafico": "Gráfico", "analisis": "Análise",
        "exportar": "Exportar", "guardar": "Salvar consulta",
        "nombre_consulta": "Nome da consulta", "guardada": "Consulta salva",
        "biblioteca": "Consultas salvas", "ejecutar": "Executar",
        "borrar": "Excluir", "sin_guardadas": "Nenhuma consulta salva ainda.",
        "sp": "Gerar stored procedure", "sp_nombre": "Nome do procedure",
        "optimizar": "Otimizar SQL (CTE)", "falta_key": "Configure o provedor de IA na barra lateral.",
        "falta_bd": "Conecte um banco de dados na barra lateral.",
        "historial": "Histórico", "descargar": "Baixar",
        "err_valid": "A validação encontrou problemas:", "advertencias": "Avisos",
        "sin_grafico": "Sem gráfico automático para este formato de dados.",
        "demo_hint": "Sem banco próprio? Use a demo: motor SQLite, caminho cartera_demo.db (gere com: python generar_db_demo.py).",
        "fuente_activa": "Fonte ativa",
        "fuente_demo": "Dados de demonstração (banco sintético). Conecte seu arquivo ou banco e todo o app passa a usá-lo.",
        "fuente_usuario": "Seus dados: {nombre}. Todas as seções usam esta fonte; a demo não aparece.",
        "fuente_volver": "Voltar para a demo",
        "fuente_ninguna": "Sem fonte de dados",
        "ej_contar": "Quantos registros tem {tabla}?",
        "ej_primeras": "Mostre as primeiras 10 linhas de {tabla}",
        "creditos_activos": "Créditos ativos — {n} incluídos ({plan})",
        "creditos_licencia": "Licença de {email} · vence {vence}",
        "creditos_falta": "licencia_mvsql.json não encontrado nesta pasta. Este provedor só funciona no zip comprado com créditos embutidos.",
        "creditos_comprar": "[Comprar créditos]({url})",
        "fmt_titulo": "Formato de números", "fmt_dec": "Decimais",
        "fmt_miles": "Separador de milhares", "fmt_estilo": "Estilo",
        "fmt_pct_dec": "Decimais em porcentagens", "fmt_moneda": "Moeda",
        "fmt_sin_moneda": "(sem moeda)",
        "fmt_moneda_todas": "Aplicar moeda a todas as colunas numéricas",
        "fmt_hint": "Aplica-se a tabelas, gráficos e à resposta da IA.",
        "tipo_grafico": "Tipo de gráfico", "eje_x": "Eixo X", "eje_y": "Eixo Y",
        "g_auto": "Automático (conforme os dados)", "g_barras": "Barras",
        "g_barras_h": "Barras horizontais", "g_linea": "Linha", "g_area": "Área",
        "g_torta": "Pizza", "g_dispersion": "Dispersão", "g_histo": "Histograma",
        "archivo": "Arquivo (CSV / Excel / Parquet)",
        "fab_auth": "Como entrar",
        "fab_auth_interactivo": "Com a minha conta (abre o navegador)",
        "fab_auth_spn": "Service principal (agente ou processo desassistido)",
        "fab_auth_automatico": "Automática (notebook do Fabric, az login)",
        "fab_servidor": "SQL connection string do endpoint",
        "fab_base": "Lakehouse ou Warehouse",
        "fab_usuario": "Application (client) ID",
        "fab_password": "Segredo do app registration",
        "fab_mail": "Seu e-mail (opcional)",
        "fab_hint": "Copie o servidor do portal: no Lakehouse ou Warehouse, Settings → SQL analytics endpoint → SQL connection string. O Fabric não aceita usuário e senha do SQL: a conexão vai sempre por Entra ID e criptografada.",
        "subir_archivo": "Envie seu arquivo",
        "archivo_hint": "O arquivo vira uma base consultável na hora e fica em cache: a próxima carga é imediata. Excel: cada planilha vira uma tabela.",
        "archivo_falta": "Envie um arquivo primeiro.",
        "aas": "Azure Analysis Services / MDW",
        "aas_hint": "O Analysis Services fala DAX, não SQL: conecte abaixo e as tabelas viram uma base consultável em SQL, só leitura.",
        "aas_usar": "Usar as {n} tabela(s) que a suíte trouxe",
        "aas_listo": "Fonte: {etiqueta} ({n} tabelas, convertidas em uma base consultável só leitura).",
        "aas_servidor": "Servidor",
        "aas_modelo": "Modelo (base do MDW)",
        "aas_ver_modelos": "🔎 Ver os modelos do servidor",
        "aas_modelo_lista": "Modelo (base do MDW): escolha na lista",
        "aas_modelo_mano": "…ou digite à mão",
        "aas_auth": "Como entrar",
        "aas_auth_usuario": "Usuário e senha da empresa",
        "aas_auth_ventana": "Janela da Microsoft (com MFA)",
        "aas_auth_token": "Token",
        "aas_usuario": "Usuário (e-mail da empresa)",
        "aas_clave": "Senha",
        "aas_token": "Token de acesso",
        "aas_tope": "Limite de linhas por tabela (0 = sem limite)",
        "aas_ver_tablas": "Ver as tabelas do modelo",
        "aas_tablas": "Tabelas a trazer (vazio = todas)",
        "aas_conectar": "Conectar ao Analysis Services",
        "aas_hint_directo": "Leitura somente (só EVALUATE) e fica como uma base consultável em SQL. A senha não é guardada.",
        "explorar": "Explorar", "eda_fuente": "Analisar",
        "eda_resultado": "O resultado atual",
        "eda_corr": "Correlação entre variáveis",
        "eda_infl": "Influência de variáveis", "eda_objetivo": "Variável alvo",
        "eda_infl_hint": "Importância calculada com Random Forest sobre uma amostra (até 5.000 linhas): quanto cada variável ajuda a prever a variável alvo.",
        "eda_pocas": "São necessárias pelo menos 2 colunas numéricas com variação para esta análise.",
        "eda_shap_hint": "Valores SHAP sobre Random Forest (amostra de até 1.500 linhas): o comprimento da barra é o quanto influencia; ▲ verde = aumentar essa variável aumenta {objetivo}; ▼ vermelho = a reduz.",
        "eda_shap_falta": "Instale o pacote 'shap' (pip install shap) para ver também a direção do efeito.",
        "login_titulo": "Entrar", "login_usuario": "Usuário",
        "login_pin": "PIN", "login_entrar": "Entrar", "login_salir": "Sair",
        "login_error": "Usuário ou PIN incorreto.",
        "login_espera": "Muitas tentativas com esse usuário. Tente de novo em {seg} segundos.",
        "login_ayuda": "Esta instalação tem controle de acesso por usuário. Cada consulta fica registrada.",
        "sin_permiso": "Você não tem permissão para consultar: {tablas}. A tentativa foi registrada.",
        "sin_exportar": "Seu perfil não permite exportar dados. Peça a um administrador para alterar seu perfil.",
        "sin_sp": "Seu perfil não permite gerar stored procedures.",
        "sin_sp_plan": "Disponível a partir do plano Profissional. Melhore sua licença em mvsqlnlp.com.",
        "sin_optimizar_plan": "O otimizador de CTE está disponível a partir do plano Profissional. Melhore sua licença em mvsqlnlp.com.",
        "aud_titulo": "Auditoria", "aud_total": "Consultas (30 dias)",
        "aud_rechazadas": "Bloqueadas", "aud_errores": "Com erro",
        "aud_confianza": "Confiança média", "aud_por_usuario": "Consultas por usuário",
        "aud_usuario": "Usuário", "aud_consultas": "Consultas",
        "aud_tablas": "Tabelas mais consultadas", "aud_ultimas": "Últimas consultas",
        "aud_exportar": "Exportar registro (CSV)", "aud_vacio": "Ainda não há consultas registradas.",
        "aud_pie": "O registro fica só neste computador (auditoria.db). Não sai da sua rede.",
        "eq_titulo": "Equipe e permissões", "eq_abierto": "Sem usuários criados, o app funciona em modo aberto: qualquer um que abrir vê todo o banco. Crie o primeiro usuário para ativar o controle de acesso.",
        "eq_agregar": "Adicionar usuário", "eq_nombre": "Nome", "eq_rol": "Perfil",
        "rol_admin": "Administrador", "rol_analista": "Analista", "rol_lector": "Leitor",
        "rold_admin": "Acesso total. Gerencia a equipe e vê a auditoria.",
        "rold_analista": "Consulta e exporta as tabelas atribuídas.",
        "rold_lector": "Somente consulta. Não exporta nem gera procedures.",
        "eq_pin": "PIN (mínimo 4 dígitos)", "eq_crear": "Criar usuário",
        "eq_creado": "Usuário {nombre} criado.", "eq_todas": "todas as tabelas",
        "eq_tablas": "tabelas", "eq_todas_check": "Acesso a todas as tabelas",
        "eq_tablas_sel": "Tabelas que pode consultar",
        "eq_conecta_primero": "Conecte um banco primeiro para escolher tabelas.",
        "eq_ayuda": "Os PINs são guardados com hash. A IA só recebe o esquema das tabelas permitidas para cada usuário.",
        "eq_topes_titulo": "Limite de linhas por perfil",
        "eq_topes_ayuda": "0 = sem limite (traz todas as linhas). Se um limite cortar um resultado, o total real é informado.",
        "eq_topes_guardar": "Salvar limites", "eq_topes_ok": "Limites de linhas salvos.",
        "tope_recorte": "O resultado foi cortado para {n} de {total} linhas pelo limite de linhas do seu perfil. Tudo o que aparece abaixo —gráfico, análise e exportações— vem dessas {n} linhas.",
        "tope_recorte_sin_total": "O resultado foi cortado para {n} linhas pelo limite de linhas do seu perfil e a consulta retorna mais. Tudo o que aparece abaixo —gráfico, análise e exportações— vem dessas {n} linhas.",
        # Aba Controle: o resultado é confiável? (control_resultado.py)
        "ctl_titulo": "Controle",
        "ctl_intro": "A validação garante que a consulta é somente leitura e que as tabelas existem. Isto verifica se o NÚMERO é confiável: colunas com defeitos e joins que duplicam ou descartam linhas.",
        "ctl_ok": "Sem sinais de problemas no resultado.",
        "ctl_revisar": "Há pontos a revisar antes de usar este número.",
        "ctl_error": "O resultado tem um erro: um join está duplicando linhas e os totais saem inflados.",
        "ctl_duplicadas": "Linhas duplicadas", "ctl_con_alertas": "Colunas com alertas",
        "ctl_perfil": "Perfil de cada coluna",
        "ctl_col_columna": "Coluna", "ctl_col_tipo": "Tipo", "ctl_col_filas": "Linhas",
        "ctl_col_nulos": "Nulos", "ctl_col_pct_nulos": "% nulos", "ctl_col_distintos": "Distintos",
        "ctl_col_minimo": "Mínimo", "ctl_col_maximo": "Máximo", "ctl_col_suma": "Soma",
        "ctl_col_negativos": "Negativos", "ctl_col_frecuente": "Mais frequente", "ctl_col_alertas": "Alertas",
        "ctl_tipo_numero": "número", "ctl_tipo_fecha": "data", "ctl_tipo_texto": "texto", "ctl_tipo_booleano": "sim/não",
        "ctl_al_vacia": "vazia: todas as linhas nulas",
        "ctl_al_nulos_altos": "muitos nulos",
        "ctl_al_fecha_centinela": "datas sentinela (1900 / 9999): 'sem data' gravado como data",
        "ctl_al_constante": "valor único em todas as linhas",
        "ctl_al_negativos": "tem negativos (devoluções ou notas de crédito?)",
        "ctl_al_texto_numerico": "números gravados como texto: não podem ser somados",
        "ctl_al_espacios": "espaços no início ou no fim: quebram cruzamentos por texto",
        "ctl_dup_aviso": "{n} linhas são cópia exata de outra. Se você não as esperava, um join ou a falta de um GROUP BY está duplicando.",
        "ctl_joins": "Joins da consulta",
        "ctl_joins_ayuda": "Para cada JOIN a base é consultada (somente leitura, sobre as tabelas completas) para saber se a chave de cada lado é única e quantas linhas ficam sem par. Em tabelas grandes pode demorar.",
        "ctl_verificar": "Verificar joins na base",
        "ctl_sin_joins": "A consulta não une tabelas: não há joins para verificar.",
        "ctl_sin_base": "Conecte-se a uma base para verificar os joins.",
        "ctl_j_join": "Join", "ctl_j_relacion": "Relação", "ctl_j_rep_base": "Chaves repetidas (tabela base)",
        "ctl_j_rep_unida": "Chaves repetidas (tabela unida)", "ctl_j_huerfanas": "Linhas sem par",
        "ctl_j_estado": "Estado", "ctl_j_diagnostico": "Diagnóstico",
        "ctl_est_ok": "ok", "ctl_est_revisar": "revisar", "ctl_est_error": "erro", "ctl_est_no_verificable": "não verificável",
        "ctl_mot_ok": "Certo: cada linha encontra um único par.",
        "ctl_mot_1n": "Relação 1 para N: as colunas de {base} se repetem para cada linha de {unida}. Somá-las infla o total.",
        "ctl_mot_nn": "A chave está repetida nas duas tabelas: o join multiplica linhas e os totais saem inflados.",
        "ctl_mot_huerfanas_inner": "{n} linhas de {base} não têm par em {unida} e o INNER JOIN as descarta: o total sai menor. Deveria ser LEFT JOIN?",
        "ctl_mot_huerfanas_left": "{n} linhas de {base} não têm par em {unida}: aparecem com as colunas de {unida} nulas.",
        "ctl_mot_cte": "Une um CTE ou uma subconsulta: não é uma tabela da base para consultar.",
        "ctl_mot_fuera_catalogo": "A tabela ou a coluna não está no catálogo visível: não foi consultada.",
        "ctl_mot_error_motor": "A base devolveu um erro ao verificar: {error}",
        "ctl_mot_on_complejo": "O ON tem condições que não são só chaves (vigências, OR, funções): não é verificado para não dar um diagnóstico falso.",
        "ctl_mot_no_leido": "Não foi possível ler este join (USING, NATURAL, subconsulta ou FROM a, b): revise manualmente.",
        "ctl_no_verificables": "{n} join(s) não podem ser verificados automaticamente: revise manualmente.",
        "ctl_fallo": "O controle não conseguiu analisar este resultado: {error}",
        "ctl_descargar": "Baixar o controle (CSV)",
        "json_hint": "JSON pronto para consumir de outro sistema ou API.",
        "plan_titulo": "Plano de execução (por que demora o que demora)",
        "plan_costo": "Custo estimado", "plan_liviano": "leve",
        "plan_medio": "médio", "plan_pesado": "pesado",
        "plan_sin_problemas": "O motor resolve esta consulta sem varreduras completas.",
        "plan_no_disponible": "Este motor não expõe o plano de execução daqui.",
        "plan_pie": "Leitura do plano que seu motor de banco devolveu. A consulta não foi executada de novo.",
        "diagrama": "Diagrama de relações", "diagrama_tablas": "Tabelas a mostrar",
        "fr_titulo": "Atualidade dos dados",
        "fr_ayuda": "Última carga de cada tabela do esquema. Uma consulta impecável "
                    "sobre uma tabela que não é atualizada há cinco dias devolve um "
                    "número impecável e errado.",
        "fr_frecuencia": "Frequência de carga esperada",
        "fr_diaria": "Diária", "fr_semanal": "Semanal", "fr_mensual": "Mensal",
        "fr_revisar": "Verificar agora",
        "fr_corriendo": "Consultando a última carga de cada tabela…",
        "fr_tabla": "Tabela", "fr_columna": "Coluna de data",
        "fr_ultima": "Última carga", "fr_antiguedad": "Idade",
        "fr_filas": "Linhas", "fr_estado": "Estado",
        "fr_al_dia": "Em dia", "fr_atrasada": "Atrasada",
        "fr_sin_fecha": "Sem data", "fr_error": "Erro", "fr_futura": "Data futura",
        "fr_aprox": "aproximada",
        "fr_aprox_ayuda": "A coluna é de data, mas o nome não indica que seja uma marca "
                          "de carga: use como referência, não como dado firme.",
        "fr_sin_conexion": "Conecte-se a um banco para ver a atualidade das tabelas.",
        "fr_nada": "Nenhuma tabela do esquema tem coluna de data, então não há de onde "
                   "deduzir quando foi carregada.",
        "fr_nota_futura": "Há tabelas com data posterior a hoje: verifique o relógio do "
                          "servidor ou se a carga usa data projetada.",
        "diagrama_pie": "Linha contínua: chave estrangeira declarada. Linha tracejada: relação deduzida do nome "
                        "das colunas (mapa semântico) — é a que a IA usa para unir essas tabelas.",
        "diagrama_rel": "Relações encontradas", "diagrama_desde": "De",
        "diagrama_col": "Coluna", "diagrama_hacia": "Para", "diagrama_col_dest": "Coluna destino",
        "diagrama_sin_rel": "Não foram encontradas relações neste banco: nem chaves estrangeiras declaradas nem "
                            "colunas que possam ser unidas pelo nome.",
        "diagrama_sueltas": "Sem relações: {tablas}",
        "cua_titulo": "Cadernos", "cua_vacio": "Você ainda não criou cadernos. Um caderno é um relatório reutilizável: texto, perguntas e SQL com variáveis que você troca todo mês.",
        "cua_nuevo": "Novo caderno", "cua_nombre": "Nome do caderno",
        "cua_desc": "Descrição (opcional)", "cua_crear": "Criar",
        "cua_creado": "Caderno criado.", "cua_abrir": "Abrir",
        "cua_cerrar": "Fechar", "cua_exportar": "Exportar caderno (Markdown)",
        "cua_faltan": "Faltam valores para: {vars}",
        "cua_error_celda": "Erro na célula {n}",
        "cua_ayuda": "Se já fez uma consulta, o caderno começa com ela. Escreva {{mes}} ou {{filial}} no SQL para virar variável.",
    },
}

EJEMPLOS = {
    "es": ["¿Cuánto cobramos por mes en 2026?",
           "Top 10 clientes con más deuda en estado jurídico",
           "Contactabilidad por gestor (% de contactos exitosos)",
           "¿Cuántas operaciones por canal y su monto promedio?"],
    "en": ["Monthly collections in 2026?",
           "Top 10 clients with highest debt in legal status",
           "Contact rate by agent (% successful contacts)",
           "Operations per channel and average amount?"],
    "pt": ["Quanto cobramos por mês em 2026?",
           "Top 10 clientes com maior dívida em status jurídico",
           "Taxa de contato por gestor (% de contatos bem-sucedidos)",
           "Operações por canal e valor médio?"],
}

# ──────────────────────────────────────────────────────────────
# CONFIG DE PÁGINA + ESTILO
# ──────────────────────────────────────────────────────────────
def _icono_marca_png(tam=48):
    """El ícono de marca (mvsql.ico) como PNG en memoria.

    mvsql.ico trae varias resoluciones — PIL abre la más grande por
    default — y se reduce acá a un tamaño chico para meterlo inline en
    los headers HTML (page_icon se lo puede pasar directo como Image).
    """
    ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mvsql.ico")
    icono = Image.open(ruta).convert("RGBA")
    icono.thumbnail((tam, tam), Image.LANCZOS)
    return icono


_ICONO = _icono_marca_png()
_buf = io.BytesIO()
_ICONO.save(_buf, format="PNG")
# <img> inline para los headers "mv-logo": el ⚡ literal dependía del
# glifo de emoji del sistema (mismo problema que ya se había resuelto en
# la landing y en generar_og_image.py) y no era la marca del producto.
_ICONO_IMG_HTML = (
    f'<img src="data:image/png;base64,{base64.b64encode(_buf.getvalue()).decode("ascii")}" '
    'style="height:1em;vertical-align:-.15em;margin-right:.3em" alt="">'
)

st.set_page_config(page_title="MV SQL NLP", page_icon=_ICONO, layout="wide",
                   initial_sidebar_state="expanded")

st.markdown("""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;800&display=swap');
  html, body, [class*="css"] { font-family: 'Inter', system-ui, sans-serif; }
  .stApp { background: linear-gradient(180deg,#0b1220 0%,#0f172a 100%); color:#e2e8f0; }
  section[data-testid="stSidebar"] { background:#0b1220; border-right:1px solid #1e293b; }
  h1,h2,h3,h4 { color:#f1f5f9 !important; }
  .mv-logo { font-size:2rem; font-weight:800;
    background:linear-gradient(90deg,#38bdf8,#818cf8,#c084fc);
    -webkit-background-clip:text; -webkit-text-fill-color:transparent; }
  .mv-badge { display:inline-block; background:#1e293b; color:#94a3b8;
    padding:.15rem .6rem; border-radius:99px; font-size:.72rem; margin-right:.3rem;
    border:1px solid #334155; }
  .stButton>button {
    background:linear-gradient(90deg,#2563eb,#7c3aed); color:#fff; border:none;
    border-radius:10px; padding:.55rem 1.4rem; font-weight:600; }
  .stButton>button:hover { filter:brightness(1.15); }
  /* Descargas y desplegables: Streamlit los pinta con fondo blanco y el
     texto heredaba el #e2e8f0 de .stApp — gris claro sobre blanco, casi
     invisible (Excel, CSV, PDF, HTML, JSON, Guardar consulta, SP). */
  [data-testid="stDownloadButton"] button, .stDownloadButton>button,
  [data-testid="stPopover"] button, [data-testid="stPopoverButton"] {
    background:#1e293b !important; color:#e2e8f0 !important;
    border:1px solid #475569 !important; border-radius:10px; font-weight:600; }
  [data-testid="stDownloadButton"] button:hover, .stDownloadButton>button:hover,
  [data-testid="stPopover"] button:hover, [data-testid="stPopoverButton"]:hover {
    border-color:#38bdf8 !important; color:#fff !important; }
  div[data-testid="stMetricValue"] { color:#38bdf8; }
  .stTextInput input, .stSelectbox div, .stNumberInput input {
    background:#0b1220 !important; color:#e2e8f0 !important;
    border-radius:8px !important; }
  .conf-box { border:1px solid #334155; border-radius:12px; padding:.8rem 1rem;
    background:#0b1220; }
  .conf-bar-bg { background:#1e293b; border-radius:99px; height:10px; position:relative; }
  .conf-bar { background:linear-gradient(90deg,#22c55e,#38bdf8); border-radius:99px;
    height:10px; }
  .conf-interval { position:absolute; top:-3px; height:16px;
    border-left:2px solid #f8fafc55; border-right:2px solid #f8fafc55; }
</style>
""", unsafe_allow_html=True)


# ──────────────────────────────────────────────────────────────
# ESTADO
# ──────────────────────────────────────────────────────────────
ss = st.session_state
# El idioma inicial lo fija el launcher (INICIAR_MVSQL.bat pregunta una vez
# y guarda la elección): si el cliente eligió portugués, la app abre en
# portugués, no en castellano. Igual se puede cambiar desde el selector.
ss.setdefault("lang", os.environ.get("MVSQL_LANG", "es")
              if os.environ.get("MVSQL_LANG") in ("es", "en", "pt") else "es")

# ──────────────────────────────────────────────────────────────
# EULA — se pide una sola vez por PC, antes que cualquier otra cosa.
# El instalador de Windows ya lo muestra en su propia página, pero
# quien usa el zip + INICIAR_MVSQL.bat nunca pasaba por ahí.
# ──────────────────────────────────────────────────────────────
if not eula_aceptado():
    _TXT_EULA = {
        "es": ("Acuerdo de licencia (EULA)",
               "Para usar MV SQL NLP necesitás aceptar el acuerdo de licencia.",
               "Acepto los términos y condiciones", "Continuar",
               "Tenés que tildar la casilla para continuar."),
        "en": ("License agreement (EULA)",
               "To use MV SQL NLP you need to accept the license agreement.",
               "I accept the terms and conditions", "Continue",
               "You need to check the box to continue."),
        "pt": ("Contrato de licença (EULA)",
               "Para usar o MV SQL NLP você precisa aceitar o contrato de licença.",
               "Aceito os termos e condições", "Continuar",
               "Marque a caixa para continuar."),
    }
    _titulo_eula, _cuerpo_eula, _chk_eula, _btn_eula, _falta_eula = _TXT_EULA[ss.lang]
    st.markdown(f'<div class="mv-logo" style="font-size:2.6rem">{_ICONO_IMG_HTML}MV SQL NLP</div>',
                unsafe_allow_html=True)
    st.title(_titulo_eula)
    st.write(_cuerpo_eula)
    st.text_area("EULA", texto_eula(ss.lang), height=280, disabled=True,
                 label_visibility="collapsed")
    _ok_eula = st.checkbox(_chk_eula, key="chk_eula_aceptar")
    if st.button(_btn_eula, key="btn_eula_continuar"):
        if _ok_eula:
            registrar_aceptacion()
            st.rerun()
        else:
            st.warning(_falta_eula)
    st.stop()

# ──────────────────────────────────────────────────────────────
# TRIAL / LICENCIA — se chequea antes de armar el resto de la app
# ──────────────────────────────────────────────────────────────
@st.cache_resource(show_spinner=False)
def _renovar_una_vez():
    """Renueva la licencia al arrancar, si está por vencer y se sigue pagando.

    Cacheado a propósito: este bloque corre en CADA rerun de Streamlit
    (o sea, en cada clic), y sin la caché saldría a la red cada vez.
    cache_resource lo deja en una sola llamada por proceso, que es lo
    que corresponde para algo que se decide al abrir la app.

    Va antes de verificar_acceso() porque el que paga todos los meses no
    tiene que ver ni una vez el cartel de "comprá tu licencia".
    """
    return renovar_si_corresponde()


_renovar_una_vez()

_acceso = verificar_acceso()
if not _acceso["permitido"]:
    _TXT_VENCIDO = {
        "es": ("⏳ Tu prueba gratuita terminó",
               f"Probaste MV SQL NLP durante {TRIAL_DIAS} días. Para seguir usándolo, "
               "comprá tu licencia — planes desde MercadoPago o tarjeta internacional, "
               "activación inmediata.",
               "Comprar licencia en mvsqlnlp.com"),
        "en": ("⏳ Your free trial has ended",
               f"You tried MV SQL NLP for {TRIAL_DIAS} days. To keep using it, buy your "
               "license — plans payable via MercadoPago or an international card, "
               "instant activation.",
               "Buy a license at mvsqlnlp.com"),
        "pt": ("⏳ Seu teste grátis terminou",
               f"Você testou o MV SQL NLP por {TRIAL_DIAS} dias. Para continuar usando, "
               "compre sua licença — planos via MercadoPago ou cartão internacional, "
               "ativação imediata.",
               "Comprar licença em mvsqlnlp.com"),
    }
    _titulo_venc, _cuerpo_venc, _cta_venc = _TXT_VENCIDO[ss.lang]
    st.markdown(f'<div class="mv-logo" style="font-size:2.6rem">{_ICONO_IMG_HTML}MV SQL NLP</div>',
                unsafe_allow_html=True)
    st.title(_titulo_venc)
    st.write(_cuerpo_venc)
    st.link_button(_cta_venc, "https://mvsqlnlp.com/#precios")
    st.stop()
elif _acceso["dias_restantes"] is not None and _acceso["dias_restantes"] <= 2:
    _TXT_AVISO = {
        "es": f"⏳ Tu prueba gratuita termina en {_acceso['dias_restantes']} día(s) — "
              "comprá tu licencia en mvsqlnlp.com para no perder acceso.",
        "en": f"⏳ Your free trial ends in {_acceso['dias_restantes']} day(s) — buy your "
              "license at mvsqlnlp.com to keep access.",
        "pt": f"⏳ Seu teste grátis termina em {_acceso['dias_restantes']} dia(s) — compre "
              "sua licença em mvsqlnlp.com para não perder o acesso.",
    }
    st.warning(_TXT_AVISO[ss.lang])

ss.setdefault("motor", None)          # MotorMVSQL de la fuente activa: lo escribe SOLO fuente.py
ss.setdefault("historial", [])
ss.setdefault("pregunta_precargada", "")
ss.setdefault("resultado", None)
ss.setdefault("usuario", None)
ss.setdefault("cuaderno_activo", None)
ss.setdefault("cuaderno_valores", {})        # usuario del equipo, si hay control de acceso


# ──────────────────────────────────────────────────────────────
# FORMATO DE NÚMEROS (decimales, miles, %, moneda) — elegido por el usuario
# ──────────────────────────────────────────────────────────────
MONEDAS = ["", "$U", "US$", "AR$", "R$", "€", "MX$", "CL$", "S/", "£"]
MONEDA_NOMBRE = {
    "$U": "pesos uruguayos (UYU)", "US$": "dólares (USD)",
    "AR$": "pesos argentinos (ARS)", "R$": "reales (BRL)", "€": "euros (EUR)",
    "MX$": "pesos mexicanos (MXN)", "CL$": "pesos chilenos (CLP)",
    "S/": "soles (PEN)", "£": "libras (GBP)",
}
_KEYS_MONEDA = ("monto", "importe", "deuda", "saldo", "total", "precio", "pago",
                "capital", "interes", "facturado", "facturacion", "cobrado",
                "venta", "amount", "revenue", "cost", "price", "value", "valor")
_KEYS_PCT = ("%", "pct", "porcentaje", "porcentagem", "percent", "tasa", "taxa",
             "rate", "contactabilidad", "ratio")


def _prefs():
    return dict(dec=int(ss.get("fmt_dec", 2)), miles=bool(ss.get("fmt_miles", True)),
                estilo=ss.get("fmt_estilo", "1.234,56"),
                pct_dec=int(ss.get("fmt_pct_dec", 1)),
                moneda=ss.get("fmt_moneda", ""),
                moneda_todas=bool(ss.get("fmt_moneda_todas", False)))


def fmt_numero(v, dec=None, pct=False, moneda=False, p=None):
    """Formatea un número según las preferencias del usuario."""
    p = p or _prefs()
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return ""
    dec = p["pct_dec"] if pct else (p["dec"] if dec is None else dec)
    try:
        s = f"{float(v):,.{dec}f}" if p["miles"] else f"{float(v):.{dec}f}"
    except (TypeError, ValueError):
        return str(v)
    if p["estilo"] == "1.234,56":
        s = s.replace(",", "\x00").replace(".", ",").replace("\x00", ".")
    if pct:
        s += " %"
    if moneda and p["moneda"]:
        s = f"{p['moneda']} {s}"
    return s


def _tipo_columna(nombre, p):
    """'pct' / 'moneda' / 'num' según el nombre de la columna y las prefs."""
    n = str(nombre).lower()
    if any(k in n for k in _KEYS_PCT):
        return "pct"
    if p["moneda"] and (p["moneda_todas"] or any(k in n for k in _KEYS_MONEDA)):
        return "moneda"
    return "num"


def estilizar_df(df):
    """Devuelve un Styler con los números formateados para mostrar en tabla."""
    p = _prefs()
    fmts = {}
    for c in df.select_dtypes(include="number").columns:
        tipo = _tipo_columna(c, p)
        es_int = pd.api.types.is_integer_dtype(df[c])
        dec = 0 if (es_int and tipo == "num") else None
        fmts[c] = (lambda v, tipo=tipo, dec=dec, p=p:
                   fmt_numero(v, dec=dec, pct=(tipo == "pct"),
                              moneda=(tipo == "moneda"), p=p))
    try:
        return df.style.format(fmts)
    except Exception:
        return df


def contexto_formato():
    """Preferencias de formato que se pasan a la IA junto con la pregunta."""
    p = _prefs()
    partes = [f"redondear a {p['dec']} decimales"]
    if p["moneda"]:
        partes.append(f"los montos son en {MONEDA_NOMBRE.get(p['moneda'], p['moneda'])} "
                      f"— mencionar la moneda en el análisis")
    return "; ".join(partes)


# ──────────────────────────────────────────────────────────────
# GRÁFICOS — ejes con etiqueta, valores formateados sin solaparse,
# tipo acorde a los datos y elegible por el usuario
# ──────────────────────────────────────────────────────────────
PALETA = ["#38bdf8", "#818cf8", "#c084fc", "#f472b6", "#34d399",
          "#fbbf24", "#f87171", "#22d3ee"]


def _titulo_eje(col):
    return str(col).replace("_", " ").strip().capitalize()


def _cols_de(df):
    nums = df.select_dtypes(include="number").columns.tolist()
    fechas = [c for c in df.columns
              if pd.api.types.is_datetime64_any_dtype(df[c])
              or any(k in str(c).lower() for k in
                     ("fecha", "mes", "periodo", "dia", "anio", "año", "date",
                      "month", "data", "semana", "week"))]
    cats = [c for c in df.columns if c not in nums and c not in fechas]
    return nums, cats, fechas


def _aplicar_tema(fig, p, x=None, y=None, y_es_moneda=False, y_es_pct=False):
    dec = p["pct_dec"] if y_es_pct else p["dec"]
    fig.update_layout(
        plot_bgcolor="#0f172a", paper_bgcolor="#0f172a", font_color="#e2e8f0",
        font_family="Inter, system-ui, sans-serif",
        separators=",." if p["estilo"] == "1.234,56" else ".,",
        # margen generoso arriba/derecha: las etiquetas de valores usan
        # cliponaxis=False y sin esto se cortan contra el borde del lienzo
        margin=dict(t=56, r=70, b=52, l=64),
        hoverlabel=dict(bgcolor="#1e293b", font_color="#e2e8f0"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        legend_title_text="",
        uniformtext_minsize=9, uniformtext_mode="hide",
        xaxis_title=_titulo_eje(x) if x else None,
        yaxis_title=_titulo_eje(y) if y else None,
    )
    tickfmt = f",.{dec}f" if p["miles"] else f".{dec}f"
    fig.update_yaxes(gridcolor="#1e293b", zerolinecolor="#334155",
                     tickformat=tickfmt, automargin=True,
                     tickprefix=f"{p['moneda']} " if (y_es_moneda and p["moneda"]) else None,
                     ticksuffix=" %" if y_es_pct else None)
    fig.update_xaxes(gridcolor="#1e293b", automargin=True)
    return fig


#: Arriba de esto no se dibuja: Plotly manda cada punto al navegador como
#: JSON y con decenas de miles la pestaña se congela. El número se queda,
#: lo que cambia es que ahora se DICE — antes `graficar` devolvía `None` y
#: el gráfico simplemente no aparecía, sin una línea que lo explicara: con
#: un resultado grande el usuario veía la tabla y un hueco.
MAX_FILAS_GRAFICO = 3000


def motivo_sin_grafico(df) -> str:
    """Por qué no hay gráfico, en una línea, o vacío si sí lo hay."""
    if df is None or getattr(df, "empty", True):
        return ""
    if len(df) > MAX_FILAS_GRAFICO:
        return (f"Sin gráfico: el resultado trae {len(df):,} filas y el tope "
                f"para dibujar son {MAX_FILAS_GRAFICO:,} (arriba de eso el "
                f"navegador se traba). La tabla y el análisis sí usan todas "
                f"las filas. Agrupá o filtrá en la consulta para verlo.")
    return ""


def graficar(df, tipo="auto", x=None, y=None):
    """Genera el gráfico. tipo: auto/barras/barras_h/linea/area/torta/dispersion/histo."""
    if df.empty or len(df) > MAX_FILAS_GRAFICO:
        return None
    p = _prefs()
    nums, cats, fechas = _cols_de(df)
    dfx = df.copy()

    def _misma_escala(cols):
        """Series con magnitudes MUY distintas en un mismo eje se aplastan:
        conservar solo las comparables con la primera."""
        if len(cols) <= 1:
            return cols
        base = abs(dfx[cols[0]].abs().max()) or 1
        return [c for c in cols
                if base / 50 <= (abs(dfx[c].abs().max()) or 1) <= base * 50]

    # elección automática de tipo y ejes
    if tipo == "auto":
        if fechas and nums:
            tipo, x, y = "linea", fechas[0], _misma_escala(nums[:4])
        elif cats and nums and len(dfx) <= 60:
            # nombres largos o muchas categorías → horizontal (no se solapan)
            etiquetas = dfx[cats[0]].astype(str)
            tipo = ("barras_h" if (etiquetas.str.len().max() > 12 or len(dfx) > 12)
                    else "barras")
            x, y = cats[0], _misma_escala(nums[:2])
        elif len(nums) >= 2:
            tipo, x, y = "dispersion", nums[0], [nums[1]]
        elif cats and dfx[cats[0]].nunique() <= 10:
            tipo, x, y = "torta", cats[0], None
        elif len(nums) == 1:
            tipo, x, y = "histo", nums[0], None
        else:
            return None
    if isinstance(y, str):
        y = [y]
    y = [c for c in (y or []) if c in dfx.columns] or (nums[:1] if nums else None)

    y0 = y[0] if y else None
    tipo_y = _tipo_columna(y0, p) if y0 else "num"
    es_moneda, es_pct = tipo_y == "moneda", tipo_y == "pct"
    dec = p["pct_dec"] if es_pct else p["dec"]
    vfmt = (f",.{dec}f" if p["miles"] else f".{dec}f")
    pref = f"{p['moneda']} " if (es_moneda and p["moneda"]) else ""
    suf = " %" if es_pct else ""

    try:
        if tipo == "linea" or tipo == "area":
            if not (x and y):
                return None
            dfx = dfx.sort_values(x)
            fn = px.area if tipo == "area" else px.line
            fig = fn(dfx, x=x, y=y, markers=True, color_discrete_sequence=PALETA)
            if len(dfx) <= 15 and len(y) == 1:      # etiquetas solo si no se amontonan
                fig.update_traces(texttemplate="%{y:" + vfmt + "}",
                                  textposition="top center", cliponaxis=False,
                                  mode="lines+markers+text")
            fig = _aplicar_tema(fig, p, x, y0 if len(y) == 1 else None, es_moneda, es_pct)
            fig.update_layout(showlegend=len(y) > 1)

        elif tipo in ("barras", "barras_h"):
            if not (x and y):
                return None
            dfx = dfx.sort_values(y0, ascending=(tipo == "barras_h"))
            if tipo == "barras_h":
                fig = px.bar(dfx, y=x, x=y, orientation="h", barmode="group",
                             color_discrete_sequence=PALETA)
                if len(dfx) <= 30:
                    fig.update_traces(texttemplate="%{x:" + vfmt + "}",
                                      textposition="outside", cliponaxis=False)
                fig = _aplicar_tema(fig, p, y0 if len(y) == 1 else None, x)
                tickfmt = f",.{dec}f" if p["miles"] else f".{dec}f"
                fig.update_xaxes(tickformat=tickfmt, tickprefix=pref or None,
                                 ticksuffix=suf or None)
                fig.update_yaxes(tickformat=None, tickprefix=None, ticksuffix=None,
                                 automargin=True)
                fig.update_layout(height=max(360, 32 * len(dfx) + 120),
                                  yaxis_title=_titulo_eje(x),
                                  xaxis_title=_titulo_eje(y0) if len(y) == 1 else None)
            else:
                fig = px.bar(dfx, x=x, y=y, barmode="group",
                             color_discrete_sequence=PALETA)
                if len(dfx) <= 30:
                    fig.update_traces(texttemplate="%{y:" + vfmt + "}",
                                      textposition="outside", cliponaxis=False)
                fig = _aplicar_tema(fig, p, x, y0 if len(y) == 1 else None,
                                    es_moneda, es_pct)
                fig.update_layout(showlegend=len(y) > 1)
                if dfx[x].astype(str).str.len().max() > 8 or len(dfx) > 8:
                    fig.update_xaxes(tickangle=-30)   # que no se pisen las etiquetas

        elif tipo == "dispersion":
            if not (x and y):
                return None
            fig = px.scatter(dfx, x=x, y=y0, color=cats[0] if cats else None,
                             color_discrete_sequence=PALETA)
            fig = _aplicar_tema(fig, p, x, y0, es_moneda, es_pct)

        elif tipo == "torta":
            col = x or (cats[0] if cats else None)
            if col is None:
                return None
            if y and y0 in nums:
                vc = dfx.groupby(col, as_index=False)[y0].sum().nlargest(12, y0)
                names, values = col, y0
            else:
                vc = dfx[col].value_counts().reset_index().head(12)
                vc.columns = [col, "n"]
                names, values = col, "n"
            fig = px.pie(vc, names=names, values=values, hole=0.35,
                         color_discrete_sequence=PALETA)
            fig.update_traces(textinfo="label+percent",
                              texttemplate="%{label}<br>%{percent:.1%}")
            fig = _aplicar_tema(fig, p)

        elif tipo == "histo":
            col = x or (nums[0] if nums else None)
            if col is None:
                return None
            fig = px.histogram(dfx, x=col, color_discrete_sequence=PALETA)
            fig = _aplicar_tema(fig, p, col, None)
            fig.update_layout(yaxis_title="Frecuencia")

        else:
            return None

        # hover con el formato elegido
        if tipo not in ("torta", "histo"):
            fig.update_traces(hovertemplate=None)
        return fig
    except Exception:
        return None


# ──────────────────────────────────────────────────────────────
# EXPLORAR (EDA) — correlación entre variables e influencia de unas
# sobre otras (Random Forest), sobre el resultado o una tabla completa
# ──────────────────────────────────────────────────────────────
def _sin_ids(df_e):
    """Columnas *_id / id no aportan al análisis y dominan los rankings."""
    fuera = [c for c in df_e.columns
             if str(c).lower() == "id" or str(c).lower().endswith("_id")]
    return df_e.drop(columns=fuera) if fuera else df_e


def eda_correlacion(df_e):
    """Mapa de calor de correlaciones entre las columnas numéricas."""
    nums = _sin_ids(df_e).select_dtypes(include="number")
    nums = nums.loc[:, nums.nunique() > 1]
    if nums.shape[1] < 2:
        return None
    corr = nums.corr(numeric_only=True).round(2)
    fig = px.imshow(corr, text_auto=True, color_continuous_scale="RdBu_r",
                    zmin=-1, zmax=1, aspect="auto")
    fig.update_layout(plot_bgcolor="#0f172a", paper_bgcolor="#0f172a",
                      font_color="#e2e8f0", margin=dict(t=30, r=30, b=30, l=30),
                      coloraxis_colorbar=dict(title=""))
    fig.update_xaxes(tickangle=-30)
    return fig


def eda_influencia(df_e, objetivo, t):
    """Qué variables influyen sobre `objetivo` y en qué dirección.

    Con `shap` instalado usa valores SHAP sobre un Random Forest (magnitud
    + dirección del efecto); si no está, cae a la importancia del bosque
    (solo magnitud). Devuelve (figura, usa_shap).
    """
    import numpy as np
    from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor

    d = _sin_ids(df_e).dropna(subset=[objetivo])
    if len(d) < 20:
        return None, False
    y = d[objetivo]
    X = d.drop(columns=[objetivo])
    Xe = pd.DataFrame(index=d.index)
    for c in X.columns:
        col = X[c]
        if pd.api.types.is_numeric_dtype(col):
            Xe[c] = col.fillna(col.median())
        elif pd.api.types.is_datetime64_any_dtype(col):
            Xe[c] = col.astype("int64")
        elif col.nunique() <= 50:
            Xe[c] = pd.factorize(col.astype(str))[0]
    if Xe.shape[1] < 1:
        return None, False
    es_regresion = pd.api.types.is_numeric_dtype(y) and y.nunique() > 10
    if es_regresion:
        modelo = RandomForestRegressor(n_estimators=60, max_depth=8,
                                       random_state=0, n_jobs=-1)
        y_fit = y.astype(float)
    else:
        modelo = RandomForestClassifier(n_estimators=60, max_depth=8,
                                        random_state=0, n_jobs=-1)
        y_fit = pd.factorize(y.astype(str))[0]
    try:
        modelo.fit(Xe, y_fit)
    except Exception:
        return None, False

    # ── SHAP: magnitud + dirección del efecto ──
    usa_shap = False
    try:
        import shap

        Xs = Xe.sample(min(len(Xe), 1500), random_state=0)
        sv = shap.TreeExplainer(modelo).shap_values(Xs)
        if isinstance(sv, list):          # clasificador (versiones viejas)
            sv = sv[-1]
        if getattr(sv, "ndim", 2) == 3:   # clasificador (versiones nuevas)
            sv = sv[:, :, -1]
        mag = np.abs(sv).mean(axis=0)
        if mag.sum() <= 0:
            raise ValueError("SHAP sin señal")
        pesos = pd.Series(mag / mag.sum(), index=Xe.columns)
        direcciones = {}
        for j, c in enumerate(Xe.columns):
            with np.errstate(invalid="ignore"):
                r = np.corrcoef(Xs[c], sv[:, j])[0, 1]
            direcciones[c] = 0.0 if pd.isna(r) else r
        usa_shap = True
    except Exception:
        pesos = pd.Series(modelo.feature_importances_, index=Xe.columns)
        direcciones = {c: 0.0 for c in Xe.columns}

    pesos = pesos.sort_values().tail(12)
    colores, textos = [], []
    for c, v in pesos.items():
        if usa_shap and direcciones[c] < -0.05:
            colores.append("#f87171")             # al subir la variable, BAJA
            textos.append(f"{v:.0%} ▼")
        elif usa_shap and direcciones[c] > 0.05:
            colores.append("#34d399")             # al subir la variable, SUBE
            textos.append(f"{v:.0%} ▲")
        else:
            colores.append("#38bdf8")
            textos.append(f"{v:.0%}")
    fig = px.bar(x=pesos.values, y=[_titulo_eje(c) for c in pesos.index],
                 orientation="h")
    fig.update_traces(marker_color=colores, text=textos,
                      textposition="outside", cliponaxis=False)
    fig.update_layout(plot_bgcolor="#0f172a", paper_bgcolor="#0f172a",
                      font_color="#e2e8f0", margin=dict(t=30, r=60, b=40, l=30),
                      xaxis_title=None, yaxis_title=None, showlegend=False,
                      height=max(300, 34 * len(pesos) + 90))
    fig.update_xaxes(tickformat=".0%", gridcolor="#1e293b")
    return fig, usa_shap


# ──────────────────────────────────────────────────────────────
# MODO ARCHIVO — CSV/Excel/Parquet/JSON a base consultable, con caché
# (la primera carga convierte; las siguientes son instantáneas)
# ──────────────────────────────────────────────────────────────
@st.cache_data(show_spinner=False)
def archivo_a_sqlite(nombre, contenido: bytes) -> str:
    import hashlib
    import io
    import re as _re
    import sqlite3
    import tempfile

    h = hashlib.sha1(contenido).hexdigest()[:12]
    ruta = os.path.join(tempfile.gettempdir(), f"mvsql_archivo_{h}.db")
    if os.path.exists(ruta):
        return ruta          # ya convertido en una sesión anterior

    ext = nombre.lower().rsplit(".", 1)[-1]
    buf = io.BytesIO(contenido)
    if ext == "csv":
        try:
            tablas = {"datos": pd.read_csv(io.BytesIO(contenido), engine="pyarrow")}
        except Exception:      # pyarrow no instalado o CSV raro → autodetectar separador
            tablas = {"datos": pd.read_csv(buf, sep=None, engine="python")}
    elif ext in ("xlsx", "xls"):
        hojas = pd.read_excel(buf, sheet_name=None)
        tablas = {(_re.sub(r"\W+", "_", str(k)).strip("_").lower() or f"hoja{i}"): v
                  for i, (k, v) in enumerate(hojas.items(), 1)}
    elif ext == "parquet":
        tablas = {"datos": pd.read_parquet(buf)}
    else:                      # json
        tablas = {"datos": pd.read_json(buf)}

    tmp = ruta + ".tmp"
    con = sqlite3.connect(tmp)
    try:
        for tabla, df_t in tablas.items():
            df_t.columns = [_re.sub(r"\W+", "_", str(c)).strip("_") or f"col{i}"
                            for i, c in enumerate(df_t.columns)]
            df_t.to_sql(tabla, con, index=False, if_exists="replace")
        con.commit()
    finally:
        con.close()
    os.replace(tmp, ruta)
    return ruta


def barra_confianza(conf, t):
    p, (lo, hi) = conf["puntaje"], conf["intervalo"]
    comp = conf["componentes"]
    # Sin JOIN en el SQL no hay nada que verificar contra el mapa: no se muestra.
    _joins = f" · {t['conf_joins']} {comp['joins']}" if comp.get("joins") is not None else ""
    st.markdown(f"""
<div class="conf-box">
  <b>{t['confianza']}: {p}% &nbsp;<span style="color:#94a3b8">(±{conf['margen']} → {t['conf_intervalo']} {lo}–{hi}%)</span></b>
  <div class="conf-bar-bg" style="margin-top:.5rem">
    <div class="conf-bar" style="width:{p}%"></div>
    <div class="conf-interval" style="left:{lo}%; width:{hi - lo}%"></div>
  </div>
  <div style="color:#94a3b8; font-size:.75rem; margin-top:.4rem">
    {t['conf_modelo']} {comp['modelo']} · RAG {comp['rag']} · {t['conf_validacion']} {comp['validacion']} · {t['conf_ejecucion']} {comp.get('ejecucion', '—')}{_joins}
  </div>
</div>""", unsafe_allow_html=True)


# ──────────────────────────────────────────────────────────────
# Pestaña Control (motor en control_resultado.py)
# ──────────────────────────────────────────────────────────────
def _control_texto(v, dec=None):
    """Una celda del perfil como texto: la columna Mínimo mezcla números,
    fechas y textos, y una columna con tipos mezclados no se dibuja.
    `dec=0` para los conteos: «18.410», no «18.410,00»."""
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return "—"
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, (int, float)):
        return fmt_numero(v, dec=dec)
    return str(v)


def _control_perfil(df, r):
    """Perfil del resultado, calculado UNA vez por resultado.

    Streamlit ejecuta todas las pestañas en cada interacción: sin esto,
    un resultado de un millón de filas recalculaba nulos y distintos de
    cada columna cada vez que se tocaba cualquier cosa de la pantalla.
    """
    # Identidad propia del resultado: id(r) se reusa cuando Python libera el
    # dict anterior, y re-ejecutar la misma consulta mostraba el perfil viejo.
    if "_control_id" not in r:
        r["_control_id"] = uuid.uuid4().hex
    clave = r["_control_id"]
    guardado = st.session_state.get("control_perfil")
    if guardado and guardado[0] == clave:
        return guardado[1], guardado[2]
    perfil = control_resultado.perfil_columnas(df)
    dup = control_resultado.filas_duplicadas(df)
    st.session_state["control_perfil"] = (clave, perfil, dup)
    return perfil, dup


def _control_joins_df(joins, t):
    filas = []
    for j in joins:
        on = " AND ".join(f"{j['base']}.{a} = {j['unida']}.{b}"
                          for a, b in zip(j["col_base"], j["col_unida"])) or "…"
        texto = t["ctl_mot_" + j["motivo"]].format(
            base=j["base"], unida=j["unida"], n=fmt_numero(j["huerfanas"] or 0, dec=0),
            error=j.get("error") or "")
        filas.append({
            t["ctl_j_join"]: f"{j['tipo']} JOIN {j['unida']} ON {on}",
            t["ctl_j_relacion"]: j["relacion"] or "—",
            t["ctl_j_rep_base"]: _control_texto(j["repetidas_base"], dec=0),
            t["ctl_j_rep_unida"]: _control_texto(j["repetidas_unida"], dec=0),
            t["ctl_j_huerfanas"]: _control_texto(j["huerfanas"], dec=0),
            t["ctl_j_estado"]: t["ctl_est_" + j["estado"]],
            t["ctl_j_diagnostico"]: texto,
        })
    return pd.DataFrame(filas)


def pestana_control(df, r, t, motor, perm):
    """La pestaña Control, blindada: corre ANTES que Explorar, Exportar y
    Auditoría, así que una excepción acá se llevaba puestas esas pestañas."""
    try:
        _pestana_control(df, r, t, motor, perm)
    except Exception as e:                   # noqa: BLE001 — se muestra, no se oculta
        st.error(t["ctl_fallo"].format(error=f"{type(e).__name__}: {e}"))


def _pestana_control(df, r, t, motor, perm):
    """¿El número es confiable? Perfil de columnas + joins contra la base."""
    st.caption(t["ctl_intro"])
    perfil, dup = _control_perfil(df, r)
    sql_r = r.get("sql_ejecutado") or r.get("sql") or ""
    joins_sql = control_resultado.joins_del_sql(sql_r)
    if "_control_id" not in r:
        r["_control_id"] = uuid.uuid4().hex
    guardado = st.session_state.get("control_joins")
    joins = guardado[1] if guardado and guardado[0] == r["_control_id"] else None

    estado = control_resultado.semaforo(perfil, dup, joins)
    {"ok": st.success, "revisar": st.warning, "error": st.error}[estado](t["ctl_" + estado])

    con_alertas = sum(1 for f in perfil if f["alertas"])
    c1, c2, c3 = st.columns(3)
    c1.metric(t["columnas"], len(perfil))
    c2.metric(t["ctl_con_alertas"], con_alertas)
    c3.metric(t["ctl_duplicadas"], fmt_numero(dup, dec=0))
    if dup:
        st.warning(t["ctl_dup_aviso"].format(n=fmt_numero(dup, dec=0)))

    st.markdown(f"###### {t['ctl_perfil']}")
    etiquetas = {k: t["ctl_col_" + k] for k in (
        "columna", "tipo", "filas", "nulos", "pct_nulos", "distintos", "minimo",
        "maximo", "suma", "negativos", "frecuente", "alertas")}
    textos_alerta = {a: t["ctl_al_" + a] for a in control_resultado.SEVERIDAD}
    tabla = control_resultado.a_dataframe(perfil, etiquetas, textos_alerta)
    exportable = tabla.copy()
    tabla[etiquetas["tipo"]] = tabla[etiquetas["tipo"]].map(lambda x: t["ctl_tipo_" + x])
    decimales = {"filas": 0, "nulos": 0, "distintos": 0, "negativos": 0, "pct_nulos": 1}
    for k in ("filas", "nulos", "pct_nulos", "distintos", "minimo", "maximo", "suma",
              "negativos", "frecuente"):
        tabla[etiquetas[k]] = tabla[etiquetas[k]].map(
            lambda v, d=decimales.get(k): _control_texto(v, dec=d))
    st.dataframe(tabla, use_container_width=True, hide_index=True)

    st.markdown(f"###### {t['ctl_joins']}")
    if not joins_sql:
        st.info(t["ctl_sin_joins"])
    elif motor is None:
        st.info(t["ctl_sin_base"])
    else:
        st.caption(t["ctl_joins_ayuda"])
        if st.button(t["ctl_verificar"], key="btn_control_joins"):
            ok, prohibidas = equipo.puede_consultar_sql(
                sql_r, perm, *equipo.conexion_de(motor))
            quien = dict(usuario=perm.get("nombre_usuario") or "(sin usuario)",
                         rol=perm.get("rol", ""), pregunta="[control] joins", sql=sql_r)
            if not ok:
                # El texto dice «el intento quedó registrado»: que sea verdad.
                auditoria.registrar(**quien, tablas=prohibidas, resultado="rechazado",
                                    detalle="sin permiso sobre: " + ", ".join(prohibidas))
                st.error(t["sin_permiso"].format(tablas=", ".join(prohibidas)))
            else:
                with st.spinner("…"):
                    joins = control_resultado.verificar_joins(motor.cx, sql_r, motor.catalogo)
                st.session_state["control_joins"] = (r["_control_id"], joins)
                fallidos = [j for j in joins if j["motivo"] == "error_motor"]
                auditoria.registrar(
                    **quien,
                    tablas=sorted({j["base"] for j in joins if j["base"]}
                                  | {j["unida"] for j in joins if j["unida"]}),
                    resultado="error" if fallidos else "ok",
                    detalle=(fallidos[0]["error"] if fallidos
                             else control_resultado.semaforo([], 0, joins)))
                st.rerun()
        if joins is not None:
            st.dataframe(_control_joins_df(joins, t), use_container_width=True,
                         hide_index=True)
            n_nv = sum(1 for j in joins if j["estado"] == "no_verificable")
            if n_nv:
                st.info(t["ctl_no_verificables"].format(n=n_nv))
            exportable = pd.concat(
                [exportable, _control_joins_df(joins, t)], ignore_index=True)
    st.download_button(t["ctl_descargar"], exportable.to_csv(index=False).encode("utf-8-sig"),
                       "mvsql_control.csv", "text/csv", key="dl_control")


def aviso_recorte(recorte, t):
    """Aviso de recorte por tope de rol, o "" si se trajo todo.

    `recorte` es lo que deja `ConexionBD.ejecutar` en `ultimo_recorte`. Sin
    tope (dueño/admin) nunca hay recorte. Con tope, si cortó, se dice con el
    total real — un número parcial con cara de total es peor que ninguno.
    """
    if not recorte or not recorte.get("recortado"):
        return ""
    n = fmt_numero(recorte.get("filas") or recorte.get("tope") or 0, dec=0)
    total = recorte.get("total")
    if total:
        return t["tope_recorte"].format(n=n, total=fmt_numero(total, dec=0))
    return t["tope_recorte_sin_total"].format(n=n)


def nombre_rol(clave, t):
    """Nombre del rol en el idioma de la pantalla.

    equipo.ROLES guarda el nombre en castellano porque ahí es lógica de
    permisos, no texto de interfaz. Con la app en inglés o portugués el
    rol se leía igual en castellano en medio de todo lo demás traducido.
    Si apareciera un rol nuevo sin traducir, cae al de equipo.ROLES: es
    preferible una palabra en castellano a una pantalla rota.
    """
    return t.get(f"rol_{clave}", equipo.ROLES.get(clave, {}).get("nombre", clave))


def descripcion_rol(clave, t):
    """Descripción del rol en el idioma de la pantalla (ver nombre_rol)."""
    return t.get(f"rold_{clave}",
                 equipo.ROLES.get(clave, {}).get("descripcion", ""))


# ──────────────────────────────────────────────────────────────
# SIDEBAR — idioma, IA, base de datos
# ──────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(f'<div class="mv-logo">{_ICONO_IMG_HTML}MV SQL NLP</div>',
                unsafe_allow_html=True)

    # El selector de idioma necesita su propia etiqueta traducida, así que
    # `t` tiene que existir ANTES de dibujarlo. Se asigna dos veces a
    # propósito: acá con el idioma vigente al entrar, y de nuevo abajo por
    # si el usuario acaba de cambiarlo en este mismo rerun.
    t = T[ss.lang]
    ss.lang = st.selectbox(t["idioma"], ["es", "en", "pt"],
                           index=["es", "en", "pt"].index(ss.lang),
                           format_func=lambda x: {"es": "Español", "en": "English",
                                                  "pt": "Português"}[x])
    t = T[ss.lang]

    # ── Control de acceso del equipo (si está configurado) ──
    _cfg_equipo = equipo.cargar()
    if _cfg_equipo["activo"] and ss.usuario is None:
        st.divider()
        st.subheader(f"{t['login_titulo']}")
        _nombres = [u["nombre"] for u in _cfg_equipo["usuarios"]]
        _quien = st.selectbox(t["login_usuario"], _nombres, key="login_nombre")
        _pin = st.text_input(t["login_pin"], type="password", key="login_pin")
        if st.button(t["login_entrar"], use_container_width=True, type="primary"):
            _u = equipo.autenticar(_quien, _pin)
            if _u:
                ss.usuario = _u
                auditoria.registrar(usuario=_u["nombre"], rol=_u["rol"],
                                    pregunta="(inicio de sesión)", resultado="ok")
                st.rerun()
            else:
                auditoria.registrar(usuario=_quien, pregunta="(inicio de sesión)",
                                    resultado="rechazado", detalle="PIN incorrecto")
                _seg = equipo.espera_pin(_quien)
                st.error(t["login_espera"].format(seg=_seg) if _seg else t["login_error"])
        st.caption(t["login_ayuda"])
        st.stop()

    PERM = equipo.permisos(ss.usuario)
    # Rol de equipo (PERM) y plan de licencia son dos restricciones
    # independientes: un admin del equipo con licencia Personal sigue sin
    # poder generar stored procedures ni usar el optimizador — eso es lo
    # que compra Profesional, no un rol.
    PLAN_OK = funciones_avanzadas_habilitadas()
    if ss.usuario:
        st.divider()
        c_u1, c_u2 = st.columns([3, 1])
        c_u1.markdown(f"**{ss.usuario['nombre']}** · {nombre_rol(ss.usuario['rol'], t)}")
        if c_u2.button(t["login_salir"], key="btn_salir"):
            ss.usuario = None
            # La fuente se suelta entera (y con ella lo derivado): el que
            # entra después arranca en la demo, recortada a SU rol.
            fuente.olvidar(ss)
            st.rerun()

    with st.expander(f"{t['fmt_titulo']}"):
        c1, c2 = st.columns(2)
        c1.number_input(t["fmt_dec"], 0, 6, 2, key="fmt_dec")
        c2.number_input(t["fmt_pct_dec"], 0, 4, 1, key="fmt_pct_dec")
        st.checkbox(t["fmt_miles"], value=True, key="fmt_miles")
        st.radio(t["fmt_estilo"], ["1.234,56", "1,234.56"], horizontal=True,
                 key="fmt_estilo")
        st.selectbox(t["fmt_moneda"], MONEDAS, key="fmt_moneda",
                     format_func=lambda m: t["fmt_sin_moneda"] if m == "" else
                     f"{m} — {MONEDA_NOMBRE.get(m, '')}")
        if ss.get("fmt_moneda"):
            st.checkbox(t["fmt_moneda_todas"], key="fmt_moneda_todas")
        st.caption(t["fmt_hint"])

    st.divider()
    st.subheader(f"{t['ia']}")
    # Los paquetes de créditos YA NO SE VENDEN: el modelo es que cada
    # cliente ponga su propia API key del proveedor que prefiera (Claude,
    # GPT, Gemini, Copilot...), así el costo de IA es suyo y el nuestro 0.
    #
    # El proveedor igual NO se borra: quien compró un paquete antes sigue
    # teniendo créditos, y sacarlo de la lista le rompería el producto que
    # pagó. Se muestra solo si hay licencia de créditos — el que la tiene
    # lo encuentra, y el que no, no ve una opción que ya no puede comprar.
    _lic_creditos = cargar_licencia_creditos()
    prov_keys = [k for k in PROVEEDORES if k != "mvsql_creditos" or _lic_creditos]
    proveedor = st.selectbox(
        t["ia"], prov_keys, label_visibility="collapsed",
        index=prov_keys.index("mvsql_creditos" if _lic_creditos else "anthropic"),
        format_func=lambda k: PROVEEDORES[k]["nombre"])
    info_prov = PROVEEDORES[proveedor]
    modelo, base_url, api_key = "", None, ""

    if proveedor == "mvsql_creditos":
        licencia = _lic_creditos
        if licencia:
            st.success(t["creditos_activos"].format(
                n=licencia.get("creditos", "?"), plan=licencia.get("plan", "")))
            st.caption(t["creditos_licencia"].format(
                email=licencia.get("email", ""), vence=licencia.get("vence", "")[:10]))
        else:
            st.error(t["creditos_falta"])
            st.caption(t["creditos_comprar"].format(url=info_prov["url_keys"]))
    else:
        # Base URL y API key van PRIMERO: el botón de actualizar modelos,
        # más abajo, los necesita para consultar al proveedor de verdad.
        if proveedor in ("custom", "ollama", "azure"):
            base_url = st.text_input("Base URL",
                                     value="http://localhost:11434" if proveedor == "ollama" else "",
                                     placeholder="https://mirecurso.openai.azure.com" if proveedor == "azure"
                                     else "https://api.miproveedor.com/v1")

        if info_prov["necesita_key"]:
            api_key = st.text_input(t["apikey"], type="password",
                                    value=os.environ.get(f"{proveedor.upper()}_API_KEY",
                                                         os.environ.get("ANTHROPIC_API_KEY", "")
                                                         if proveedor == "anthropic" else ""))
            if info_prov["url_keys"]:
                st.caption(f"[Obtener API key]({info_prov['url_keys']})")

        # El modelo se elige de una lista fija por defecto, pero el
        # cliente puede pedir la lista REAL de su cuenta con "Actualizar
        # modelos": así no depende de que nosotros toquemos código cada
        # vez que un proveedor saca un modelo nuevo. Azure no tiene
        # listado por API (ver listar_modelos) — ahí el nombre del
        # deployment se sigue escribiendo a mano.
        if proveedor == "azure":
            modelo = st.text_input(t["modelo"], placeholder="nombre-del-deployment")
        else:
            _clave_cache_modelos = f"_modelos_{proveedor}"
            _opciones_modelo = ss.get(_clave_cache_modelos) or info_prov["modelos"]

            if _opciones_modelo:
                _indice = (_opciones_modelo.index(info_prov["modelo_default"])
                          if info_prov["modelo_default"] in _opciones_modelo else 0)
                modelo = st.selectbox(t["modelo"], _opciones_modelo, index=_indice)
            else:
                modelo = st.text_input(t["modelo"], placeholder="gpt-4o-mini")

            if st.button(f"🔄 {t['actualizar_modelos']}", key=f"btn_actualizar_modelos_{proveedor}"):
                if info_prov["necesita_key"] and not api_key:
                    st.error(t["modelos_falta_key"])
                else:
                    with st.spinner(t["actualizando_modelos"]):
                        try:
                            _modelos_nuevos = listar_modelos(proveedor, api_key, base_url)
                        except ErrorProveedor as e:
                            st.error(str(e))
                            _modelos_nuevos = None
                    if _modelos_nuevos:
                        ss[_clave_cache_modelos] = _modelos_nuevos
                        st.success(t["modelos_actualizados"].format(n=len(_modelos_nuevos)))
                        st.rerun()
                    elif _modelos_nuevos is not None:
                        st.info(t["modelos_sin_cambios"])

    if st.button(f"{t['probar']}", use_container_width=True):
        ok, msg = probar_conexion(proveedor, api_key, modelo, base_url)
        (st.success if ok else st.error)(msg)

    ia_cfg = {"proveedor": proveedor, "api_key": api_key,
              "modelo": modelo, "base_url": base_url}

    # Modo privacidad estricta: con esto activo, responder() corre con
    # explicar=False y NINGUNA fila del resultado viaja al proveedor de IA
    # (sin esto, el análisis escrito manda una muestra de hasta 20 filas —
    # ver motor._explicar_resultado / _muestra_texto). Es la diferencia
    # entre "solo viaja el esquema" como promesa y como hecho.
    ss.modo_privado = st.toggle(f"{t['privacidad']}",
                                value=ss.get("modo_privado", False),
                                help=t["privacidad_ayuda"])

    st.divider()
    st.subheader(f"{t['bd']}")

    def _armar_motor(cx):
        """Motor para una conexión ya abierta, con el recorte de tablas del rol.

        Lo usan la demo y la fuente del cliente por igual: el usuario solo
        ve —y la IA solo conoce— las tablas de su rol, sea cual sea la base.
        """
        m = MotorMVSQL(cx, ia_cfg)
        if PERM.get("tablas") != "*":
            m.catalogo = equipo.tablas_visibles(m.catalogo, PERM)
            from catalogo import catalogo_a_fichas
            from motor import RecuperadorEsquema
            m.fichas = catalogo_a_fichas(m.catalogo)
            m.recuperador = RecuperadorEsquema(m.fichas)
            m.autorizar = lambda sql: equipo.puede_consultar_sql(
                sql, PERM, *equipo.conexion_de(m))
        return m

    def _motor_sqlite(ruta_db):
        return _armar_motor(ConexionBD("sqlite", ruta=ruta_db).conectar())

    # Sin fuente elegida, la app arranca sobre la demo. En cuanto el cliente
    # conecta la suya, fuente.py la reemplaza en TODAS las secciones.
    fuente.asegurar(ss, _motor_sqlite)
    _f_activa = fuente.activa(ss)
    if _f_activa and _f_activa["tipo"] == fuente.USUARIO:
        st.success(t["fuente_usuario"].format(nombre=_f_activa["etiqueta"]))
        if st.button(t["fuente_volver"], use_container_width=True, key="btn_volver_demo"):
            fuente.usar_demo(ss, _motor_sqlite)
            st.rerun()
    elif _f_activa:
        st.info(t["fuente_demo"])

    # Tablas que trajo otro programa (la suite, desde Analysis Services / el MDW): se aplican solas, una vez.
    _ext = tablas_externas.pendiente(ss)
    if _ext is not None:
        try:
            _ruta_ext = tablas_externas.a_sqlite(_ext["tablas"])
            _m_ext = _armar_motor(ConexionBD("sqlite", ruta=_ruta_ext).conectar())
            # Mercados conformados, glosario y relaciones del modelo que manda la suite: con eso el share se mide
            # contra la canasta oficial y los JOIN salen del modelo, no del nombre de las columnas.
            _m_ext.sumar_contexto(*tablas_externas.contexto(_ext))
            fuente.usar_usuario(ss, _m_ext, _ext.get("etiqueta") or t["aas"], f"externa:{_ext.get('ident')}")
            tablas_externas.marcar_aplicada(ss, _ext)
            st.rerun()
        except Exception as e:
            tablas_externas.marcar_aplicada(ss, _ext)
            st.error(str(e))

    motor_bd = st.selectbox(t["motor_bd"], ["archivo", "aas"] + list(MOTORES.keys()),
                            format_func=lambda k: t["archivo"] if k == "archivo"
                            else t["aas"] if k == "aas" else MOTORES[k]["nombre"])

    if motor_bd == "archivo":
        archivo_subido = st.file_uploader(
            t["subir_archivo"], type=["csv", "xlsx", "xls", "parquet", "json"])
        st.caption(t["archivo_hint"])
        params = None
    elif motor_bd == "aas":
        params = None
        if tablas_externas.hay(ss):
            _paq = ss[tablas_externas.CLAVE]
            st.success(t["aas_listo"].format(etiqueta=_paq.get("etiqueta", ""), n=len(_paq["tablas"])))
            if st.button(t["aas_usar"].format(n=len(_paq["tablas"])), use_container_width=True, key="btn_aas_usar"):
                ss.pop("_mvsql_ultima_externa", None)
                st.rerun()
        # Conexión directa: servidor, modelo y cómo entrar. Lee en solo lectura (EVALUATE) con tope por tabla.
        st.caption(t["aas_hint"])
        aas_srv = st.text_input(t["aas_servidor"], key="aas_srv",
                                placeholder="asazure://region.asazure.windows.net/servidor")
        aas_auth = st.selectbox(t["aas_auth"], list(conector_aas.AUTENTICACIONES), key="aas_auth",
                                format_func=lambda k: t[f"aas_auth_{k}"])
        aas_usr = aas_clave = aas_tok = ""
        if aas_auth == "usuario":
            aas_usr = st.text_input(t["aas_usuario"], key="aas_usr", placeholder="nombre@empresa.com")
            aas_clave = st.text_input(t["aas_clave"], type="password", key="aas_clave")
        elif aas_auth == "token":
            aas_tok = st.text_input(t["aas_token"], type="password", key="aas_tok")
        _aas_args = dict(auth=aas_auth, usuario=aas_usr, clave=aas_clave, token=aas_tok)
        # El modelo se ELIGE de los que el servidor muestra para esta cuenta: antes había que saberse el nombre
        # y, vacío, ni las tablas aparecían («no aparecen modelos ni nada»).
        if st.button(t["aas_ver_modelos"], use_container_width=True, key="btn_aas_modelos"):
            try:
                with st.spinner("…"):
                    ss["_aas_modelos"] = conector_aas.listar_modelos(aas_srv, **_aas_args)
                ss.pop("_aas_tablas", None)
            except conector_aas.ErrorAAS as e:
                st.error(str(e))
        if ss.get("_aas_modelos"):
            aas_mod = st.selectbox(t["aas_modelo_lista"], ss["_aas_modelos"], key="aas_mod_lista")
        else:
            aas_mod = st.text_input(t["aas_modelo"], key="aas_mod", placeholder=t["aas_modelo_mano"])
        if ss.get("_aas_tablas_de") not in (None, aas_mod):         # otro modelo: sus tablas son otras
            ss.pop("_aas_tablas", None)
        aas_tope = int(st.number_input(t["aas_tope"], min_value=0, value=conector_aas.TOPE_DEFAULT,
                                       step=10_000, key="aas_tope"))
        if st.button(t["aas_ver_tablas"], use_container_width=True, key="btn_aas_tablas"):
            try:
                with st.spinner("…"):
                    ss["_aas_tablas"] = conector_aas.listar_tablas(aas_srv, aas_mod, **_aas_args)
                    ss["_aas_tablas_de"] = aas_mod
            except conector_aas.ErrorAAS as e:
                st.error(str(e))
        aas_sel = (st.multiselect(t["aas_tablas"], ss["_aas_tablas"], key="aas_sel")
                   if ss.get("_aas_tablas") else [])
        st.caption(t["aas_hint_directo"])
        if st.button(t["aas_conectar"], use_container_width=True, type="primary", key="btn_aas_conectar"):
            _ok_aas = False
            try:
                with st.spinner("…"):
                    _et, _tablas, _avisos = conector_aas.leer(aas_srv, aas_mod, tablas=aas_sel,
                                                             limite=aas_tope or None, **_aas_args)
                    # Con la suite al lado se suman los mercados conformados, el glosario y las relaciones
                    # del modelo (best-effort: sin ellos se consulta igual, avisando).
                    _paq_aas, _av_ctx = conector_aas.contexto(aas_srv, aas_mod, _et, _tablas, **_aas_args)
                    _ruta_aas = tablas_externas.a_sqlite(_paq_aas["tablas"])
                    _m_aas = _armar_motor(ConexionBD("sqlite", ruta=_ruta_aas).conectar())
                    _m_aas.sumar_contexto(*tablas_externas.contexto(_paq_aas))
                    fuente.usar_usuario(ss, _m_aas, f"{_et} ({len(_tablas)})", f"aas:{aas_srv}/{aas_mod}:{_ruta_aas}")
                    ss["_aas_avisos"] = list(_avisos) + _av_ctx
                    _ok_aas = True
            except conector_aas.ErrorAAS as e:
                st.error(str(e))
            except Exception as e:
                st.error(str(e))
            if _ok_aas:
                st.rerun()
        for _av in ss.get("_aas_avisos") or []:
            st.caption(f"⚠ {_av}")
    elif motor_bd == "sqlite":
        # Sin valor precargado: con "cartera_demo.db" de default, apretar
        # Conectar sin mirar volvía a abrir la demo creyendo abrir la propia.
        ruta = st.text_input("Archivo .db", value="", placeholder="mi_base.db")
        params = dict(ruta=ruta)
    elif motor_bd == "fabric":
        # Fabric no tiene usuario y contraseña de SQL: el formulario cambia
        # según CÓMO se entra, y por eso no puede reusar el de abajo.
        _AUTH = ["interactivo", "spn", "automatico"]
        auth = st.selectbox(t["fab_auth"], _AUTH,
                            format_func=lambda k: t[f"fab_auth_{k}"])
        servidor = st.text_input(t["fab_servidor"],
                                 placeholder="xxxx.datawarehouse.fabric.microsoft.com")
        base = st.text_input(t["fab_base"])
        if auth == "spn":
            usuario = st.text_input(t["fab_usuario"])
            password = st.text_input(t["fab_password"], type="password")
        elif auth == "interactivo":
            usuario = st.text_input(t["fab_mail"])
            password = None
        else:
            usuario = password = None
        st.caption(t["fab_hint"])
        params = dict(servidor=servidor, base=base, auth=auth,
                      usuario=usuario or None, password=password or None)
    else:
        c1, c2 = st.columns([3, 1])
        servidor = c1.text_input("Servidor / host")
        puerto = c2.text_input("Puerto", value="")
        base = st.text_input("Base")
        usuario = st.text_input("Usuario")
        password = st.text_input("Password", type="password")
        params = dict(servidor=servidor, puerto=puerto or None, base=base,
                      usuario=usuario, password=password)

    # Subir un archivo ya es elegirlo: se aplica solo, sin tener que buscar
    # el botón (que es lo que dejaba al cliente mirando la demo con su
    # archivo cargado). Se recuerda el último aplicado para que "Volver a
    # la demo" no lo reaplique mientras siga en el selector.
    _id_archivo = (f"archivo:{archivo_subido.name}:{archivo_subido.size}"
                   if motor_bd == "archivo" and archivo_subido is not None else None)
    _auto = bool(_id_archivo) and _id_archivo != ss.get("_ultimo_archivo")
    _clic = (st.button(f"{t['conectar']}", use_container_width=True, type="primary")
             if motor_bd != "aas" else False)
    if _clic or _auto:
        _ok_cambio = False
        try:
            with st.spinner("…"):
                if motor_bd == "archivo":
                    if archivo_subido is None:
                        st.error(t["archivo_falta"])
                        st.stop()
                    ss["_ultimo_archivo"] = _id_archivo
                    ruta_db = archivo_a_sqlite(archivo_subido.name,
                                               archivo_subido.getvalue())
                    cx = ConexionBD("sqlite", ruta=ruta_db).conectar()
                    _etiqueta = archivo_subido.name
                    _ident = _id_archivo
                else:
                    cx = ConexionBD(motor_bd, **params).conectar()
                    # Sin credenciales en la etiqueta: se muestra en pantalla.
                    _etiqueta = (os.path.basename(params["ruta"]) if motor_bd == "sqlite"
                                 else f"{MOTORES[motor_bd]['nombre']} · "
                                      f"{params.get('servidor') or ''}/{params.get('base') or ''}")
                    _ident = f"{motor_bd}:{_etiqueta}"
                # usar_usuario cierra la conexión anterior (ODBC/túnel SSH)
                # y borra todo lo derivado de ella: resultado, frescura,
                # historial, tablas elegidas en el diagrama y en Explorar.
                fuente.usar_usuario(ss, _armar_motor(cx), _etiqueta, _ident)
                _ok_cambio = True
        except Exception as e:
            st.error(str(e))
        if _ok_cambio:
            # Rerun para que TODO se redibuje con la fuente nueva, incluido
            # el indicador de arriba, que en esta pasada ya se dibujó.
            st.rerun()

    if fuente.motor(ss):
        fuente.motor(ss).ia = ia_cfg  # refrescar credenciales sin reconectar
        st.success(f"{len(fuente.motor(ss).catalogo['tablas'])} {t['tablas_ok']}")
        with st.expander(f"{t['diagrama']}"):
            # Las relaciones del mapa semántico: las FKs declaradas MÁS las
            # deducidas del nombre de las columnas (punteadas), que son las
            # que la IA recibe como «JOINs válidos». Con sólo las declaradas,
            # una base sin FKs (Fabric, un ERP) se veía sin ninguna relación.
            _cat = dict(fuente.motor(ss).catalogo,
                        fks=fuente.motor(ss).mapa()["relaciones"])
            _rels = esquema_visual.resumen_relaciones(_cat)
            _sueltas = esquema_visual.tablas_sin_relacion(_cat)
            _sel = st.multiselect(t["diagrama_tablas"], sorted(_cat["tablas"]),
                                  default=sorted(_cat["tablas"])[:8], key="diag_tablas")
            _dot = esquema_visual.diagrama_dot(_cat, tablas=_sel or None)
            if _dot:
                st.graphviz_chart(_dot, use_container_width=True)
                st.caption(t["diagrama_pie"])
            if _rels:
                st.markdown(f"**{t['diagrama_rel']}** ({len(_rels)})")
                st.dataframe(pd.DataFrame(_rels, columns=[
                    t["diagrama_desde"], t["diagrama_col"],
                    t["diagrama_hacia"], t["diagrama_col_dest"]]),
                    use_container_width=True, hide_index=True, height=180)
            else:
                st.caption(t["diagrama_sin_rel"])
            if _sueltas:
                st.caption(t["diagrama_sueltas"].format(tablas=", ".join(_sueltas)))

        with st.expander(f"{t['ver_esquema']}"):
            for tb, info in fuente.motor(ss).catalogo["tablas"].items():
                n = info.get("n_filas")
                st.markdown(f"**{tb}**" + (f" · {n:,} filas" if n else ""))
                st.caption(", ".join(c["columna"] for c in info["columnas"]))
    else:
        st.info(t["demo_hint"])

    st.divider()
    # ── Cuadernos: informes reutilizables con variables ──
    st.subheader(f"{t['cua_titulo']}")
    _cuads = cuadernos.listar()
    if not _cuads:
        st.caption(t["cua_vacio"])
    for _c in _cuads:
        with st.expander(f"{_c['nombre']}"):
            if _c.get("descripcion"):
                st.caption(_c["descripcion"])
            _vars = cuadernos.variables_del_cuaderno(_c)
            _vals = dict(_c.get("valores", {}))
            for _v in _vars:
                _vals[_v] = st.text_input(_v, value=_vals.get(_v, ""),
                                          key=f"var_{_c['nombre']}_{_v}")
            _faltan = cuadernos.faltan_variables(_c, _vals)
            if _faltan:
                st.caption(t["cua_faltan"].format(vars=", ".join(_faltan)))
            _b1, _b2 = st.columns(2)
            if _b1.button(f"▶ {t['cua_abrir']}", key=f"abrir_{_c['nombre']}",
                          disabled=bool(_faltan)):
                ss.cuaderno_activo = _c["nombre"]
                ss.cuaderno_valores = _vals
                cuadernos.guardar(_c["nombre"], _c["celdas"],
                                  _c.get("descripcion", ""), _vals)
                st.rerun()
            if _b2.button(f"{t['borrar']}", key=f"delc_{_c['nombre']}"):
                cuadernos.eliminar(_c["nombre"])
                st.rerun()

    with st.popover(f"{t['cua_nuevo']}"):
        _nc = st.text_input(t["cua_nombre"], key="cua_nombre")
        _dc = st.text_input(t["cua_desc"], key="cua_desc")
        st.caption(t["cua_ayuda"])
        if st.button(t["cua_crear"], key="btn_cua_crear") and _nc:
            try:
                _celdas = [cuadernos.nueva_celda("markdown", f"# {_nc}\n")]
                if ss.resultado and ss.resultado.get("sql"):
                    _celdas.append(cuadernos.nueva_celda(
                        "pregunta", ss.resultado.get("pregunta", "")))
                    _celdas.append(cuadernos.nueva_celda(
                        "sql", ss.resultado["sql"]))
                cuadernos.guardar(_nc, _celdas, _dc)
                st.success(t["cua_creado"])
                st.rerun()
            except ValueError as e:
                st.error(str(e))

    st.divider()
    # ── Gestión del equipo (solo administradores) ──
    if PERM.get("gestiona_equipo"):
        with st.expander(f"{t['eq_titulo']}"):
            _cfg = equipo.cargar()
            if not _cfg["activo"]:
                st.info(t["eq_abierto"])
            for _u in _cfg["usuarios"]:
                _c1, _c2 = st.columns([4, 1])
                _tab = _u.get("tablas")
                _detalle = t["eq_todas"] if _tab == "*" else f"{len(_tab)} {t['eq_tablas']}"
                # El nombre lo elige quien crea el usuario y se guarda tal
                # cual en equipo.json. Como este markdown va con
                # unsafe_allow_html=True, sin escaparlo un usuario llamado
                # "<img src=x onerror=...>" ejecutaría en el navegador del
                # admin. equipo.crear_usuario() ya rechaza esos nombres,
                # pero esto cubre los que hayan quedado guardados de antes.
                _nombre_seguro = html.escape(str(_u["nombre"]))
                _c1.markdown(f"**{_nombre_seguro}** · {nombre_rol(_u['rol'], t)}  \n"
                             f"<span style='color:#94a3b8;font-size:.78rem'>{_detalle}</span>",
                             unsafe_allow_html=True)
                if _c2.button("✕", key=f"del_u_{_u['nombre']}", help=t["borrar"]):
                    try:
                        equipo.eliminar_usuario(_u["nombre"])
                        st.rerun()
                    except ValueError as e:
                        st.error(str(e))
            st.markdown(f"**{t['eq_agregar']}**")
            _n = st.text_input(t["eq_nombre"], key="eq_nombre")
            _r = st.selectbox(t["eq_rol"], list(equipo.ROLES.keys()), key="eq_rol",
                              format_func=lambda k: nombre_rol(k, t))
            st.caption(descripcion_rol(_r, t))
            _p = st.text_input(t["eq_pin"], type="password", key="eq_pin")
            _todas = st.checkbox(t["eq_todas_check"], value=True, key="eq_todas_check")
            _tablas_sel = None
            if not _todas:
                _disp = sorted(fuente.motor(ss).catalogo["tablas"]) if fuente.motor(ss) else []
                if _disp:
                    _tablas_sel = st.multiselect(t["eq_tablas_sel"], _disp, key="eq_tablas")
                else:
                    st.caption(t["eq_conecta_primero"])
            if st.button(t["eq_crear"], use_container_width=True, key="btn_eq_crear"):
                try:
                    equipo.crear_usuario(_n, _r, _p,
                                         tablas=None if _todas else (_tablas_sel or []))
                    st.success(t["eq_creado"].format(nombre=_n))
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))
            st.caption(t["eq_ayuda"])
            # Tope de filas por rol: decisión de permisos, editable. 0 = sin
            # tope. El administrador arranca sin tope.
            st.markdown(f"**{t['eq_topes_titulo']}**")
            st.caption(t["eq_topes_ayuda"])
            _topes = equipo.limites_filas()
            _nuevos = {}
            for _rol in equipo.ROLES:
                _nuevos[_rol] = st.number_input(
                    nombre_rol(_rol, t), min_value=0, step=1000,
                    value=int(_topes.get(_rol, 0)), key=f"eq_tope_{_rol}")
            if st.button(t["eq_topes_guardar"], use_container_width=True,
                         key="btn_eq_topes"):
                try:
                    for _rol, _n in _nuevos.items():
                        equipo.fijar_limite_filas(_rol, _n)
                    st.success(t["eq_topes_ok"])
                except ValueError as e:
                    st.error(str(e))

    st.divider()
    # ── Biblioteca de consultas guardadas ──
    st.subheader(f"{t['biblioteca']}")
    items = guardadas.listar()
    if not items:
        st.caption(t["sin_guardadas"])
    for it in items:
        with st.expander(f"{it['nombre']}"):
            st.caption(it.get("pregunta", ""))
            st.code(it["sql"], language="sql")
            c1, c2 = st.columns(2)
            if c1.button(f"▶ {t['ejecutar']}", key=f"run_{it['nombre']}"):
                ss.pregunta_precargada = it.get("pregunta", "")
                ss.sql_directo = it["sql"]
            if c2.button(f"{t['borrar']}", key=f"del_{it['nombre']}"):
                guardadas.eliminar(it["nombre"])
                st.rerun()


# ──────────────────────────────────────────────────────────────
# MAIN
# ──────────────────────────────────────────────────────────────
st.markdown(f'<div class="mv-logo" style="font-size:2.6rem">{_ICONO_IMG_HTML}{t["titulo"]}</div>',
            unsafe_allow_html=True)
st.markdown(f"<p style='color:#94a3b8; max-width:60rem'>{t['sub']}</p>",
            unsafe_allow_html=True)
st.markdown('<span class="mv-badge">SELECT-only</span>'
            '<span class="mv-badge">RAG local</span>'
            '<span class="mv-badge">CTE optimizado</span>'
            '<span class="mv-badge">Multi-IA</span>'
            '<span class="mv-badge">ES · EN · PT</span>', unsafe_allow_html=True)
# Contra qué datos corre todo lo de abajo, a la vista y no solo en la lateral.
_f_main = fuente.activa(ss)
st.caption(f"**{t['fuente_activa']}:** " + (
    t["fuente_ninguna"] if not _f_main else
    f"{_f_main['etiqueta']} (demo)" if _f_main["tipo"] == fuente.DEMO else
    _f_main["etiqueta"]))
st.write("")

# ── Frescura de los datos ───────────────────────────────────────
# Va en el área principal y no en la barra lateral porque es una tabla de
# seis columnas: en la lateral entra apretada y se vuelve ilegible. Va
# colapsado, así no le roba lugar a lo que la gente viene a hacer (hacer
# una pregunta) y está a un clic cuando hace falta.
#
# Corre solo al apretar el botón: son N consultas contra la base del
# cliente, una por tabla. Hacerlo en cada render convertiría abrir la app
# en un barrido del esquema entero.
with st.expander(f"{t['fr_titulo']}"):
    st.caption(t["fr_ayuda"])
    if not fuente.motor(ss):
        st.info(t["fr_sin_conexion"])
    else:
        _FREQ = {"diaria": t["fr_diaria"], "semanal": t["fr_semanal"],
                 "mensual": t["fr_mensual"]}
        _f1, _f2 = st.columns([2, 1])
        _frec = _f1.selectbox(t["fr_frecuencia"], list(_FREQ.keys()),
                              format_func=lambda k: _FREQ[k], key="fr_frec")
        _f2.write("")
        if _f2.button(t["fr_revisar"], key="fr_btn", use_container_width=True):
            with st.spinner(t["fr_corriendo"]):
                # El catálogo ya viene recortado por rol más arriba, así que
                # el panel no puede revelar una tabla que el usuario no
                # tendría por qué saber que existe.
                ss.frescura = frescura.analizar(fuente.motor(ss).cx, fuente.motor(ss).catalogo,
                                                frecuencia=_frec)

        _filas = ss.get("frescura")
        if _filas is not None:
            if not _filas:
                st.info(t["fr_nada"])
            else:
                _ETIQ = {"al_dia": t["fr_al_dia"], "atrasada": t["fr_atrasada"],
                         "sin_fecha": t["fr_sin_fecha"], "error": t["fr_error"],
                         "futura": t["fr_futura"]}
                _r = frescura.resumen(_filas)
                _m = st.columns(4)
                _m[0].metric(t["fr_al_dia"], _r["al_dia"])
                _m[1].metric(t["fr_atrasada"], _r["atrasada"])
                _m[2].metric(t["fr_sin_fecha"], _r["sin_fecha"])
                _m[3].metric(t["fr_error"], _r["error"])
                if _r["futura"]:
                    st.warning(t["fr_nota_futura"])

                _vista = []
                for _fila in _filas:
                    _col = _fila["columna"] or "—"
                    if _col != "—" and not _fila["columna_confiable"]:
                        _col = f"{_col} ({t['fr_aprox']})"
                    _vista.append({
                        t["fr_estado"]: _ETIQ.get(_fila["estado"], _fila["estado"]),
                        t["fr_tabla"]: _fila["tabla"],
                        t["fr_ultima"]: (_fila["ultima_carga"].strftime("%Y-%m-%d %H:%M")
                                         if _fila["ultima_carga"] else "—"),
                        t["fr_antiguedad"]: frescura.antiguedad_legible(_fila["horas"]),
                        t["fr_columna"]: _col,
                        t["fr_filas"]: fmt_numero(_fila["n_filas"], dec=0)
                                       if _fila["n_filas"] is not None else "—",
                    })
                st.dataframe(pd.DataFrame(_vista), use_container_width=True,
                             hide_index=True, height=min(420, 40 + 35 * len(_vista)))
                if any(not f["columna_confiable"] and f["columna"] for f in _filas):
                    st.caption(t["fr_aprox_ayuda"])
                for _fila in _filas:
                    if _fila["error"]:
                        st.caption(f"{_fila['tabla']}: {_fila['error']}")

st.markdown(f"**{t['ejemplos']}:**")
cols_ej = st.columns(4)
# Los ejemplos de cobranzas son de la demo: con la fuente del cliente se
# arman con SUS tablas, así ninguno pregunta por una tabla que no tiene.
for i, ej in enumerate(fuente.ejemplos(ss, EJEMPLOS[ss.lang],
                                       [t["ej_contar"], t["ej_primeras"]])):
    if cols_ej[i % 4].button(ej, key=f"ej{i}", use_container_width=True):
        ss.pregunta_precargada = ej

# ── Cuaderno abierto: se corre entero, celda por celda ──
if ss.cuaderno_activo:
    _cua = cuadernos.obtener(ss.cuaderno_activo)
    if _cua:
        _vals = ss.cuaderno_valores or _cua.get("valores", {})
        _cc1, _cc2 = st.columns([4, 1])
        _cc1.markdown(f"### {cuadernos.sustituir_texto(_cua['nombre'], _vals)}")
        if _cc2.button(f"{t['cua_cerrar']}"):
            ss.cuaderno_activo = None
            st.rerun()
        if _vals:
            st.caption(" · ".join(f"**{k}**: {v}" for k, v in _vals.items()))

        _resultados = {}
        for _i, _celda in enumerate(_cua.get("celdas", [])):
            _cont = _celda.get("contenido", "")
            if _celda["tipo"] == "markdown":
                st.markdown(cuadernos.sustituir_texto(_cont, _vals))
                continue
            if _celda["tipo"] == "pregunta":
                st.markdown(f"**❓ {cuadernos.sustituir_texto(_cont, _vals)}**")
                continue
            # celda SQL: las variables van SIEMPRE como parámetros
            _sqlp, _params = cuadernos.preparar_sql(
                _cont, _vals, marcador=fuente.motor(ss).cx.marcador_param
                if fuente.motor(ss) and hasattr(fuente.motor(ss).cx, "marcador_param") else "?")
            st.code(cuadernos.sustituir_texto(_cont, _vals), language="sql")
            if not fuente.motor(ss):
                st.caption(t["falta_bd"])
                continue
            # Control de rol sobre el SQL que el usuario escribió a mano: sin
            # esto, un 'lector' con permiso solo sobre 'clientes' podía leer
            # cualquier tabla escribiendo 'SELECT * FROM salarios' en una
            # celda. El recorte de catálogo solo limita lo que la IA GENERA,
            # no lo que se tipea en un cuaderno.
            _ok_c, _prohib_c = equipo.puede_consultar_sql(
                _sqlp, PERM, *equipo.conexion_de(fuente.motor(ss)))
            if not _ok_c:
                st.error(t["sin_permiso"].format(tablas=", ".join(_prohib_c)))
                auditoria.registrar(
                    usuario=PERM["nombre_usuario"] or "(sin usuario)", rol=PERM["rol"],
                    pregunta=f"[cuaderno] {_cua['nombre']}", sql=_sqlp,
                    tablas=_prohib_c, resultado="rechazado",
                    detalle="sin permiso sobre: " + ", ".join(_prohib_c))
                continue
            try:
                _cols_c, _filas_c, _ = fuente.motor(ss).cx.ejecutar(
                    _sqlp, limite=PERM.get("limite_filas", 0) or None, params=_params)
                _dfc = pd.DataFrame(_filas_c, columns=_cols_c)
                _aviso_c = aviso_recorte(
                    getattr(fuente.motor(ss).cx, "ultimo_recorte", None), t)
                if _aviso_c:
                    st.warning(_aviso_c, icon="⚠️")
                _resultados[_i] = _dfc
                st.dataframe(estilizar_df(_dfc), use_container_width=True, height=260)
                _figc = graficar(_dfc, "auto")
                if _figc:
                    st.plotly_chart(_figc, use_container_width=True,
                                    key=f"cua_fig_{_i}")
                auditoria.registrar(
                    usuario=PERM["nombre_usuario"] or "(sin usuario)", rol=PERM["rol"],
                    pregunta=f"[cuaderno] {_cua['nombre']}", sql=_sqlp,
                    filas=len(_dfc), resultado="ok")
            except Exception as e:
                st.error(f"{t['cua_error_celda'].format(n=_i + 1)}: {e}")
                auditoria.registrar(
                    usuario=PERM["nombre_usuario"] or "(sin usuario)", rol=PERM["rol"],
                    pregunta=f"[cuaderno] {_cua['nombre']}", sql=_sqlp,
                    resultado="error", detalle=str(e)[:400])

        if PERM.get("puede_exportar", True):
            st.download_button(
                f"{t['cua_exportar']}",
                cuadernos.a_markdown(_cua, _vals, _resultados).encode("utf-8"),
                f"{_cua['nombre']}.md", "text/markdown")
        st.divider()

pregunta = st.text_input(t["tu_pregunta"], value=ss.pregunta_precargada,
                         placeholder=t["pregunta_ph"])
ejecutar = st.button(f"{t['consultar']}", type="primary")

if ejecutar and pregunta:
    if fuente.motor(ss) is None:
        st.error(t["falta_bd"])
        st.stop()
    if PROVEEDORES[ia_cfg["proveedor"]]["necesita_key"] and not ia_cfg["api_key"]:
        st.error(t["falta_key"])
        st.stop()
    with st.spinner(t["generando"]):
        try:
            ss.resultado = fuente.motor(ss).responder(
                pregunta, contexto=contexto_formato(),
                limite=PERM.get("limite_filas", 0) or None,
                privado=ss.get("modo_privado", False))
            r_ = ss.resultado
            # Segunda barrera: se chequea el SQL que REALMENTE se generó, no
            # las tablas que el RAG le mostró a la IA. Antes esto miraba
            # tablas_recuperadas — la salida del RAG, que por construcción ya
            # solo trae tablas permitidas: la comprobación era una tautología
            # que siempre daba OK. Ahora se extraen las tablas del SQL emitido.
            ok_perm, prohibidas = equipo.puede_consultar_sql(
                r_.get("sql_ejecutado") or r_.get("sql", ""), PERM,
                *equipo.conexion_de(fuente.motor(ss)))
            if not ok_perm:
                auditoria.registrar(
                    usuario=PERM["nombre_usuario"] or "(sin usuario)", rol=PERM["rol"],
                    pregunta=pregunta, sql=r_.get("sql", ""), tablas=prohibidas,
                    resultado="rechazado",
                    detalle="sin permiso sobre: " + ", ".join(prohibidas))
                ss.resultado = None
                st.error(t["sin_permiso"].format(tablas=", ".join(prohibidas)))
                st.stop()
            auditoria.registrar(
                usuario=PERM["nombre_usuario"] or "(sin usuario)", rol=PERM["rol"],
                pregunta=pregunta, sql=r_.get("sql_ejecutado") or r_.get("sql", ""),
                tablas=r_.get("tablas_recuperadas", []),
                filas=len(r_["filas"]) if r_.get("filas") is not None else None,
                confianza=(r_.get("confianza") or {}).get("puntaje"),
                resultado="error" if r_.get("error") else "ok",
                detalle=r_.get("error") or "")
            ss.historial.insert(0, {"pregunta": pregunta,
                                    "sql": ss.resultado["sql"]})
        except Exception as e:
            auditoria.registrar(
                usuario=PERM["nombre_usuario"] or "(sin usuario)", rol=PERM["rol"],
                pregunta=pregunta, resultado="error", detalle=str(e)[:500])
            st.error(str(e))
            st.stop()
    ss.pregunta_precargada = ""

r = ss.resultado
if r:
    st.write("")
    st.markdown(f"##### {t['tablas_rag']}")
    st.write(" · ".join(f"`{tb}`" for tb in r["tablas_recuperadas"]))

    c_sql, c_conf = st.columns([3, 2])
    with c_sql:
        st.markdown(f"##### {t['sql_gen']}")
        st.code(r["sql"], language="sql")
        if r["valido"]:
            st.success(f"{t['validado']}")
        else:
            st.error(t["err_valid"])
            for p in r["problemas"]:
                st.write(f"- {p}")
        if r["advertencias"]:
            with st.expander(f"{t['advertencias']}"):
                for a in r["advertencias"]:
                    st.write(f"- {a}")
    with c_conf:
        st.markdown("##### " + t["confianza"])
        if r["confianza"]:
            barra_confianza(r["confianza"], t)
        if r["supuestos"] and r["supuestos"].lower() not in ("ninguno", "none", "nenhum"):
            st.caption(f"{t['supuestos']}: {r['supuestos']}")

    with st.expander(f"{t['plan_titulo']}"):
        _sql_plan = r.get("sql_ejecutado") or r.get("sql") or ""
        _filas_plan, _hallazgos = (
            esquema_visual.plan_de_ejecucion(fuente.motor(ss).cx, _sql_plan)
            if fuente.motor(ss) else ([], []))
        if not _filas_plan:
            st.caption(t["plan_no_disponible"])
        else:
            _costo = esquema_visual.costo_estimado(_filas_plan)
            _color = {"liviano": "#16a34a", "medio": "#d97706",
                      "pesado": "#dc2626"}.get(_costo, "#94a3b8")
            st.markdown(
                f'<span style="color:{_color};font-size:1.1em">&#9679;</span> '
                f'<b>{t["plan_costo"]}: {t["plan_" + _costo]}</b>',
                unsafe_allow_html=True)
            for _h in _hallazgos:
                st.warning(f"**{_h['titulo']}** — {_h['que_pasa']}  \n"
                           f"→ {_h['que_hacer']}")
            if not _hallazgos:
                st.success(t["plan_sin_problemas"])
            st.dataframe(pd.DataFrame(_filas_plan), use_container_width=True,
                         hide_index=True)
            st.caption(t["plan_pie"])

    if r["error"]:
        st.error(r["error"])

    if r["columnas"] and r["filas"] is not None:
        df = pd.DataFrame(r["filas"], columns=r["columnas"])
        for c in df.columns:
            if any(k in c.lower() for k in ("fecha", "date", "data")):
                try:
                    df[c] = pd.to_datetime(df[c])
                except (ValueError, TypeError):
                    pass

        st.markdown(f"##### {t['resultado']}")
        # El tope de filas del ROL (equipo.py: el admin y el modo abierto no
        # tienen; analista y lector sí, editables desde el panel del equipo)
        # se aplicaba callado, y esta métrica mostraba las filas DEVUELTAS
        # con la etiqueta «Filas», o sea el recorte presentado como el total.
        # Ahora el conector pide una fila de más para SABER si recortó y
        # cuenta el total real, así el aviso dice «2.000 de 48.312».
        m1, m2, m3 = st.columns(3)
        m1.metric(t["filas"], fmt_numero(len(df), dec=0))
        _aviso_r = aviso_recorte(r.get("recorte"), t)
        if _aviso_r:
            st.warning(_aviso_r, icon="⚠️")
        m2.metric(t["columnas"], len(df.columns))
        nums = df.select_dtypes(include="number").columns.tolist()
        if nums:
            tipo_c = _tipo_columna(nums[0], _prefs())
            m3.metric(f"Σ {_titulo_eje(nums[0])}",
                      fmt_numero(df[nums[0]].sum(), pct=(tipo_c == "pct"),
                                 moneda=(tipo_c == "moneda")))

        _titulos = [f"{t['tabla']}", f"{t['grafico']}", f"{t['analisis']}",
                    f"{t['ctl_titulo']}", f"{t['explorar']}", f"{t['exportar']}"]
        if PERM.get("ve_auditoria"):
            _titulos.append(f"{t['aud_titulo']}")
            tab1, tab2, tab3, tab_ctl, tab5, tab4, tab6 = st.tabs(_titulos)
        else:
            tab1, tab2, tab3, tab_ctl, tab5, tab4 = st.tabs(_titulos)
            tab6 = None
        with tab1:
            st.dataframe(estilizar_df(df), use_container_width=True, height=420)
        with tab2:
            TIPOS_G = {"auto": t["g_auto"], "barras": t["g_barras"],
                       "barras_h": t["g_barras_h"], "linea": t["g_linea"],
                       "area": t["g_area"], "torta": t["g_torta"],
                       "dispersion": t["g_dispersion"], "histo": t["g_histo"]}
            g1, g2, g3 = st.columns([2, 2, 2])
            tipo_g = g1.selectbox(t["tipo_grafico"], list(TIPOS_G.keys()),
                                  format_func=TIPOS_G.get, key="tipo_grafico")
            gx = gy = None
            if tipo_g != "auto":
                gx = g2.selectbox(t["eje_x"], list(df.columns), key="graf_x")
                if tipo_g not in ("torta", "histo"):
                    gy = g3.multiselect(t["eje_y"], nums,
                                        default=nums[:1], key="graf_y")
            fig = graficar(df, tipo=tipo_g, x=gx, y=gy)
            if fig:
                st.plotly_chart(fig, use_container_width=True)
            else:
                # `t["sin_grafico"]` sirve para «estas columnas no se
                # grafican». No servía para el otro caso, que es el que
                # aparece con volumen: el resultado es DEMASIADO GRANDE
                # para dibujar. Decir lo mismo en los dos casos mandaba a
                # buscar el problema en las columnas.
                st.info(motivo_sin_grafico(df) or t["sin_grafico"])
        with tab3:
            if r["explicacion"]:
                st.write(r["explicacion"])
            elif ss.get("modo_privado"):
                # Que el analisis vacio no parezca un bug: es la decision
                # de privacidad del usuario, y se le recuerda por que.
                st.info(t["privacidad_nota"])
            else:
                st.write("—")
        with tab_ctl:
            pestana_control(df, r, t, fuente.motor(ss), PERM)
        with tab5:
            # EDA: sobre el resultado actual o sobre una tabla completa
            fuentes = [t["eda_resultado"]]
            if fuente.motor(ss):
                fuentes += list(fuente.motor(ss).catalogo["tablas"].keys())
            # «eda_tabla», NO «fuente»: con ese nombre se pisaba el MÓDULO
            # fuente para el resto de la corrida, y tanto la tabla completa
            # de acá como Guardar / Stored procedure / Optimizar (más abajo)
            # fallaban con «'str' object has no attribute 'motor'».
            eda_tabla = st.selectbox(t["eda_fuente"], fuentes, key="eda_fuente")
            if eda_tabla == t["eda_resultado"]:
                df_eda = df
            else:
                try:
                    # Tabla completa: el tope es el del rol (0 = sin tope,
                    # admin/dueño). Antes era un 5000 fijo, o sea que la
                    # correlación y la influencia salían de un recorte mudo.
                    cols_e, filas_e, _ = fuente.motor(ss).cx.ejecutar(
                        f"SELECT * FROM {eda_tabla}",
                        limite=PERM.get("limite_filas", 0) or None)
                    df_eda = pd.DataFrame(filas_e, columns=cols_e)
                    _aviso_e = aviso_recorte(
                        getattr(fuente.motor(ss).cx, "ultimo_recorte", None), t)
                    if _aviso_e:
                        st.warning(_aviso_e, icon="⚠️")
                except Exception as e:
                    st.error(str(e))
                    df_eda = df

            st.markdown(f"###### {t['eda_corr']}")
            fig_corr = eda_correlacion(df_eda)
            if fig_corr:
                st.plotly_chart(fig_corr, use_container_width=True)
            else:
                st.info(t["eda_pocas"])

            st.markdown(f"###### {t['eda_infl']}")
            candidatas = [c for c in _sin_ids(df_eda).columns
                          if df_eda[c].nunique() > 1]
            if len(candidatas) >= 2:
                objetivo = st.selectbox(t["eda_objetivo"], candidatas,
                                        index=len(candidatas) - 1 if candidatas else 0,
                                        key="eda_objetivo")
                fig_infl, usa_shap = eda_influencia(df_eda, objetivo, t)
                if fig_infl:
                    st.plotly_chart(fig_infl, use_container_width=True)
                    if usa_shap:
                        st.caption(t["eda_shap_hint"].format(objetivo=objetivo))
                    else:
                        st.caption(f"{t['eda_infl_hint']} {t['eda_shap_falta']}")
                else:
                    st.info(t["eda_pocas"])
            else:
                st.info(t["eda_pocas"])
        with tab4:
          if not PERM.get("puede_exportar", True):
            st.warning(t["sin_exportar"])
          else:
            c1, c2, c3, c4 = st.columns(4)
            c1.download_button("Excel (.xlsx)",
                               a_excel(df, sql=r["sql_ejecutado"] or r["sql"]),
                               "mvsql_resultado.xlsx",
                               "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                               use_container_width=True)
            c2.download_button("CSV", a_csv(df), "mvsql_resultado.csv", "text/csv",
                               use_container_width=True)
            c3.download_button("PDF", a_pdf(df, pregunta=r["pregunta"],
                                            sql=r["sql_ejecutado"] or r["sql"],
                                            explicacion=r["explicacion"] or ""),
                               "mvsql_resultado.pdf", "application/pdf",
                               use_container_width=True)
            c4.download_button("HTML", a_html(df), "mvsql_resultado.html", "text/html",
                               use_container_width=True)
            st.download_button("JSON", a_json(df), "mvsql_resultado.json",
                               "application/json", help=t["json_hint"])

        if tab6 is not None:
            with tab6:
                _res = auditoria.resumen(desde_dias=30)
                m1, m2, m3, m4 = st.columns(4)
                m1.metric(t["aud_total"], fmt_numero(_res["total"], dec=0))
                m2.metric(t["aud_rechazadas"], fmt_numero(_res["rechazadas"], dec=0))
                m3.metric(t["aud_errores"], fmt_numero(_res["errores"], dec=0))
                m4.metric(t["aud_confianza"],
                          f"{_res['confianza_media']}%" if _res["confianza_media"] else "—")
                if _res["por_usuario"]:
                    st.markdown(f"###### {t['aud_por_usuario']}")
                    st.dataframe(pd.DataFrame(_res["por_usuario"],
                                              columns=[t["aud_usuario"], t["aud_consultas"]]),
                                 use_container_width=True, hide_index=True)
                if _res["tablas_top"]:
                    st.markdown(f"###### {t['aud_tablas']}")
                    st.dataframe(pd.DataFrame(_res["tablas_top"],
                                              columns=[t["tabla"], t["aud_consultas"]]),
                                 use_container_width=True, hide_index=True)
                st.markdown(f"###### {t['aud_ultimas']}")
                _cols_a, _filas_a = auditoria.listar(limite=200)
                if _filas_a:
                    st.dataframe(pd.DataFrame(_filas_a, columns=_cols_a),
                                 use_container_width=True, height=320, hide_index=True)
                    st.download_button(f"{t['aud_exportar']}", auditoria.a_csv(),
                                       "auditoria_mvsql.csv", "text/csv")
                else:
                    st.info(t["aud_vacio"])
                st.caption(t["aud_pie"])

        # ── acciones sobre la consulta ──
        st.divider()
        a1, a2, a3 = st.columns(3)
        with a1:
            with st.popover(f"{t['guardar']}"):
                nombre = st.text_input(t["nombre_consulta"],
                                       key="nombre_guardar")
                if st.button("OK", key="btn_guardar") and nombre:
                    guardadas.guardar(nombre, r["pregunta"], r["sql"],
                                      dialecto=fuente.motor(ss).cx.dialecto)
                    st.success(t["guardada"])
        with a2:
          if not PERM.get("puede_sp", True):
            st.button(f"{t['sp']}", disabled=True, help=t["sin_sp"])
          elif not PLAN_OK:
            st.button(f"{t['sp']}", disabled=True, help=t["sin_sp_plan"])
          else:
            with st.popover(f"{t['sp']}"):
                sp_nombre = st.text_input(t["sp_nombre"], value="sp_mvsql_reporte",
                                          key="sp_nombre")
                if st.button("OK", key="btn_sp"):
                    with st.spinner("…"):
                        codigo = fuente.motor(ss).generar_stored_procedure(r["sql"], sp_nombre)
                    st.code(codigo, language="sql")
        with a3:
          if not PLAN_OK:
            st.button(f"{t['optimizar']}", disabled=True, help=t["sin_optimizar_plan"])
          else:
            if st.button(f"{t['optimizar']}"):
                with st.spinner("…"):
                    st.code(fuente.motor(ss).optimizar_sql(r["sql"]), language="sql")

# historial
if ss.historial:
    with st.expander(f"{t['historial']} ({len(ss.historial)})"):
        for h in ss.historial[:20]:
            st.markdown(f"**{h['pregunta']}**")
            st.code(h["sql"], language="sql")

st.divider()
st.caption(t["pie"])
