# Pizza Pronto | Gestión estratégica de operaciones

Aplicación en Python y Streamlit para simular la demanda de pizza hawaiana y americana, comparar estrategias de producción y revisar materiales, carga y distribución.

## Ejecutar

Descomprime el ZIP y abre una terminal en la carpeta `Pizza_Pronto_Python`. Con Python 3.12 ejecuta:

```bash
python3 -m pip install -r requirements.txt
python3 -m streamlit run app.py
```

En Windows puedes usar `py` en lugar de `python3`. La aplicación se abre en el navegador. Mantén `app.py`, `modelo.py` y `datos.json` en la misma carpeta. La primera instalación necesita internet.

## Demostración

1. En **Resumen**, confirma la demanda inicial de 5,380 pizzas y cambia enero de 244 a 444 pizzas hawaianas. La demanda anual pasa a 5,580.
2. En **Planes PAP**, compara los cinco costos y selecciona una estrategia en la barra lateral.
3. Examina el programa semanal, el material mozzarella y los déficits de capacidad para el plan elegido.
4. En **Distribución DRP**, cambia el reparto entre locales y el plazo de despacho.
5. Descarga las tablas de cálculo en Excel desde la barra lateral.

Las ediciones de demanda duran mientras se mantiene abierta la sesión. El Excel descargado conserva los resultados del escenario.

## Datos y criterios del modelo

- El caso usa la demanda mensual de ambos productos y los costos de la hoja PAP, los historiales de PRONOSTICOS, el maestro, las recetas BOM, los tiempos y capacidades de MRP 2 Pizza y los registros comerciales del archivo original. Los valores incorporados están en `datos.json`. La app funciona sin el Excel original ni sus vínculos externos.
- El PAP usa el total en pizzas de ambos productos. El bloque de alternativas del Excel usa una demanda ponderada de 2,696 y convenciones de costo diferentes. Por eso los costos de esta aplicación corresponden al modelo aquí descrito.
- Los cinco planes incluyen materiales, horas productivas, movimientos de personal e inventario según corresponda. El costo externo se aplica como recargo marginal por día equivalente completo. La alternativa de horas extra cubre las brechas y la app reporta el déficit por centro de trabajo para evaluar su factibilidad.
- Nivelación usa una tasa diaria anual mínima que cubre demanda y reserva. El plan mixto usa una tasa diaria por trimestre y recalcula al inicio del siguiente. La producción e inventario se planifican a nivel agregado. El PMP reparte la producción por producto y semana conservando las cantidades mensuales.
- Cada mes se representa con cuatro semanas de planificación, tal como en los bloques semanales del caso. El MRP consolida insumos compartidos, planifica los subcomponentes a partir de la masa y muestra lanzamientos anteriores a la primera semana cuando corresponde.
- El CRP usa las rutas disponibles en el caso y las aplica a ambos productos. El DRP distribuye la demanda entre dos locales con un porcentaje configurable, sin stock inicial local. El pronóstico histórico se muestra por separado de la demanda editable con la que inicia el PAP.
