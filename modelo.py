"""Cálculos de planeación para Pizza Pronto."""
from decimal import Decimal, ROUND_CEILING
from math import ceil
from collections import defaultdict

PRODUCTOS = ("Hawaiana", "Americana")
PLANES = ("Persecución", "Nivelación", "Subcontratación", "Tiempo extra", "Mixto")
MAPA_RUTA = (None, "A001", "A002", "A003", "A004", "B003", "B001", "B002", "B004", "A005")


def arriba(x):
    return ceil(round(x, 10))


def repartir(total, pesos):
    """Distribuye unidades enteras por restos mayores y conserva el total."""
    base = sum(pesos)
    if not base:
        pesos = [1] * len(pesos)
        base = len(pesos)
    cocientes = [divmod(total * peso, base) for peso in pesos]
    partes = [q for q, _ in cocientes]
    orden = sorted(range(len(pesos)), key=lambda i: -cocientes[i][1])
    for i in orden[:total - sum(partes)]:
        partes[i] += 1
    return partes


def pronostico(historial, pesos):
    serie = [venta for _, venta in historial]
    filas = []
    for i, (mes, venta) in enumerate([*historial, ("Siguiente mes", None)]):
        anteriores = serie[max(0, i - 3):i]
        simple = sum(anteriores) / 3 if len(anteriores) == 3 else None
        ponderado = (sum(a * b for a, b in zip(reversed(anteriores), pesos))
                     if simple is not None else None)
        filas.append(dict(Periodo=i + 1, Mes=mes.title(), Venta=venta,
                          Simple=simple, Ponderado=ponderado))
    return filas


def tasa_nivelada(demandas, dias, reservas, stock):
    """Tasa diaria mínima con demanda y reserva cubiertas al cierre de cada mes."""
    acumulado = 0
    dias_acumulados = 0
    tasa = 0
    for demanda, dias_mes, reserva in zip(demandas, dias, reservas):
        acumulado += demanda
        dias_acumulados += dias_mes
        tasa = max(tasa, arriba((acumulado + reserva - stock) / dias_acumulados))
    return tasa


def planes(meses, demandas, dias, p, base=0.9):
    reservas = [arriba(d * p['reserve']) for d in demandas]
    referencia = tasa_nivelada(demandas, dias, reservas, p['initial'])
    tasa_base = int(referencia * base)
    inicial = arriba(max(0, demandas[0] + reservas[0] - p['initial']) * p['time']
                     / (dias[0] * p['shift']))
    resultados = {}
    for nombre in PLANES:
        stock = p['initial']
        personal_anterior = inicial
        tasa_mixta = 0
        detalle = []
        for i, (mes, demanda, dias_mes, reserva) in enumerate(zip(meses, demandas, dias, reservas)):
            capacidad_persona = dias_mes * p['shift']
            necesario = max(0, demanda + reserva - stock)
            if nombre == "Mixto" and i % 3 == 0:
                tasa_mixta = tasa_nivelada(demandas[i:i+3], dias[i:i+3], reservas[i:i+3], stock)
            produccion = {
                "Persecución": necesario,
                "Nivelación": referencia * dias_mes,
                "Subcontratación": tasa_base * dias_mes,
                "Tiempo extra": tasa_base * dias_mes,
                "Mixto": tasa_mixta * dias_mes,
            }[nombre]
            horas = produccion * p['time']
            operarios = arriba(horas / capacidad_persona)
            if nombre == "Mixto":
                operarios = arriba(tasa_mixta * p['time'] / p['shift'])
            faltante = max(0, necesario - produccion)
            extra = faltante if nombre == "Tiempo extra" else 0
            externo = faltante if nombre == "Subcontratación" else 0
            # El Excel expresa la tarifa marginal por día. Se cobran días equivalentes completos.
            dias_externos = arriba(externo * p['time'] / p['shift'])
            ingreso = produccion + extra + externo
            cierre = stock + ingreso - demanda
            costos = {
                "Materiales": ingreso * p['material'],
                "Mano de obra": horas * p['regular'],
                "Contratación": max(0, operarios - personal_anterior) * p['hire'],
                "Despido": max(0, personal_anterior - operarios) * p['fire'],
                "Inventario": cierre * p['stock'],
                "Servicio externo": dias_externos * p['external'],
                "Costo extra": extra * p['time'] * p['overtime'],
            }
            detalle.append({"Mes": mes, "Inventario inicial": stock, "Demanda": demanda,
                            "Reserva": reserva, "Regular": produccion, "Extra": extra,
                            "Externo": externo, "Inventario final": cierre, "Operarios": operarios,
                            **costos, "Total S/": round(sum(costos.values()), 2)})
            stock, personal_anterior = cierre, operarios
        resultados[nombre] = detalle
    return resultados


def pmp(meses, productos, plan):
    """Separa producción interna y externa y conserva los totales mensuales."""
    filas = []
    for i, mes in enumerate(meses):
        demanda = [p[i] for p in productos]
        internos = repartir(plan[i]['Regular'] + plan[i]['Extra'], demanda)
        externos = repartir(plan[i]['Externo'], demanda)
        for j, producto in enumerate(PRODUCTOS):
            for k, (ventas, fabrica, terceros) in enumerate(zip(
                repartir(demanda[j], [1]*4), repartir(internos[j], [1]*4),
                repartir(externos[j], [1]*4)
            )):
                filas.append(dict(Semana=4*i+k+1, Mes=mes, Producto=producto,
                                  Demanda=ventas, Producción=fabrica, Externo=terceros))
    return filas


def mrp(programa, maestro, recetas, subreceta):
    """Calcula necesidades netas, recepción y lanzamiento por plazo."""
    D = lambda x: Decimal(str(x))
    semanas = max(f['Semana'] for f in programa)
    brutos = defaultdict(lambda: [Decimal(0)] * semanas)
    lanzamientos = {}
    filas = []
    for f in programa:
        for codigo, uso in recetas[PRODUCTOS.index(f['Producto'])].items():
            brutos[codigo][f['Semana']-1] += D(f['Producción']) * D(uso)
    for codigo, nombre, unidad, stock, reserva, plazo, lote, _ in maestro:
        stock, reserva = D(stock), D(reserva)
        if codigo in subreceta:
            for semana, cantidad in lanzamientos['A001'].items():
                if semana >= 1:
                    brutos[codigo][semana-1] += cantidad * D(subreceta[codigo])
        emisiones = defaultdict(Decimal)
        registros = []
        for semana, consumo in enumerate(brutos[codigo], 1):
            neto = max(Decimal(0), consumo + reserva - stock)
            recepcion = neto
            if lote != "LXL":
                recepcion = (neto / D(lote)).to_integral_value(rounding=ROUND_CEILING) * D(lote)
            stock += recepcion - consumo
            if recepcion:
                emisiones[semana-plazo] += recepcion
            registros.append((semana, consumo, neto, recepcion, stock))
        lanzamientos[codigo] = emisiones
        for semana, cantidad in sorted(emisiones.items()):
            if semana <= 0:
                registros.insert(0, (semana, 0, 0, 0, None))
        for semana, consumo, neto, recepcion, saldo in registros:
            filas.append(dict(Semana=semana, Código=codigo, Material=nombre.strip(), Unidad=unidad,
                              Bruto=float(consumo), Neto=float(neto), Recepción=float(recepcion),
                              Lanzamiento=float(emisiones.get(semana, 0)),
                              Saldo=float(saldo) if saldo is not None else None))
    return filas


def capacidad(programa, materiales, datos):
    cantidades = defaultdict(float)
    for f in materiales:
        cantidades[f['Semana'], f['Código']] += f['Lanzamiento']
    for f in programa:
        cantidades[f['Semana'], None] += f['Producción']
    filas = []
    for semana in sorted({s for s, _ in cantidades}):
        for j, horas in enumerate(datos['capacity']):
            requeridas = sum(cantidades[semana, codigo] * (ruta[j+1] or 0)
                             for codigo, ruta in zip(MAPA_RUTA, datos['routes'])) / 60
            recurso = "Personal" if j % 2 == 0 else "Equipo"
            filas.append(dict(Semana=semana, Centro=datos['stations'][j//2],
                              Recurso=recurso, Requeridas=round(requeridas, 4), Disponibles=horas,
                              Déficit=round(max(0, requeridas-horas), 4)))
    return filas


def drp(programa, porcentaje, plazo):
    filas = []
    for f in programa:
        # Los restos impares alternan entre los dos locales cuando el reparto es 50/50.
        pesos = [porcentaje, 100-porcentaje]
        if f['Semana'] % 2:
            sur, norte = repartir(f['Demanda'], pesos[::-1])
            local1, local2 = norte, sur
        else:
            local1, local2 = repartir(f['Demanda'], pesos)
        filas.append({"Producto": f['Producto'], "Semana de entrega": f['Semana'],
                      "Local 1": local1, "Local 2": local2, "Total": local1+local2,
                      "Semana de despacho": f['Semana']-plazo})
    return filas
