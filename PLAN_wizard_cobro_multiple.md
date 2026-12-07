# Plan: Wizard de Cobro Múltiple (estilo POS) para órdenes de venta

> Propuesta armada el 2026-12-03. Pendiente de retomar: decidir y arrancar F1.

## 1. Objetivo

Un wizard igual de espíritu que **"Link MP Múltiple"** pero para cobrar en caja: se
seleccionan una o varias órdenes, se van **agregando líneas de medios de pago**
(Efectivo, MP Point, MP QR, Cuenta Corriente) con su importe — como la pantalla de
cobro del POS de Odoo — y al confirmar, el sistema **confirma cada orden, emite su
factura y registra el cobro con todos los medios**. No genera links.

## 2. Dónde se apoya (lo que ya existe y se reutiliza)

| Pieza existente | Se reutiliza para |
|---|---|
| `sale.order.mp.link.wizard` + su vista (scan_qr) | Estructura del wizard, botón de lista, validación de órdenes (`_mp_link_validate_orders`: mismo cliente/compañía/moneda, estados sent/sale, no pagos) |
| `pay_multiple(moves, journal, monto)` (scan_qr) | Registro de cada medio síncrono (crea `account.payment.group` + payment + concilia) |
| Flujo QR (`_mp_qr_start`, `payment.qr.wizard`, `CHECK ORDER`) | Generar el QR **por el monto de la línea** y esperar la acreditación |
| Flujo Point (`create_order` + IPN `/mercadopago_point_payment`) | Disparar el cobro al terminal por el monto de la línea |
| `payment_status_in_sale`, caja (`cashbox_session`) | Verificación de no-duplicados y asignación del efectivo a la caja abierta |

## 3. Modelo de datos (2 transients, igual que el link wizard)

```
sale.order.payment.wizard
  sale_ids          (m2m, domain: sent/sale, no pagos)
  state             draft → charging (esperando QR/Point) → paid
  currency_id, amount_total, amount_due   (compute sobre las órdenes)
  payment_line_ids  (o2m → línea)
  efectivo entregado / vuelto (si efectivo > total)

sale.order.payment.line
  wizard_id
  method            efectivo | mp_qr | mp_point | cta_cte
  journal_id        (del sale.order.type de cada medio, como hoy)
  amount            (la parte que cubre ese medio)
  status            pending → charging → done | failed
  transaction_id    (para QR/Point: la payment.transaction en curso)
  payment_group_id  (para efectivo/cta_cte)
```

## 4. Flujo en pantalla

1. **Apertura**: botón "Cobrar Múltiple" en el header de las listas (igual que
   "Link MP Múltiple"), o desde el pedido. Muestra órdenes + total a cobrar.
2. **Agregar medios**: botones tipo POS — `EFECTIVO` / `MP POINT` / `MP QR` /
   `CUENTA CORRIENTE`. Cada línea muestra método + monto + estado. Card lateral:
   **Restante** y **Vuelto**.
3. **Confirmar**: valida `Σ líneas (+ vuelto) = total a cobrar` (tolerancia de
   redondeo).
4. **Ejecución por medio**:
   - *Efectivo / CTACTE*: directo al payment group (síncrono).
   - *MP QR*: crea una transacción pendiente **por el monto de la línea** y
     muestra el QR adentro del wizard; el wizard pasa a `charging` con botón
     "Verificar".
   - *MP Point*: dispara el terminal y espera el IPN; misma mecánica de espera.
5. **Post-cobranza** (cuando TODOS los medios asíncronos acreditan): confirmar
   cada orden → factura por orden → un `account.payment.group` con los pagos de
   todos los medios conciliados con esas facturas → aviso al canal de caja.

## 5. Decisión de diseño clave — orden de operaciones

**Recomendada: variante A ("cobrar antes de facturar")**, el patrón ya probado del
flujo QR: el presupuesto queda en draft y la facturación ocurre **recién cuando
todos los medios asíncronos quedan acreditados**. Si el terminal o el QR fallan,
se quita la línea y se rearma el cobro — nada queda facturado a medio camino.

La variante B (facturar primero, cobrar después) es más simple pero puede dejar
facturas parcialmente cobradas si un medio falla — evitable pero feo en caja.

## 6. Punto de riesgo principal a resolver en F2/F3

Hoy el **enganche del proveedor QR** (`_mp_qr_confirm_and_invoice`) factura el
pedido **ni bien se acredita ese QR**. Con el wizard, el QR puede ser solo *una
parte* del cobro (efectivo ya registrado + Point pendiente). Hace falta que las
transacciones creadas **desde el wizard** no disparen la facturación automática
del enganche, sino que la coordinación la haga el wizard cuando todas las líneas
están `done`. Es un mini-cambio acotado (flag de contexto en la tx) pero es el
punto que más cuidado requiere.

## 7. Casos borde a cubrir

- Pedido parcialmente pagado → wizard toma `amount_due` como total a cobrar.
- Vuelto: si efectivo entregado > total, el vuelto se muestra y no se registra
  como cobro.
- Máx. un medio asíncrono activo por vez (QR y Point no corren en paralelo) — se
  pueden agregar secuencialmente.
- IPN tardío de un QR fuera del wizard → debe encontrar las órdenes y respetar la
  coordinación del wizard (no facturar doble).
- Sin QR pendiente duplicado: regenerar cancela la tx previa, como hace hoy
  `_mp_qr_start`.
- Nota sobre links (ya implementado, referencia): el link queda consumido al
  registrarse el primer pago (`used`/`payment_id_used` en history); un cobro
  duplicado posterior queda solo en MP y se maneja manualmente (NO se reembolsa
  automático, decisión del 2026-12-02).

## 8. Fases de implementación

1. **F1 (base síncrona)**: wizard + líneas + Efectivo/CTACTE + facturación y
   cobro al confirmar. Menor riesgo, entregable rápido.
2. **F2 (MP QR)**: línea QR → tx por monto parcial + QR en el wizard +
   coordinación de la post-cobranza (incluye el cambio del enganche del punto 6).
3. **F3 (MP Point)**: línea Point → terminal + espera de IPN.

## 9. Pendientes al retomar

- Confirmar variante A vs B (recomendada A).
- Confirmar si se incluyen otros medios (p.ej. Transferencia).
- Módulo nuevo vs extender scan_qr (sugerencia: módulo nuevo
  `sale_order_multi_payment` que dependa de scan_qr, para no agrandar más
  sale_order.py).
