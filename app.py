"""Interfaz interactiva del proyecto de gestión de operaciones."""
import io
import json
from pathlib import Path
import pandas as pd
import streamlit as st
from modelo import PRODUCTOS, planes, pmp, mrp, capacidad, drp, pronostico

st.set_page_config(page_title="Pizza Pronto | Operaciones", page_icon="🍕", layout="wide")
datos = json.loads(Path(__file__).with_name("datos.json").read_text(encoding="utf-8"))
meses = datos["months"]
costos = datos["costs"]

st.sidebar.title("Pizza Pronto")
st.sidebar.caption("Gestión estratégica de operaciones · 2026")
pagina = st.sidebar.radio("Módulos", ["Resumen", "Pronósticos", "Planes PAP", "Programa PMP",
                                    "Materiales MRP", "Capacidad CRP", "Distribución DRP",
                                    "Ventas y compras"], label_visibility="collapsed")
st.sidebar.divider()
porcentaje = st.sidebar.slider("Producción base para subcontratación y horas extra (%)", 0, 100, 90)
reserva = st.sidebar.slider("Reserva de seguridad (%)", 0, 50, 10)
costos["reserve"] = reserva / 100

if "demanda" not in st.session_state:
    st.session_state.demanda = datos["demand"]

if pagina != "Resumen":
    st.session_state.pop("base_editor", None)

st.title(pagina)
if pagina == "Resumen":
    st.caption("Edita las cantidades mensuales para simular cambios en los ocho módulos.")
    if "base_editor" not in st.session_state:
        st.session_state.base_editor = st.session_state.demanda
    entrada = pd.DataFrame({"Mes": meses, **dict(zip(PRODUCTOS, st.session_state.base_editor))})
    cambio = st.data_editor(entrada, key="editor_demanda", hide_index=True, disabled=["Mes"],
                            column_config={p: st.column_config.NumberColumn(p, min_value=0,
                                           max_value=100000, step=1, required=True) for p in PRODUCTOS},
                            width="stretch")
    st.session_state.demanda = [cambio[p].astype(int).tolist() for p in PRODUCTOS]

productos = st.session_state.demanda
demandas = [sum(f) for f in zip(*productos)]
alternativas = planes(meses, demandas, datos["days"], costos, porcentaje/100)
comparativo = pd.DataFrame([
    {"Plan": nombre, "Costo anual S/": round(sum(f["Total S/"] for f in filas), 2),
     "Producción interna": sum(f["Regular"] + f["Extra"] for f in filas),
     "Subcontratación": sum(f["Externo"] for f in filas),
     "Inventario de cierre": filas[-1]["Inventario final"]}
    for nombre, filas in alternativas.items()
]).sort_values("Costo anual S/", kind="stable").reset_index(drop=True)
mejor = comparativo.iloc[0]

seleccion = st.sidebar.selectbox("Plan para PMP, MRP y CRP", list(alternativas))
programa = pmp(meses, productos, alternativas[seleccion])
materiales = mrp(programa, datos["materials"], datos["recipes"], datos["subrecipe"])
cargas = capacidad(programa, materiales, datos)

def tabla(frame):
    st.dataframe(frame, hide_index=True, width="stretch")

def filtro_semana(frame, campo="Semana", limite=8):
    lo, hi = int(frame[campo].min()), int(frame[campo].max())
    rango = st.slider("Semanas", lo, hi, (lo, min(limite, hi)))
    return frame[frame[campo].between(*rango)]

if pagina == "Resumen":
    a, b, c = st.columns(3)
    a.metric("Demanda anual", f"{sum(demandas):,}")
    b.metric("Menor costo modelado", mejor["Plan"])
    c.metric("Costo anual estimado", f"S/ {mejor['Costo anual S/']:,.2f}")
    st.line_chart(pd.DataFrame(dict(zip(PRODUCTOS, productos)), index=pd.Index(range(1, 13), name="Mes")))
    tabla(comparativo)
elif pagina == "Pronósticos":
    producto = st.selectbox("Pizza", PRODUCTOS)
    frame = pd.DataFrame(pronostico(datos["history"][PRODUCTOS.index(producto)], datos["weights"]))
    a, b = st.columns(2)
    a.metric("Promedio simple · siguiente mes", f"{frame.iloc[-1]['Simple']:.2f}")
    b.metric("Promedio ponderado · siguiente mes", f"{frame.iloc[-1]['Ponderado']:.2f}")
    st.line_chart(frame.set_index("Periodo")[["Venta", "Simple", "Ponderado"]])
    tabla(frame)
    st.caption("Ventana de tres meses. Pesos del más reciente al más antiguo: 50 %, 30 % y 20 %.")
elif pagina == "Planes PAP":
    st.caption("Comparación anual con los mismos conceptos de costo para los cinco planes.")
    tabla(comparativo)
    st.bar_chart(comparativo, x="Plan", y="Costo anual S/")
    st.subheader(f"Detalle mensual · {seleccion}")
    tabla(pd.DataFrame(alternativas[seleccion]))
    with st.expander("Supuestos de costos y producción"):
        st.write("El plan mixto fija una tasa diaria por trimestre y la ajusta al iniciar el siguiente. "
                 "La nivelación fija una tasa diaria anual. Subcontratación y tiempo extra cubren "
                 "la diferencia que deja la producción base. El costo de subcontratar se aplica "
                 "por días equivalentes completos y se suma al costo de materiales. Se valora la "
                 "mano de obra regular por horas productivas, y la reserva es de inventario agregado.")
elif pagina == "Programa PMP":
    st.caption(f"Plan {seleccion} · cuatro semanas por mes. Las cantidades semanales conservan el total mensual.")
    tabla(filtro_semana(pd.DataFrame(programa)))
elif pagina == "Materiales MRP":
    st.caption(f"Plan {seleccion} · lote, stock de seguridad y plazo según el maestro.")
    frame = pd.DataFrame(materiales)
    insumo = st.selectbox("Insumo", frame["Material"].unique())
    seleccion_material = frame[frame["Material"] == insumo]
    anticipadas = seleccion_material[seleccion_material["Semana"] <= 0]
    if not anticipadas.empty:
        st.warning("Este insumo requiere liberar una orden antes de la primera semana.")
    tabla(filtro_semana(seleccion_material))
elif pagina == "Capacidad CRP":
    st.caption(f"Plan {seleccion} · carga estimada según los minutos por operación de la hoja MRP 2 Pizza.")
    frame = filtro_semana(pd.DataFrame(cargas))
    centros = st.multiselect("Centros de trabajo", datos["stations"], default=datos["stations"])
    frame = frame[frame["Centro"].isin(centros)]
    solo_deficit = st.checkbox("Mostrar solo déficits", True)
    tabla(frame[frame["Déficit"] > 0] if solo_deficit else frame)
elif pagina == "Distribución DRP":
    participacion = st.slider("Demanda asignada al local 1 (%)", 0, 100, st.session_state.get("reparto", 50))
    plazo = st.number_input("Plazo de despacho en semanas", 0, 8, st.session_state.get("plazo_drp", 0))
    st.session_state.reparto = participacion
    st.session_state.plazo_drp = plazo
    st.caption("Se reparte la demanda entre dos locales, con entrega lote por lote y sin stock inicial local.")
    tabla(filtro_semana(pd.DataFrame(drp(programa, participacion, plazo)), "Semana de entrega"))
else:
    ventas = pd.DataFrame(datos["sales"], columns=["Periodo", "Pizza", "Cantidad", "Canal"])
    a, b = st.columns(2)
    a.metric("Ventas registradas", len(ventas))
    b.metric("Pizzas vendidas", int(ventas["Cantidad"].sum()))
    st.bar_chart(ventas.pivot_table(index="Periodo", columns="Pizza", values="Cantidad", aggfunc="sum"))
    st.subheader("Órdenes de compra y servicio")
    tabla(pd.DataFrame(datos["orders"][1:], columns=datos["orders"][0]))
    st.subheader("Proveedores")
    tabla(pd.DataFrame(datos["providers"][1:], columns=datos["providers"][0]))

@st.cache_data
def crear_reporte(comparativo, detalle, programa, materiales, cargas, distribucion):
    salida = io.BytesIO()
    with pd.ExcelWriter(salida, engine="openpyxl") as archivo:
        for hoja, filas in {"Planes": comparativo, "PAP": detalle, "PMP": programa,
                            "MRP": materiales, "CRP": cargas, "DRP": distribucion}.items():
            pd.DataFrame(filas).to_excel(archivo, sheet_name=hoja, index=False, freeze_panes=(1, 0))
    return salida.getvalue()

st.sidebar.divider()
st.sidebar.download_button("Descargar cálculos en Excel",
                           crear_reporte(comparativo, alternativas[seleccion], programa, materiales, cargas,
                                         drp(programa, st.session_state.get("reparto", 50),
                                             st.session_state.get("plazo_drp", 0))),
                           "Resultados_Pizza_Pronto.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
