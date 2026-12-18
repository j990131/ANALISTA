"""
recalc_estacionalidad.py — Estacionalidad y segmento de cliente REALES desde el export SICAR.

Uso:
    python recalc_estacionalidad.py <carpeta_export> <salida.xlsx> [--escribir-calendario]

<carpeta_export> contiene los TSV de exportar_sicar.ps1:
    <TIENDA>_01_venta_mensual_sku_segmento.tsv   (obligatorio)
    <TIENDA>_02_clientes_segmentados.tsv         (opcional)
--escribir-calendario  guarda calendario_real.json junto a clasif.py; build.py lo usará
                       en lugar del calendario supuesto (Calendario_Temporadas / Plan).
"""
import sys, os, glob, json, re
import pandas as pd, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from clasif import clasificar, FAM_TEMP, TEMPORADA, MESES
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.utils import get_column_letter as L

TIENDAS = ["TIJ","OTAY","RTO","TKT","REDES","MXL","CUES"]
SEG_CLI = ["ESTUDIANTE","CLINICA","DOCTOR","MOSTRADOR"]
UMBRAL_ALTA, UMBRAL_BAJA = 1.15, 0.85      # índice estacional → nivel 3 / 1

# ---------------------------------------------------------------- carga
def leer_tsv(path):
    for enc in ("utf-8", "latin-1"):
        try:
            return pd.read_csv(path, sep="\t", quoting=3, na_values=["NULL"], keep_default_na=False,
                               encoding=enc, dtype={"clave": str})
        except UnicodeDecodeError:
            continue
    raise ValueError(f"No se pudo leer {path}")

def cargar(carpeta):
    f01 = sorted(glob.glob(os.path.join(carpeta, "*_01_venta_mensual_sku_segmento.tsv")))
    if not f01: sys.exit(f"No hay *_01_venta_mensual_sku_segmento.tsv en {carpeta}")
    v = pd.concat([leer_tsv(f) for f in f01], ignore_index=True)
    num = ["anio","mes","uds","importe_sin_iva","costo","utilidad","tickets","clientes"]
    v[num] = v[num].apply(pd.to_numeric, errors="coerce").fillna(0)
    v[["anio","mes"]] = v[["anio","mes"]].astype(int)
    for c in ["clave","descripcion","departamento","categoria","segmento_cliente","grupo_cliente","tienda"]:
        v[c] = v[c].fillna("").astype(str).str.strip()
    f02 = sorted(glob.glob(os.path.join(carpeta, "*_02_clientes_segmentados.tsv")))
    cli = pd.concat([leer_tsv(f) for f in f02], ignore_index=True) if f02 else pd.DataFrame()
    return v, cli

# ---------------------------------------------------------------- análisis
def preparar(v):
    # Clasificación de producto con las MISMAS reglas del workbook principal
    k = v[["categoria","descripcion"]].drop_duplicates()
    k[["familia","segmento_producto","seg2"]] = k.apply(lambda r: clasificar(r.categoria, r.descripcion), axis=1, result_type="expand")
    v = v.merge(k, on=["categoria","descripcion"], how="left")
    v["periodo"] = v.anio * 100 + v.mes
    # Años completos por tienda (12 meses con venta) → base del índice estacional
    meses_x_anio = v.groupby(["tienda","anio"]).mes.nunique()
    completos = meses_x_anio[meses_x_anio == 12].reset_index()[["tienda","anio"]]
    completos["completo"] = 1
    v = v.merge(completos, on=["tienda","anio"], how="left").fillna({"completo": 0})
    v["completo"] = v.completo.astype(int)
    return v

def indice(df, by):
    """Índice estacional = promedio por año de (venta mes / venta mensual media del año). 1.0 = mes promedio."""
    d = df[df.completo == 1]
    if d.empty: return pd.DataFrame()
    g = d.groupby(by + ["anio","mes"]).uds.sum().unstack("mes").reindex(columns=range(1, 13)).fillna(0)
    g = g.div(g.mean(axis=1).replace(0, np.nan), axis=0)
    return g.groupby(level=by).mean()

def nivel(ix):
    return [3 if x >= UMBRAL_ALTA else (1 if x <= UMBRAL_BAJA else 2) for x in ix]

# ---------------------------------------------------------------- workbook
F = "Arial"; HF = Font(name=F, bold=True, color="FFFFFF"); BF = Font(name=F); BOLD = Font(name=F, bold=True)
HFILL = PatternFill("solid", fgColor="1F3864"); SUB = PatternFill("solid", fgColor="D9E1F2")
thin = Side(style="thin", color="BFBFBF"); BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
NUM = '#,##0;(#,##0);"-"'; MXN = '$#,##0;($#,##0);"-"'; PCT = '0.0%;(0.0%);"-"'; IX = '0.00'
def header(ws, row, vals, col=1):
    for i, t in enumerate(vals):
        c = ws.cell(row=row, column=col+i, value=t); c.font = HF; c.fill = HFILL; c.border = BOX
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
def title(ws, t, s=None):
    ws["A1"] = t; ws["A1"].font = Font(name=F, bold=True, size=14, color="1F3864")
    if s: ws["A2"] = s; ws["A2"].font = Font(name=F, italic=True, color="595959")
def heat(ws, ref, lo=0.6, hi=1.6):
    ws.conditional_formatting.add(ref, ColorScaleRule(start_type="num", start_value=lo, start_color="9BC2E6",
        mid_type="num", mid_value=1, mid_color="FFFFFF", end_type="num", end_value=hi, end_color="F4B183"))
def widths(ws, ws_w):
    for i, w in enumerate(ws_w, 1): ws.column_dimensions[L(i)].width = w

def construir(v, cli, out):
    wb = Workbook()
    tiendas = [t for t in TIENDAS if t in set(v.tienda)] + sorted(set(v.tienda) - set(TIENDAS))
    pmin, pmax = v.periodo.min(), v.periodo.max()

    # ===== Base_Mensual (datos para SUMIFS) =====
    base = (v.groupby(["tienda","anio","mes","completo","segmento_cliente","segmento_producto","familia"])
              [["uds","importe_sin_iva","utilidad","tickets"]].sum().reset_index())
    wsb = wb.active; wsb.title = "Base_Mensual"
    title(wsb, "Base mensual agregada (export SICAR)", f"Periodo {pmin//100}-{pmin%100:02d} a {pmax//100}-{pmax%100:02d}. completo=1 → año con 12 meses de venta en esa tienda.")
    cols = list(base.columns); header(wsb, 4, [c.upper() for c in cols])
    for i, row in enumerate(base.itertuples(index=False), 5):
        for j, x in enumerate(row, 1):
            wsb.cell(row=i, column=j, value=(x.item() if hasattr(x, "item") else x))
    B0, BN = 5, 4 + len(base)
    for r in wsb.iter_rows(min_row=B0, max_row=BN, min_col=8, max_col=11):
        for c in r: c.number_format = NUM
    widths(wsb, [8,7,5,9,14,16,36,11,13,12,9]); wsb.freeze_panes = "A5"; wsb.auto_filter.ref = f"A4:{L(len(cols))}{BN}"
    def R(col): i = cols.index(col) + 1; return f"Base_Mensual!${L(i)}${B0}:${L(i)}${BN}"

    # ===== Resumen: segmento CLIENTE × tienda (fórmulas) =====
    ws = wb.create_sheet("Resumen_Real", 0)
    ult12 = sorted(v.periodo.unique())[-12:]
    title(ws, "Venta real por segmento de CLIENTE y tienda – últimos 12 meses cerrados",
          f"Ventana: {ult12[0]//100}-{ult12[0]%100:02d} a {ult12[-1]//100}-{ult12[-1]%100:02d}. Fórmulas SUMIFS sobre Base_Mensual (columna AAAAMM auxiliar).")
    # columna auxiliar periodo en Base_Mensual
    pc = len(cols) + 1; wsb.cell(row=4, column=pc, value="PERIODO").font = HF; wsb.cell(row=4, column=pc).fill = HFILL
    for i in range(B0, BN + 1): wsb.cell(row=i, column=pc, value=f"=B{i}*100+C{i}")
    PER = f"Base_Mensual!${L(pc)}${B0}:${L(pc)}${BN}"
    ws["K3"], ws["L3"] = "Desde (AAAAMM)", ult12[0]; ws["K4"], ws["L4"] = "Hasta (AAAAMM)", ult12[-1]
    for c in ("L3","L4"): ws[c].font = Font(name=F, color="0000FF"); ws[c].fill = PatternFill("solid", fgColor="FFFF00")
    ws["K5"] = "← edita la ventana"; ws["K5"].font = Font(name=F, italic=True, color="595959")
    def bloque(r0, titulo, metrica, fmt):
        ws.cell(row=r0, column=1, value=titulo).font = BOLD
        header(ws, r0+1, ["SEGMENTO CLIENTE"] + tiendas + ["TOTAL"])
        for k, s in enumerate(SEG_CLI):
            rr = r0 + 2 + k; ws.cell(row=rr, column=1, value=s).font = BF
            for j, t in enumerate(tiendas):
                ws.cell(row=rr, column=2+j, value=f'=SUMIFS({R(metrica)},{R("segmento_cliente")},$A{rr},{R("tienda")},"{t}",{PER},">="&$L$3,{PER},"<="&$L$4)').number_format = fmt
            ws.cell(row=rr, column=2+len(tiendas), value=f"=SUM(B{rr}:{L(1+len(tiendas))}{rr})").number_format = fmt
        rt = r0 + 2 + len(SEG_CLI); ws.cell(row=rt, column=1, value="TOTAL").font = BOLD
        for j in range(2, 3+len(tiendas)):
            c = ws.cell(row=rt, column=j, value=f"=SUM({L(j)}{r0+2}:{L(j)}{rt-1})"); c.number_format = fmt; c.font = BOLD; c.fill = SUB
        return r0 + 2, rt
    i0, it = bloque(7, "Importe sin IVA ($)", "importe_sin_iva", MXN)
    u0, ut = bloque(it + 2, "Unidades", "uds", NUM)
    g0, gt = bloque(ut + 2, "Utilidad ($)", "utilidad", MXN)
    r = gt + 2; ws.cell(row=r, column=1, value="Mix % del importe (dentro de cada tienda)").font = BOLD
    header(ws, r+1, ["SEGMENTO CLIENTE"] + tiendas + ["TOTAL"])
    for k in range(len(SEG_CLI)):
        rr = r + 2 + k; ws.cell(row=rr, column=1, value=f"=A{i0+k}").font = BF
        for j in range(2, 3+len(tiendas)):
            ws.cell(row=rr, column=j, value=f'=IF({L(j)}${it}=0,"",{L(j)}{i0+k}/{L(j)}${it})').number_format = PCT
    ws.conditional_formatting.add(f"B{r+2}:{L(2+len(tiendas))}{r+1+len(SEG_CLI)}", ColorScaleRule(start_type="num", start_value=0, start_color="FFFFFF", end_type="num", end_value=0.7, end_color="5B9BD5"))
    r = r + 2 + len(SEG_CLI) + 1
    ws.cell(row=r, column=1, value="Margen % por segmento").font = BOLD
    header(ws, r+1, ["SEGMENTO CLIENTE"] + tiendas + ["TOTAL"])
    for k in range(len(SEG_CLI) + 1):
        rr = r + 2 + k; ws.cell(row=rr, column=1, value=f"=A{i0+k}").font = BF
        for j in range(2, 3+len(tiendas)):
            ws.cell(row=rr, column=j, value=f'=IF({L(j)}{i0+k}=0,"",{L(j)}{g0+k}/{L(j)}{i0+k})').number_format = PCT
    r = r + 3 + len(SEG_CLI) + 1
    ws.cell(row=r, column=1, value="Calidad del dato: si MOSTRADOR > 40% del importe, el segmento real solo representa a clientes registrados.").font = Font(name=F, italic=True, color="C00000")
    widths(ws, [22] + [12]*len(tiendas) + [13, 2, 16, 10])

    # ===== Producto vs Cliente (validación de reglas) =====
    ws2 = wb.create_sheet("Producto_vs_Cliente")
    title(ws2, "¿Quién compra realmente cada segmento de producto? (importe, últimos 12 meses)",
          "Filas = segmento asignado por reglas al PRODUCTO (workbook principal). Columnas = segmento real del CLIENTE. % por fila.")
    segp = ["ESTUDIANTE","CLÍNICA","DOCTOR","BAJA","NO PRODUCTO"]
    header(ws2, 4, ["SEGMENTO PRODUCTO"] + SEG_CLI + ["TOTAL"] + [f"% {s}" for s in SEG_CLI] + ["% acierto (excl. mostrador)"])
    mapa = {"ESTUDIANTE":"ESTUDIANTE","CLÍNICA":"CLINICA","DOCTOR":"DOCTOR"}
    for k, sp in enumerate(segp):
        rr = 5 + k; ws2.cell(row=rr, column=1, value=sp).font = BF
        for j, sc in enumerate(SEG_CLI):
            ws2.cell(row=rr, column=2+j, value=f'=SUMIFS({R("importe_sin_iva")},{R("segmento_producto")},$A{rr},{R("segmento_cliente")},"{sc}",{PER},">="&Resumen_Real!$L$3,{PER},"<="&Resumen_Real!$L$4)').number_format = MXN
        ws2.cell(row=rr, column=6, value=f"=SUM(B{rr}:E{rr})").number_format = MXN
        for j in range(4):
            ws2.cell(row=rr, column=7+j, value=f'=IF($F{rr}=0,"",{L(2+j)}{rr}/$F{rr})').number_format = PCT
        if sp in mapa:
            col = L(2 + SEG_CLI.index(mapa[sp]))
            ws2.cell(row=rr, column=11, value=f'=IF(SUM(B{rr}:D{rr})=0,"",{col}{rr}/SUM(B{rr}:D{rr}))').number_format = PCT
    ws2.conditional_formatting.add("G5:J9", ColorScaleRule(start_type="num", start_value=0, start_color="FFFFFF", end_type="num", end_value=0.8, end_color="5B9BD5"))
    ws2.cell(row=11, column=1, value="Lectura: '% acierto' = qué parte de la venta a clientes identificados cae en el segmento que la regla supone. <50% → revisar reglas de esa familia (Familia_vs_Cliente).").font = Font(name=F, italic=True, color="595959")
    # Familia × cliente
    ws2.cell(row=13, column=1, value="Detalle por familia").font = BOLD
    header(ws2, 14, ["FAMILIA","SEGMENTO PRODUCTO"] + SEG_CLI + ["TOTAL"] + [f"% {s}" for s in SEG_CLI] + ["CLIENTE DOMINANTE (excl. mostrador)"])
    fams = v.groupby(["familia","segmento_producto"]).importe_sin_iva.sum().sort_values(ascending=False).reset_index()
    for k, f in enumerate(fams.itertuples(), 15):
        ws2.cell(row=k, column=1, value=f.familia).font = BF; ws2.cell(row=k, column=2, value=f.segmento_producto).font = BF
        for j, sc in enumerate(SEG_CLI):
            ws2.cell(row=k, column=3+j, value=f'=SUMIFS({R("importe_sin_iva")},{R("familia")},$A{k},{R("segmento_cliente")},"{sc}",{PER},">="&Resumen_Real!$L$3,{PER},"<="&Resumen_Real!$L$4)').number_format = MXN
        ws2.cell(row=k, column=7, value=f"=SUM(C{k}:F{k})").number_format = MXN
        for j in range(4):
            ws2.cell(row=k, column=8+j, value=f'=IF($G{k}=0,"",{L(3+j)}{k}/$G{k})').number_format = PCT
        ws2.cell(row=k, column=12, value=f'=IF(SUM(C{k}:E{k})=0,"",INDEX($C$14:$E$14,MATCH(MAX(C{k}:E{k}),C{k}:E{k},0)))')
    ws2.conditional_formatting.add(f"H15:K{14+len(fams)}", ColorScaleRule(start_type="num", start_value=0, start_color="FFFFFF", end_type="num", end_value=0.8, end_color="5B9BD5"))
    widths(ws2, [36,16,13,13,13,13,13,10,10,10,10,22])

    # ===== Índice estacional real =====
    ws3 = wb.create_sheet("Indice_Estacional")
    title(ws3, "Índice estacional REAL por familia (1.00 = mes promedio)",
          f"Solo años completos (12 meses) por tienda. ≥{UMBRAL_ALTA} = ALTA (3), ≤{UMBRAL_BAJA} = BAJA (1). Base: unidades, todas las tiendas.")
    ixf = indice(v, ["familia"])
    ixs = indice(v, ["segmento_cliente"])
    calendario = {}
    r = 4
    if ixf.empty:
        ws3.cell(row=r, column=1, value="Sin años completos en el export: amplía @desde a ≥ 24 meses atrás.").font = Font(name=F, bold=True, color="C00000")
    else:
        ws3.cell(row=r, column=1, value="Por segmento de CLIENTE").font = BOLD; r += 1
        header(ws3, r, ["SEGMENTO CLIENTE"] + MESES + ["MESES PICO REAL"]); r += 1; s0 = r
        for s, row in ixs.iterrows():
            ws3.cell(row=r, column=1, value=s).font = BF
            for j, x in enumerate(row.values): ws3.cell(row=r, column=2+j, value=round(float(x), 3)).number_format = IX
            ws3.cell(row=r, column=14, value=", ".join(m for m, n in zip(MESES, nivel(row.values)) if n == 3)).font = BF
            r += 1
        heat(ws3, f"B{s0}:M{r-1}"); r += 1
        ws3.cell(row=r, column=1, value="Por FAMILIA (comparado con el calendario supuesto)").font = BOLD; r += 1
        header(ws3, r, ["FAMILIA"] + MESES + ["MESES PICO REAL","MESES PICO SUPUESTO","COINCIDENCIA PICOS","UDS AÑOS COMPLETOS"]); r += 1; f0 = r
        vol = v[v.completo == 1].groupby("familia").uds.sum()
        for fam, row in ixf.loc[vol.sort_values(ascending=False).index.intersection(ixf.index)].iterrows():
            niv = nivel(row.values)
            sup = FAM_TEMP.get(fam, (None, ""))[0]
            real_p = {m for m, n in zip(MESES, niv) if n == 3}
            sup_p = {m for m, n in zip(MESES, sup) if n == 3} if sup else set()
            coinc = len(real_p & sup_p) / len(real_p | sup_p) if (real_p | sup_p) else 1.0
            ws3.cell(row=r, column=1, value=fam).font = BF
            for j, x in enumerate(row.values): ws3.cell(row=r, column=2+j, value=round(float(x), 3)).number_format = IX
            ws3.cell(row=r, column=14, value=", ".join(m for m in MESES if m in real_p))
            ws3.cell(row=r, column=15, value=", ".join(m for m in MESES if m in sup_p))
            ws3.cell(row=r, column=16, value=coinc).number_format = PCT
            ws3.cell(row=r, column=17, value=float(vol.get(fam, 0))).number_format = NUM
            for cc in (14, 15): ws3.cell(row=r, column=cc).font = BF
            calendario[fam] = {"niveles": niv, "indice": [round(float(x), 3) for x in row.values],
                               "motivo": "REAL SICAR – picos: " + (", ".join(m for m in MESES if m in real_p) or "sin pico marcado")}
            r += 1
        heat(ws3, f"B{f0}:M{r-1}")
        ws3.conditional_formatting.add(f"P{f0}:P{r-1}", ColorScaleRule(start_type="num", start_value=0, start_color="F8696B", mid_type="num", mid_value=0.5, mid_color="FFEB84", end_type="num", end_value=1, end_color="63BE7B"))
        r += 1
        ws3.cell(row=r, column=1, value="COINCIDENCIA = |picos reales ∩ supuestos| / |picos reales ∪ supuestos|. <50% → el calendario supuesto estaba mal para esa familia.").font = Font(name=F, italic=True, color="595959")
        # Por tienda × segmento cliente
        r += 2; ws3.cell(row=r, column=1, value="Por TIENDA y segmento de cliente").font = BOLD; r += 1
        header(ws3, r, ["TIENDA","SEGMENTO CLIENTE"] + MESES + ["MESES PICO"]); r += 1; t0 = r
        ixt = indice(v, ["tienda","segmento_cliente"])
        for (t, s), row in ixt.iterrows():
            ws3.cell(row=r, column=1, value=t).font = BF; ws3.cell(row=r, column=2, value=s).font = BF
            for j, x in enumerate(row.values): ws3.cell(row=r, column=3+j, value=round(float(x), 3)).number_format = IX
            ws3.cell(row=r, column=15, value=", ".join(m for m, n in zip(MESES, nivel(row.values)) if n == 3)).font = BF
            r += 1
        heat(ws3, f"C{t0}:N{r-1}")
    widths(ws3, [36] + [7]*12 + [22,22,12,14]); ws3.column_dimensions["B"].width = 9

    # ===== Pronóstico próxima temporada (Ene–Feb siguiente) =====
    ws4 = wb.create_sheet("Pronostico_Temporada")
    ult = int(v.periodo.max()); ya, ma = ult // 100, ult % 100
    prox = ya + 1 if ma >= 3 else ya           # próximo Ene–Feb
    base_y = prox - 1
    title(ws4, f"Pronóstico Ene–Feb {prox} por SKU y tienda (regreso a clases)",
          f"Pronóstico = uds Ene–Feb {base_y} × (1 + tendencia YoY de la tienda, últimos 3 meses cerrados). Tendencia editable (amarillo).")
    # tendencia por tienda: últimos 3 meses vs mismos meses año anterior
    last3 = sorted(v.periodo.unique())[-3:]
    prev3 = [p - 100 for p in last3]
    tnd = {}
    for t in tiendas:
        a = v[(v.tienda == t) & v.periodo.isin(last3)].uds.sum(); b = v[(v.tienda == t) & v.periodo.isin(prev3)].uds.sum()
        tnd[t] = (a / b - 1) if b else 0.0
    header(ws4, 4, ["TIENDA","TENDENCIA YoY (3m)"])
    trow = {}
    for k, t in enumerate(tiendas, 5):
        ws4.cell(row=k, column=1, value=t).font = BF
        c = ws4.cell(row=k, column=2, value=round(tnd[t], 4)); c.number_format = PCT; c.font = Font(name=F, color="0000FF"); c.fill = PatternFill("solid", fgColor="FFFF00")
        trow[t] = k
    ws4.cell(row=5 + len(tiendas), column=1, value=f"Meses usados: {', '.join(f'{p//100}-{p%100:02d}' for p in last3)} vs año anterior.").font = Font(name=F, italic=True, color="595959")
    h0 = 7 + len(tiendas)
    header(ws4, h0, ["TIENDA","CLAVE","DESCRIPCION","FAMILIA","SEGMENTO PRODUCTO","% VENTA A ESTUDIANTES",f"UDS ENE-FEB {base_y}","PRONÓSTICO UDS","STOCK ACTUAL (capturar)","A PEDIR"])
    ef = v[(v.anio == base_y) & v.mes.isin([1, 2])]
    agg = ef.groupby(["tienda","clave","descripcion","familia","segmento_producto"]).uds.sum().reset_index()
    est = ef[ef.segmento_cliente == "ESTUDIANTE"].groupby(["tienda","clave"]).uds.sum()
    agg["pct_est"] = [est.get((t, c), 0) / u if u else 0 for t, c, u in zip(agg.tienda, agg.clave, agg.uds)]
    agg = agg[agg.uds > 0].sort_values(["tienda","uds"], ascending=[True, False])
    r = h0 + 1
    for x in agg.itertuples():
        vals = [x.tienda, x.clave, x.descripcion, x.familia, x.segmento_producto, x.pct_est, x.uds]
        for j, val in enumerate(vals, 1): ws4.cell(row=r, column=j, value=(val.item() if hasattr(val, "item") else val)).font = BF
        ws4.cell(row=r, column=6).number_format = PCT; ws4.cell(row=r, column=7).number_format = NUM
        ws4.cell(row=r, column=8, value=f"=ROUND(G{r}*(1+INDEX($B$5:$B${4+len(tiendas)},MATCH(A{r},$A$5:$A${4+len(tiendas)},0))),0)").number_format = NUM
        ws4.cell(row=r, column=9).fill = PatternFill("solid", fgColor="FFFF00")
        ws4.cell(row=r, column=10, value=f'=IF(I{r}="","",MAX(0,H{r}-I{r}))').number_format = NUM
        r += 1
    if r == h0 + 1:
        ws4.cell(row=r, column=1, value=f"Sin ventas Ene–Feb {base_y} en el export.").font = Font(name=F, bold=True, color="C00000")
    widths(ws4, [9,16,48,32,16,12,12,12,14,10]); ws4.freeze_panes = f"C{h0+1}"; ws4.auto_filter.ref = f"A{h0}:J{max(r-1, h0)}"

    # ===== Clientes =====
    if not cli.empty:
        ws5 = wb.create_sheet("Clientes")
        for c in ["tickets","venta_sin_iva","ticket_promedio","meses_con_compra"]: cli[c] = pd.to_numeric(cli[c], errors="coerce").fillna(0)
        title(ws5, "Clientes por segmento y tienda", "Top 25 por segmento (excl. mostrador) para auditar reglas. Corrige mal clasificados asignando grupocliente en SICAR.")
        header(ws5, 4, ["TIENDA","SEGMENTO","CLIENTES","VENTA SIN IVA","TICKET PROMEDIO","MESES CON COMPRA (PROM)"])
        rs = cli.groupby(["tienda","segmento_cliente"]).agg(n=("cli_id","nunique"), v=("venta_sin_iva","sum"), t=("tickets","sum"), m=("meses_con_compra","mean")).reset_index()
        r = 5
        for x in rs.itertuples():
            for j, val in enumerate([x.tienda, x.segmento_cliente, x.n, x.v, (x.v / x.t if x.t else 0), x.m], 1):
                ws5.cell(row=r, column=j, value=(val.item() if hasattr(val, "item") else val)).font = BF
            ws5.cell(row=r, column=3).number_format = NUM; ws5.cell(row=r, column=4).number_format = MXN; ws5.cell(row=r, column=5).number_format = MXN; ws5.cell(row=r, column=6).number_format = '0.0'
            r += 1
        r += 1; header(ws5, r, ["TIENDA","SEGMENTO","CLI_ID","NOMBRE","RFC","GRUPO","VENTA SIN IVA","TICKETS","MESES CON COMPRA"]); r += 1
        top = cli[cli.segmento_cliente != "MOSTRADOR"].sort_values("venta_sin_iva", ascending=False).groupby(["tienda","segmento_cliente"]).head(25)
        for x in top.sort_values(["tienda","segmento_cliente","venta_sin_iva"], ascending=[True, True, False]).itertuples():
            for j, val in enumerate([x.tienda, x.segmento_cliente, x.cli_id, x.nombre, x.rfc, x.grupo_cliente, x.venta_sin_iva, x.tickets, x.meses_con_compra], 1):
                ws5.cell(row=r, column=j, value=(val.item() if hasattr(val, "item") else val)).font = BF
            ws5.cell(row=r, column=7).number_format = MXN
            r += 1
        widths(ws5, [9,13,9,44,16,24,14,9,10])

    # ===== Notas =====
    ws6 = wb.create_sheet("Notas")
    title(ws6, "Metodología")
    notas = [
        ("Fuente", f"Export SICAR (queries analisis/sql/01 y 02), tiendas: {', '.join(tiendas)}. Periodo {pmin//100}-{pmin%100:02d} a {pmax//100}-{pmax%100:02d}."),
        ("Segmento cliente", "Real: grupocliente / RFC / razón social (ver analisis/sql/README.md)."),
        ("Segmento producto", "Reglas de analisis/scripts/clasif.py (las mismas del workbook principal)."),
        ("Índice estacional", "Para cada año completo: venta del mes / venta mensual promedio del año; luego promedio entre años. Elimina tendencia de crecimiento."),
        ("Niveles", f"Índice ≥ {UMBRAL_ALTA} → 3 (alta); ≤ {UMBRAL_BAJA} → 1 (baja); intermedio → 2."),
        ("Pronóstico", "Ingenuo estacional con ajuste de tendencia por tienda. Para SKUs con < 6 meses de venta o lanzamientos, ajustar manualmente."),
        ("Excluye", "Ventas canceladas, ventas por ajuste. No descuenta notas de crédito."),
    ]
    for i, (a, b) in enumerate(notas, 3):
        ws6.cell(row=i, column=1, value=a).font = BOLD; ws6.cell(row=i, column=2, value=b).font = BF
    widths(ws6, [22, 120])
    wb.save(out)
    return calendario

if __name__ == "__main__":
    if len(sys.argv) < 3: sys.exit(__doc__)
    v, cli = cargar(sys.argv[1])
    v = preparar(v)
    cal = construir(v, cli, sys.argv[2])
    print(f"ok: {len(v):,} filas, {v.tienda.nunique()} tiendas, {v.clave.nunique():,} SKUs, "
          f"años completos: {sorted(v[v.completo==1].anio.unique().tolist())}, familias con índice: {len(cal)}")
    if "--escribir-calendario" in sys.argv and cal:
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "calendario_real.json")
        with open(p, "w", encoding="utf-8") as f: json.dump(cal, f, ensure_ascii=False, indent=1)
        print("calendario_real.json escrito ->", p)
