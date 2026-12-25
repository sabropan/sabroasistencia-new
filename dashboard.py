import streamlit as st
import pandas as pd
from st_supabase_connection import SupabaseConnection
from datetime import datetime, timedelta

# 1. CONFIGURACIÓN Y ESTILO UI
st.set_page_config(page_title="Sabroasistencia", layout="wide", page_icon="🍞")

st.markdown("""
    <style>
    .block-container { padding-top: 0.5rem !important; padding-bottom: 0rem !important; }
    header { visibility: hidden; } 
    .stApp { background-color: #FDF8F3; }
    
    [data-testid="stDataFrame"] td, [data-testid="stTable"] td {
        font-size: 24px !important; 
        font-weight: 600 !important;
        color: #333 !important;
    }
    
    [data-testid="stDataFrame"] th {
        font-size: 18px !important;
        background-color: #D9832E !important;
        color: white !important;
    }

    .metric-card { 
        background-color: white; padding: 10px; border-radius: 12px; 
        border-left: 8px solid #D9832E; box-shadow: 2px 2px 10px rgba(0,0,0,0.05);
        text-align: center;
    }
    .metric-card h4 { margin: 0; color: #666; font-size: 1rem; }
    .metric-card h2 { margin: 0; color: #D9832E; font-size: 2rem; font-weight: bold; }
    
    div[data-testid="stDateInput"] label { display: none; }
    </style>
    """, unsafe_allow_html=True)

# 2. CONEXIÓN REFORZADA A SUPABASE
try:
    conn = st.connection("supabase", type=SupabaseConnection)
except Exception:
    conn = st.connection(
        "supabase",
        type=SupabaseConnection,
        url=st.secrets["connections"]["supabase"]["url"],
        key=st.secrets["connections"]["supabase"]["key"]
    )

# --- ESTRUCTURA DE PESTAÑAS ---
tab1, tab2, tab3, tab4 = st.tabs(["📺 Monitor", "📅 Asignar Horarios", "📸 Capturar Fotos", "📊 Reportes y Auditoría"])

# --- TAB 1: MONITOR ---
with tab1:
    col_t, col_cal, col_m1, col_m2, col_m3 = st.columns([1.2, 1, 1, 1, 1])
    with col_t: st.subheader("🍞 CONTROL DE ASISTENCIA")
    with col_cal:
        hoy_col = (datetime.utcnow() - timedelta(hours=5)).date()
        fecha_consulta = st.date_input("Seleccionar Fecha", hoy_col)

    try:
        # Consultar únicamente los registros del día seleccionado
        query = (
            conn.table("daily_attendance_summary")
            .select("*")
            .eq("fecha_dia", fecha_consulta.isoformat())
            .order("persona")
            .execute()
        )

        df_hoy = pd.DataFrame(query.data or [])

        # Indicadores del día
        personal = len(df_hoy)
        tardanzas = len(df_hoy[df_hoy["tardanza"] == "SÍ"])

        # Solo cuenta como "En Planta" quien registró entrada
        # pero todavía no tiene salida.
        en_p = len(
            df_hoy[
                df_hoy["entrada_real"].notna()
                & (df_hoy["salida_real"] == "--")
            ]
        )

        with col_m1:
            st.markdown(
                f'<div class="metric-card"><h4>Personal</h4><h2>{personal}</h2></div>',
                unsafe_allow_html=True
            )

        with col_m2:
            st.markdown(
                f'<div class="metric-card"><h4>Tardanzas</h4><h2>{tardanzas}</h2></div>',
                unsafe_allow_html=True
            )

        with col_m3:
            st.markdown(
                f'<div class="metric-card"><h4>En Planta</h4><h2>{en_p}</h2></div>',
                unsafe_allow_html=True
            )

        if not df_hoy.empty:
            url_base = "https://scynlrjnuywjcwovnzxh.supabase.co/storage/v1/object/public/empleados/"

            df_hoy["foto_v"] = df_hoy["biometric_id"].apply(
                lambda x: f"{url_base}{str(x).zfill(8)}.jpg"
            )

            st.dataframe(
                df_hoy[
                    [
                        "foto_v",
                        "persona",
                        "entrada_real",
                        "salida_real",
                        "tiempo_total",
                        "tardanza"
                    ]
                ],
                column_config={
                    "foto_v": st.column_config.ImageColumn("", width="small"),
                    "persona": "Empleado",
                    "entrada_real": "Hora Entrada",
                    "salida_real": "Hora Salida",
                    "tiempo_total": "⏱️ Jornada",
                    "tardanza": "¿Llegó Tarde?"
                },
                use_container_width=True,
                hide_index=True
            )
        else:
            st.warning(
                f"No hay empleados programados para el día {fecha_consulta.strftime('%d/%m/%Y')}"
            )

    except Exception as e:
        st.error(f"Error en Monitor: {e}")

# --- TAB 2: GESTIÓN DE HORARIOS ---
with tab2:
    st.header("📅 Planificador de Turnos Semanales")
    lunes_actual = hoy_col - timedelta(days=hoy_col.weekday())
    fecha_semana = st.date_input("Semana iniciando el lunes:", lunes_actual, key="fecha_selector")
    res_e = conn.table("employees").select("biometric_id, full_name").execute()
    df_emp = pd.DataFrame(res_e.data)
    
    if not df_emp.empty:
        dias_sem = [fecha_semana + timedelta(days=i) for i in range(7)]
        nombres_dias = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
        cols_nombres = [f"{nombres_dias[i]} {dias_sem[i].strftime('%d/%m')}" for i, d in enumerate(dias_sem)]
        
        session_key = f"df_horarios_{fecha_semana}"
        if session_key not in st.session_state:
            res_h = conn.table("employee_schedules_daily").select("*").gte("fecha", dias_sem[0]).lte("fecha", dias_sem[6]).execute()
            df_existente = pd.DataFrame(res_h.data)
            grid_data = []
            for _, e in df_emp.iterrows():
                fila = {"ID": e['biometric_id'], "Empleado": e['full_name']}
                for i, col_name in enumerate(cols_nombres):
                    fecha_str = dias_sem[i].isoformat()
                    match = df_existente[(df_existente['biometric_id'] == e['biometric_id']) & (df_existente['fecha'] == fecha_str)]
                    fila[col_name] = f"{str(match.iloc[0]['entrada_programada'])[:5]} - {str(match.iloc[0]['salida_programada'])[:5]}" if not match.empty else "06:00 - 14:00"
                grid_data.append(fila)
            st.session_state[session_key] = pd.DataFrame(grid_data)

        st.info("💡 Edite las celdas y presione 'Guardar Cambios en la Nube'.")
        df_editor = st.data_editor(st.session_state[session_key], hide_index=True, use_container_width=True, key=f"ed_{fecha_semana}")
        
        if st.button("🚀 GUARDAR CAMBIOS EN LA NUBE"):
            batch = []
            for _, r in df_editor.iterrows():
                for i, col_name in enumerate(cols_nombres):
                    val = r[col_name]
                    if "-" in val:
                        try:
                            ent_p, sal_p = val.split("-")
                            batch.append({
                                "biometric_id": str(r["ID"]), "fecha": dias_sem[i].isoformat(),
                                "entrada_programada": f"{ent_p.strip()}:00", "salida_programada": f"{sal_p.strip()}:00"
                            })
                        except: pass
            if batch:
                try:
                    conn.table("employee_schedules_daily").upsert(batch, on_conflict="biometric_id, fecha").execute()
                    st.session_state[session_key] = df_editor
                    st.success("✅ Horarios sincronizados.")
                    st.balloons()
                except Exception as e: st.error(f"Error al guardar: {e}")

# --- TAB 3: CAPTURAR FOTOS ---
with tab3:
    st.header("📸 Registro Fotográfico")
    res_f = conn.table("employees").select("biometric_id, full_name").execute()
    df_f = pd.DataFrame(res_f.data)
    if not df_f.empty:
        sel = st.selectbox("Seleccione Empleado:", [f"{r['biometric_id']} - {r['full_name']}" for _, r in df_f.iterrows()])
        cam = st.camera_input("Tomar Foto")
        if cam:
            b_id = sel.split(" - ")[0].zfill(8)
            conn.client.storage.from_("empleados").upload(path=f"{b_id}.jpg", file=cam.getvalue(), file_options={"content-type":"image/jpeg","upsert":"true"})
            st.success(f"Foto guardada para {sel}")

# --- TAB 4: AUDITORÍA (AJUSTADA) ---
with tab4:
    st.header("📊 Reportes y Auditoría de Administración")
    c1, c2 = st.columns(2)
    with c1: f_i = st.date_input("Fecha de Inicio", hoy_col - timedelta(days=7))
    with c2: f_f = st.date_input("Fecha de Fin", hoy_col)
    
    if st.button("🔍 Cargar Reporte de Asistencia"):
        try:
            res_r = conn.table("daily_attendance_summary").select("*").gte("fecha_dia", f_i).lte("fecha_dia", f_f).execute()
            df_r = pd.DataFrame(res_r.data)
            
            if not df_r.empty:
                # 1. Detalle de Marcaciones (Prioridad Administrativa)
                st.subheader("📋 Detalle de Marcaciones Diarias")
                st.dataframe(
                    df_r[['fecha_dia', 'persona', 'entrada_real', 'salida_real', 'tiempo_total']], 
                    column_config={
                        "fecha_dia": "Fecha",
                        "persona": "Empleado",
                        "entrada_real": "Entrada",
                        "salida_real": "Salida",
                        "tiempo_total": "⏱️ Tiempo Trabajado"
                    },
                    use_container_width=True, 
                    hide_index=True
                )
                
                st.divider()

                # 2. Resumen de Tardanzas (Sección de apoyo al final)
                st.subheader("🚩 Resumen de Tardanzas en el Periodo")
                resumen = df_r.groupby("persona").agg({"tardanza": lambda x: (x == "SÍ").sum()}).reset_index()
                resumen.columns = ["Empleado", "Total Tardanzas"]
                
                st.dataframe(
                    resumen, 
                    use_container_width=True, 
                    hide_index=True
                )
            else:
                st.info("No se encontraron registros en el rango seleccionado.")
        except Exception as e:
            st.error(f"Error al generar reporte: {e}")
