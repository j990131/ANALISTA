import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd, numpy as np
from clasif import clasificar, temporada, MESES
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.formatting.rule import ColorScaleRule, CellIsRule
from openpyxl.utils import get_column_letter as L
# Uso: python build.py <salida.xlsx> <carpeta con radiografia.xlsx y stocks.xlsx exportados de Drive>
X = os.path.join(sys.argv[2], '')
OUT = sys.argv[1]
TIENDAS = [("TIJ","Tijuana"),("OTAY","Otay"),("RTO","Rosarito"),("TKT","Tecate"),("REDES","Redes / en línea"),("MXL","Mexicali"),("CUES","CUES")]
SEGS = ["ESTUDIANTE","CLÍNICA","DOCTOR","BAJA","NO PRODUCTO"]

# ---------- Carga ----------
p = pd.read_excel(X+"radiografia.xlsx", sheet_name='PLANTILLA PROV B-P.E CATEGORIA'); p.columns=[c.strip().upper() for c in p.columns]
st = pd.read_excel(X+"stocks.xlsx", header=4); st.columns = [str(c) for c in st.columns]
st = st.rename(columns={'2026-07-20 00:00:00':'STOCK','TDAS':'VTA_JULSEP','BASICOS/P.E/BAJA':'BASICO/P.E'})
d = pd.read_excel(X+"radiografia.xlsx", sheet_name='Detalle por articulo')
p, st, d = [df[df['CLAVE'].notna()].copy() for df in (p, st, d)]
for df in (p, st, d): df['CLAVE'] = df['CLAVE'].astype(str).str.strip()
p = p.drop_duplicates('CLAVE'); st = st.drop_duplicates('CLAVE'); d = d.drop_duplicates('CLAVE')
meta = pd.concat([p[['CLAVE','DESCRIPCION','PROVEEDOR','DEPARTAMENTO','BASICO/P.E','CATEGORIA']],
                  st[['CLAVE','DESCRIPCION','PROVEEDOR','DEPARTAMENTO','BASICO/P.E','CATEGORIA']],
                  d[['CLAVE','DESCRIPCION']]]).drop_duplicates('CLAVE')
cols_v = [f"{t}_{y}" for t,_ in TIENDAS for y in (2025,2026)]
cat = meta.merge(d[['CLAVE']+cols_v], on='CLAVE', how='left').merge(st[['CLAVE','VTA_JULSEP','STOCK','P.COSTO']], on='CLAVE', how='left')
cat[cols_v] = cat[cols_v].apply(pd.to_numeric, errors='coerce').fillna(0)
for c in ['VTA_JULSEP','STOCK','P.COSTO']: cat[c] = pd.to_numeric(cat[c], errors='coerce')
cat['BASICO/P.E'] = cat['BASICO/P.E'].astype(str).str.strip().str.upper().str.rstrip('.').replace({'NAN':''})
cat[['FAMILIA','SEGMENTO','SEG2']] = cat.apply(lambda r: clasificar(r.CATEGORIA, r.DESCRIPCION), axis=1, result_type='expand')
def pico(f, s):
    v, why = temporada(f, s)
    return ", ".join(m for m, x in zip(MESES, v) if x == 3), why
cat[['MESES_PICO','MOTIVO']] = cat.apply(lambda r: pico(r.FAMILIA, r.SEGMENTO) if r.SEGMENTO not in ('BAJA','NO PRODUCTO') else ('',''), axis=1, result_type='expand')
cat['T26'] = cat[[f"{t}_2026" for t,_ in TIENDAS]].sum(axis=1)
cat = cat.sort_values(['SEGMENTO','FAMILIA','T26'], ascending=[True,True,False]).reset_index(drop=True)
cat = cat.fillna({'DESCRIPCION':'','PROVEEDOR':'','DEPARTAMENTO':'','CATEGORIA':''})

# ---------- Estilos ----------
F = "Arial"; HF = Font(name=F, bold=True, color="FFFFFF"); BF = Font(name=F); BOLD = Font(name=F, bold=True)
HFILL = PatternFill("solid", fgColor="1F3864"); SUB = PatternFill("solid", fgColor="D9E1F2"); YEL = PatternFill("solid", fgColor="FFF2CC")
SEGFILL = {"ESTUDIANTE":"DDEBF7","CLÍNICA":"E2EFDA","DOCTOR":"FCE4D6","BAJA":"EDEDED","NO PRODUCTO":"EDEDED","SIN CLASIFICAR":"FF0000"}
thin = Side(style="thin", color="BFBFBF"); BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
NUM = '#,##0;(#,##0);"-"'; PCT = '0.0%;(0.0%);"-"'
def header(ws, row, vals, col=1):
    for i, v in enumerate(vals):
        c = ws.cell(row=row, column=col+i, value=v); c.font = HF; c.fill = HFILL; c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True); c.border = BOX
def title(ws, text, sub=None):
    ws["A1"] = text; ws["A1"].font = Font(name=F, bold=True, size=14, color="1F3864")
    if sub: ws["A2"] = sub; ws["A2"].font = Font(name=F, italic=True, color="595959")

wb = Workbook()
# ================= Catalogo =================
ws = wb.active; ws.title = "Catalogo_Clasificado"
title(ws, "Catálogo clasificado por segmento de cliente, familia y temporada",
      "Unidades: Agosto 2025 vs Agosto 2026 por tienda (fuente: RADIOGRAFIA…2026 / Detalle por articulo). Venta Jul–Sep y stock: 'stoks 20 de julio 2026'.")
H = ["CLAVE","DESCRIPCION","PROVEEDOR","DEPARTAMENTO","BASICO / P.E","CATEGORIA (SICAR)","FAMILIA","SEGMENTO PRINCIPAL","SEGMENTO SECUNDARIO","MESES PICO","MOTIVO TEMPORADA"] \
    + [f"{t} {y}" for t,_ in TIENDAS for y in ("AGO-25","AGO-26")] \
    + ["TOTAL AGO-25","TOTAL AGO-26","VAR UDS","VAR %","VENTA JUL-SEP (TODAS)","STOCK 20-JUL","MESES COBERTURA"]
HR = 4; header(ws, HR, H)
n = len(cat); R0 = HR+1; RN = HR+n
c25 = [12+2*i for i in range(7)]; c26 = [13+2*i for i in range(7)]
cT25, cT26, cVU, cVP, cJS, cST, cCOB = 26, 27, 28, 29, 30, 31, 32
for i, r in cat.iterrows():
    rr = R0+i
    vals = [r.CLAVE, r.DESCRIPCION, r.PROVEEDOR, r.DEPARTAMENTO, r['BASICO/P.E'], r.CATEGORIA, r.FAMILIA, r.SEGMENTO, r.SEG2, r.MESES_PICO, r.MOTIVO] + [r[c] for c in cols_v]
    for j, v in enumerate(vals, 1): ws.cell(row=rr, column=j, value=v)
    ws.cell(row=rr, column=cT25, value="="+"+".join(f"{L(c)}{rr}" for c in c25))
    ws.cell(row=rr, column=cT26, value="="+"+".join(f"{L(c)}{rr}" for c in c26))
    ws.cell(row=rr, column=cVU, value=f"={L(cT26)}{rr}-{L(cT25)}{rr}")
    ws.cell(row=rr, column=cVP, value=f'=IF({L(cT25)}{rr}=0,"",{L(cT26)}{rr}/{L(cT25)}{rr}-1)')
    if pd.notna(r.VTA_JULSEP): ws.cell(row=rr, column=cJS, value=float(r.VTA_JULSEP))
    if pd.notna(r.STOCK): ws.cell(row=rr, column=cST, value=float(r.STOCK))
    ws.cell(row=rr, column=cCOB, value=f'=IF(OR({L(cJS)}{rr}="",{L(cST)}{rr}="",N({L(cJS)}{rr})=0),"",{L(cST)}{rr}/({L(cJS)}{rr}/3))')
    ws.cell(row=rr, column=8).fill = PatternFill("solid", fgColor=SEGFILL.get(r.SEGMENTO, "FFFFFF"))
for row in ws.iter_rows(min_row=R0, max_row=RN, max_col=cCOB):
    for c in row: c.font = BF
    for c in row[11:cVP-1]: c.number_format = NUM
    row[cVP-1].number_format = PCT; row[cJS-1].number_format = NUM; row[cST-1].number_format = NUM; row[cCOB-1].number_format = '0.0'
widths = [16,46,16,16,10,24,30,14,14,22,40] + [8]*14 + [10,10,9,8,12,10,10]
for i, w in enumerate(widths, 1): ws.column_dimensions[L(i)].width = w
ws.freeze_panes = "C5"; ws.auto_filter.ref = f"A{HR}:{L(cCOB)}{RN}"; ws.row_dimensions[HR].height = 42
ws.conditional_formatting.add(f"{L(cCOB)}{R0}:{L(cCOB)}{RN}", CellIsRule(operator="lessThan", formula=["1"], fill=PatternFill("solid", fgColor="F8CBAD")))
CAT = "Catalogo_Clasificado"
def rng(col): return f"{CAT}!${L(col)}${R0}:${L(col)}${RN}"
SEGR, FAMR = rng(8), rng(7)

# ================= Segmento x Tienda =================
ws2 = wb.create_sheet("Segmento_x_Tienda")
title(ws2, "Ventas por segmento de cliente y tienda (unidades, agosto)", "Fórmulas SUMIFS sobre Catalogo_Clasificado. Mix % = participación del segmento dentro de la tienda (Ago-26).")
blocks = [("AGO-2026 (uds)", c26), ("AGO-2025 (uds)", c25)]
row = 4
anchors = {}
for name, cols in blocks:
    ws2.cell(row=row, column=1, value=name).font = BOLD; row += 1
    header(ws2, row, ["SEGMENTO"]+[t for t,_ in TIENDAS]+["TOTAL"]); hr = row; row += 1
    first = row
    for s in SEGS:
        ws2.cell(row=row, column=1, value=s).font = BF
        ws2.cell(row=row, column=1).fill = PatternFill("solid", fgColor=SEGFILL[s])
        for j, c in enumerate(cols):
            ws2.cell(row=row, column=2+j, value=f'=SUMIFS({rng(c)},{SEGR},$A{row})').number_format = NUM
        ws2.cell(row=row, column=9, value=f"=SUM(B{row}:H{row})").number_format = NUM
        row += 1
    ws2.cell(row=row, column=1, value="TOTAL").font = BOLD
    for j in range(2, 10):
        c = ws2.cell(row=row, column=j, value=f"=SUM({L(j)}{first}:{L(j)}{row-1})"); c.number_format = NUM; c.font = BOLD; c.fill = SUB
    anchors[name] = (first, row); row += 2
f26, t26 = anchors["AGO-2026 (uds)"]; f25, t25 = anchors["AGO-2025 (uds)"]
ws2.cell(row=row, column=1, value="VARIACIÓN % AGO-26 vs AGO-25").font = BOLD; row += 1
header(ws2, row, ["SEGMENTO"]+[t for t,_ in TIENDAS]+["TOTAL"]); row += 1
for k in range(len(SEGS)+1):
    ws2.cell(row=row, column=1, value=f"=A{f26+k}").font = BF
    for j in range(2, 10):
        a, b = f"{L(j)}{f26+k}", f"{L(j)}{f25+k}"
        ws2.cell(row=row, column=j, value=f'=IF({b}=0,"",{a}/{b}-1)').number_format = PCT
    row += 1
ws2.conditional_formatting.add(f"B{row-len(SEGS)-1}:I{row-1}", ColorScaleRule(start_type="num", start_value=-0.5, start_color="F8696B", mid_type="num", mid_value=0, mid_color="FFFFFF", end_type="num", end_value=0.5, end_color="63BE7B"))
row += 1
ws2.cell(row=row, column=1, value="MIX % POR TIENDA (AGO-2026)").font = BOLD; row += 1
header(ws2, row, ["SEGMENTO"]+[t for t,_ in TIENDAS]+["TOTAL"]); row += 1
mix0 = row
for k in range(len(SEGS)):
    ws2.cell(row=row, column=1, value=f"=A{f26+k}").font = BF
    for j in range(2, 10):
        ws2.cell(row=row, column=j, value=f'=IF({L(j)}${t26}=0,"",{L(j)}{f26+k}/{L(j)}${t26})').number_format = PCT
    row += 1
ws2.conditional_formatting.add(f"B{mix0}:I{row-1}", ColorScaleRule(start_type="num", start_value=0, start_color="FFFFFF", end_type="num", end_value=0.7, end_color="5B9BD5"))
row += 1
ws2.cell(row=row, column=1, value="Tiendas: " + " · ".join(f"{a} = {b}" for a,b in TIENDAS) + ". CUES sin ventas en Ago-25 (apertura posterior o sin captura) → su variación queda vacía.").font = Font(name=F, italic=True, color="595959")
ws2.column_dimensions["A"].width = 30
for j in range(2, 10): ws2.column_dimensions[L(j)].width = 11

# ================= Familia x Tienda =================
ws3 = wb.create_sheet("Familia_x_Tienda")
title(ws3, "Ventas por familia de producto y tienda (unidades Ago-2026)", "Ordenado por segmento. Variación vs Ago-2025 al final.")
header(ws3, 4, ["SEGMENTO","FAMILIA"]+[t for t,_ in TIENDAS]+["TOTAL AGO-26","TOTAL AGO-25","VAR %","SKUs","MESES PICO"])
fams = cat.groupby(['SEGMENTO','FAMILIA']).size().reset_index(name='n')
fams['o'] = fams.SEGMENTO.map({s:i for i,s in enumerate(SEGS)}); fams = fams.sort_values(['o','FAMILIA'])
r = 5
for _, f in fams.iterrows():
    ws3.cell(row=r, column=1, value=f.SEGMENTO).fill = PatternFill("solid", fgColor=SEGFILL[f.SEGMENTO])
    ws3.cell(row=r, column=2, value=f.FAMILIA)
    for j, c in enumerate(c26):
        ws3.cell(row=r, column=3+j, value=f'=SUMIFS({rng(c)},{FAMR},$B{r},{SEGR},$A{r})').number_format = NUM
    ws3.cell(row=r, column=10, value=f"=SUM(C{r}:I{r})").number_format = NUM
    ws3.cell(row=r, column=11, value=f'=SUMIFS({rng(cT25)},{FAMR},$B{r},{SEGR},$A{r})').number_format = NUM
    ws3.cell(row=r, column=12, value=f'=IF(K{r}=0,"",J{r}/K{r}-1)').number_format = PCT
    ws3.cell(row=r, column=13, value=f'=COUNTIFS({FAMR},$B{r},{SEGR},$A{r})').number_format = NUM
    ws3.cell(row=r, column=14, value=pico(f.FAMILIA, f.SEGMENTO)[0] if f.SEGMENTO not in ('BAJA','NO PRODUCTO') else '')
    for cc in range(1, 15): ws3.cell(row=r, column=cc).font = BF
    r += 1
ws3.cell(row=r, column=2, value="TOTAL").font = BOLD
for j in list(range(3, 12)) + [13]:
    c = ws3.cell(row=r, column=j, value=f"=SUM({L(j)}5:{L(j)}{r-1})"); c.number_format = NUM; c.font = BOLD; c.fill = SUB
ws3.conditional_formatting.add(f"C5:I{r-1}", ColorScaleRule(start_type="min", start_color="FFFFFF", end_type="max", end_color="5B9BD5"))
ws3.conditional_formatting.add(f"L5:L{r-1}", ColorScaleRule(start_type="num", start_value=-0.5, start_color="F8696B", mid_type="num", mid_value=0, mid_color="FFFFFF", end_type="num", end_value=0.5, end_color="63BE7B"))
for col, w in zip("ABCDEFGHIJKLMN", [14,38,9,9,9,9,9,9,9,11,11,9,7,30]): ws3.column_dimensions[col].width = w
ws3.freeze_panes = "C5"

# ================= Calendario =================
ws4 = wb.create_sheet("Calendario_Temporadas")
title(ws4, "Calendario de temporadas por familia (3 = alta · 2 = media · 1 = baja)", "Supuesto de calendario editable (celdas amarillas): cambia un valor y se recalculan 'Meses pico' y el Plan por tienda.")
header(ws4, 4, ["SEGMENTO","FAMILIA"]+MESES+["MESES PICO","MOTIVO / EVENTO"])
r = 5; cal_rows = {}
for _, f in fams[~fams.SEGMENTO.isin(['BAJA','NO PRODUCTO'])].iterrows():
    v, why = temporada(f.FAMILIA, f.SEGMENTO)
    ws4.cell(row=r, column=1, value=f.SEGMENTO).fill = PatternFill("solid", fgColor=SEGFILL[f.SEGMENTO])
    ws4.cell(row=r, column=2, value=f.FAMILIA)
    for j, x in enumerate(v):
        c = ws4.cell(row=r, column=3+j, value=x); c.font = Font(name=F, color="0000FF"); c.alignment = Alignment(horizontal="center")
    ws4.cell(row=r, column=15, value="=_xlfn.TEXTJOIN(\", \",TRUE," + ",".join(f'IF({L(3+j)}{r}=3,{L(3+j)}$4,"")' for j in range(12)) + ")")
    ws4.cell(row=r, column=16, value=why)
    for cc in (1, 2, 16): ws4.cell(row=r, column=cc).font = BF
    cal_rows[(f.SEGMENTO, f.FAMILIA)] = r; r += 1
ws4.conditional_formatting.add(f"C5:N{r-1}", ColorScaleRule(start_type="num", start_value=1, start_color="FFFFFF", mid_type="num", mid_value=2, mid_color="FFE699", end_type="num", end_value=3, end_color="F4B183"))
for col, w in zip("AB", [14,38]): ws4.column_dimensions[col].width = w
for j in range(3, 15): ws4.column_dimensions[L(j)].width = 6
ws4.column_dimensions["O"].width = 28; ws4.column_dimensions["P"].width = 70
r += 1
notes = ["Eventos que definen la temporada (supuestos, validar con historial mensual SICAR):",
 "• Regreso a clases universidades BC (UABC, Xochicalco, CUT, UNIVER, etc.): listas de instrumental, tipodontos, dientes, acrílicos y ceras → Jul–Ago y Ene–Feb.",
 "• Clínicas escolares: arranque (Feb / Ago–Sep) y cierre de requisitos clínicos (May / Nov) → desechables, resinas, anestesia, endodoncia.",
 "• Doctores/clínicas: Buen Fin (Nov) y cierre fiscal (Dic) → equipo, compras de volumen; Ene → ortodoncia/estética por propósitos de año nuevo.",
 "• Temporada respiratoria (Nov–Feb) → cubrebocas, guantes, desinfección.",
 "• Abril (Día del Niño) y Semana Nacional de Salud Bucal → prevención y odontopediatría."]
for t in notes:
    ws4.cell(row=r, column=1, value=t).font = Font(name=F, italic=(t != notes[0]), bold=(t == notes[0])); r += 1

# ================= Plan por temporada y tienda =================
ws5 = wb.create_sheet("Plan_Temporada_Tienda")
title(ws5, "Plan de surtido por temporada y tienda", "Unidades = ventas Ago-26 de la tienda en familias con intensidad ALTA (3) en la temporada (según Calendario_Temporadas). Úsalo para priorizar pedidos/traspasos.")
TEMPS = [("Regreso a clases ENE–FEB", ["Ene","Feb"]), ("Cierre clínicas MAYO", ["May"]), ("Vacaciones JUN–JUL", ["Jun","Jul"]),
         ("Regreso a clases AGO–SEP", ["Ago","Sep"]), ("Buen Fin / cierre fiscal NOV–DIC", ["Nov","Dic"])]
header(ws5, 4, ["TEMPORADA","SEGMENTO","FAMILIA"]+[t for t,_ in TIENDAS]+["TOTAL","FAMILIA EN PICO?"])
r = 5
CAL = "Calendario_Temporadas"
for tname, months in TEMPS:
    idx = [MESES.index(m) for m in months]
    ws5.cell(row=r, column=1, value=tname).font = Font(name=F, bold=True, color="FFFFFF")
    for cc in range(1, 13): ws5.cell(row=r, column=cc).fill = PatternFill("solid", fgColor="2F5597")
    r += 1; first = r
    peak = []
    for (s, fam), cr in cal_rows.items():
        v, _ = temporada(fam, s)
        if max(v[i] for i in idx) == 3: peak.append((s, fam, cr))
    tot = cat.groupby(['SEGMENTO','FAMILIA'])['T26'].sum()
    peak.sort(key=lambda x: (SEGS.index(x[0]), -tot.get((x[0], x[1]), 0)))
    for s, fam, cr in peak:
        ws5.cell(row=r, column=1, value=tname).font = Font(name=F, color="808080")
        ws5.cell(row=r, column=2, value=s).fill = PatternFill("solid", fgColor=SEGFILL[s])
        ws5.cell(row=r, column=3, value=fam)
        flag = "OR(" + ",".join(f"{CAL}!{L(3+i)}{cr}=3" for i in idx) + ")"
        for j, c in enumerate(c26):
            ws5.cell(row=r, column=4+j, value=f'=IF({flag},SUMIFS({rng(c)},{FAMR},$C{r},{SEGR},$B{r}),0)').number_format = NUM
        ws5.cell(row=r, column=11, value=f"=SUM(D{r}:J{r})").number_format = NUM
        ws5.cell(row=r, column=12, value=f'=IF({flag},"SÍ","NO (editado)")')
        for cc in (2, 3, 12): ws5.cell(row=r, column=cc).font = BF
        r += 1
    ws5.cell(row=r, column=3, value="Total temporada").font = BOLD
    for j in range(4, 12):
        c = ws5.cell(row=r, column=j, value=f"=SUM({L(j)}{first}:{L(j)}{r-1})"); c.number_format = NUM; c.font = BOLD; c.fill = SUB
    ws5.conditional_formatting.add(f"D{first}:J{r-1}", ColorScaleRule(start_type="min", start_color="FFFFFF", end_type="max", end_color="F4B183"))
    r += 2
for col, w in zip("ABCDEFGHIJKL", [30,14,38,9,9,9,9,9,9,9,10,14]): ws5.column_dimensions[col].width = w
ws5.freeze_panes = "D5"

# ================= Top SKUs por tienda y segmento =================
ws6 = wb.create_sheet("Top_SKU_Tienda_Segmento")
title(ws6, "Top 5 productos por tienda y segmento (unidades Ago-2026)", "Snapshot ordenado en Python a partir del catálogo; recalcula el catálogo si cambian datos.")
header(ws6, 4, ["TIENDA","SEGMENTO","#","CLAVE","DESCRIPCION","FAMILIA","UDS AGO-26","UDS AGO-25","VAR %"])
r = 5
for t, tn in TIENDAS:
    for s in ["ESTUDIANTE","CLÍNICA","DOCTOR"]:
        sub = cat[cat.SEGMENTO == s].sort_values(f"{t}_2026", ascending=False).head(5)
        sub = sub[sub[f"{t}_2026"] > 0]
        for k, (_, x) in enumerate(sub.iterrows(), 1):
            vals = [f"{t} – {tn}", s, k, x.CLAVE, x.DESCRIPCION, x.FAMILIA, x[f"{t}_2026"], x[f"{t}_2025"]]
            for j, v in enumerate(vals, 1): ws6.cell(row=r, column=j, value=v).font = BF
            ws6.cell(row=r, column=2).fill = PatternFill("solid", fgColor=SEGFILL[s])
            ws6.cell(row=r, column=7).number_format = NUM; ws6.cell(row=r, column=8).number_format = NUM
            ws6.cell(row=r, column=9, value=f'=IF(H{r}=0,"",G{r}/H{r}-1)').number_format = PCT
            r += 1
for col, w in zip("ABCDEFGHI", [20,13,4,16,52,32,11,11,9]): ws6.column_dimensions[col].width = w
ws6.freeze_panes = "A5"; ws6.auto_filter.ref = f"A4:I{r-1}"

# ================= Supuestos =================
ws7 = wb.create_sheet("Supuestos_y_Fuentes")
title(ws7, "Supuestos, metodología y fuentes")
txt = [
 ("FUENTES", ""),
 ("RADIOGRAFIA DE ARTICULOS CON MENOS VENTAS 2026 (Google Drive)", "Hojas 'Detalle por articulo' (uds por tienda Ago-25 vs Ago-26) y 'PLANTILLA PROV B-P.E CATEGORIA' (proveedor, depto, básico/P.E, categoría)."),
 ("stoks 20 de julio 2026 (Google Drive)", "Venta Jul–Sep todas las tiendas (col. TDAS), stock al 20-jul, costo."),
 ("dump-sicar-ALM/MXL/REDES/TIJ.sql", "NO utilizados: son muestras de ~15 filas por tabla, sin historial suficiente."),
 ("", ""),
 ("METODOLOGÍA", ""),
 ("Segmento de cliente", "Asignado por reglas (palabras clave) sobre CATEGORÍA SICAR y, si no hay, DESCRIPCIÓN. Es el comprador principal típico del producto; 'Segmento secundario' indica el otro comprador relevante. NO proviene del tipo de cliente en el ticket (SICAR no lo trae en las fuentes)."),
 ("ESTUDIANTE", "Preclínica: tipodontos, dientes, kits de curso, prótesis/laboratorio, acrílicos, ceras, instrumental de kit escolar, básicos 1x4, uniforme/lentes."),
 ("CLÍNICA", "Consumo recurrente de consultorio/clínica: bioseguridad y desechables, anestesia, prevención/profilaxis, radiología, insumos generales."),
 ("DOCTOR", "Especialidad y restauración: operatoria, endodoncia, ortodoncia, cirugía/periodoncia, odontopediatría, estética, impresión, fresas, pulido, equipo."),
 ("Temporada", "Intensidad mensual por familia (1-3) según calendario académico de BC y eventos comerciales. Es un SUPUESTO editable en 'Calendario_Temporadas'."),
 ("Meses de cobertura", "STOCK 20-JUL / (VENTA JUL-SEP / 3). <1 mes en rojo = riesgo de quiebre en regreso a clases."),
 ("", ""),
 ("LIMITACIONES", ""),
 ("Estacionalidad real", "Solo hay un corte mensual (agosto) por tienda + un trimestre consolidado (Jul–Sep). Para estacionalidad empírica se requiere venta mensual por SKU y tienda (≥ 24 meses) del SICAR completo."),
 ("Segmento real de cliente", "Para medir ventas reales a estudiantes vs clínicas vs doctores se necesita la tabla cliente + venta.cli_id del SICAR (o una etiqueta en el cliente)."),
 ("CUES", "Sin ventas en Ago-25 en la fuente."),
]
for i, (a, b) in enumerate(txt, 3):
    ws7.cell(row=i, column=1, value=a).font = BOLD if b == "" or a.isupper() else BF
    ws7.cell(row=i, column=2, value=b).font = BF; ws7.cell(row=i, column=2).alignment = Alignment(wrap_text=True, vertical="top")
ws7.column_dimensions["A"].width = 52; ws7.column_dimensions["B"].width = 110

# ================= Resumen (primera hoja) =================
ws0 = wb.create_sheet("Resumen", 0)
title(ws0, "Resumen ejecutivo – Clasificación por segmento, tienda y temporada", "Todas las cifras son fórmulas sobre Catalogo_Clasificado.")
header(ws0, 4, ["SEGMENTO","SKUs","% SKUs","UDS AGO-26","% UDS","UDS AGO-25","VAR %","VENTA JUL-SEP","SKUs COBERTURA <1 MES"])
for k, s in enumerate(SEGS):
    rr = 5+k
    ws0.cell(row=rr, column=1, value=s).fill = PatternFill("solid", fgColor=SEGFILL[s])
    ws0.cell(row=rr, column=2, value=f"=COUNTIFS({SEGR},$A{rr})").number_format = NUM
    ws0.cell(row=rr, column=3, value=f"=B{rr}/B$10").number_format = PCT
    ws0.cell(row=rr, column=4, value=f"=SUMIFS({rng(cT26)},{SEGR},$A{rr})").number_format = NUM
    ws0.cell(row=rr, column=5, value=f"=IF(D$10=0,\"\",D{rr}/D$10)").number_format = PCT
    ws0.cell(row=rr, column=6, value=f"=SUMIFS({rng(cT25)},{SEGR},$A{rr})").number_format = NUM
    ws0.cell(row=rr, column=7, value=f'=IF(F{rr}=0,"",D{rr}/F{rr}-1)').number_format = PCT
    ws0.cell(row=rr, column=8, value=f"=SUMIFS({rng(cJS)},{SEGR},$A{rr})").number_format = NUM
    ws0.cell(row=rr, column=9, value=f'=COUNTIFS({SEGR},$A{rr},{rng(cCOB)},"<1")').number_format = NUM
    for cc in range(1, 10): ws0.cell(row=rr, column=cc).font = BF
ws0.cell(row=10, column=1, value="TOTAL").font = BOLD
for j in [2,3,4,5,6,8,9]:
    c = ws0.cell(row=10, column=j, value=f"=SUM({L(j)}5:{L(j)}9)"); c.font = BOLD; c.fill = SUB; c.number_format = PCT if j in (3,5) else NUM
c = ws0.cell(row=10, column=7, value='=IF(F10=0,"",D10/F10-1)'); c.number_format = PCT; c.font = BOLD; c.fill = SUB
ws0.cell(row=12, column=1, value="Ventas Ago-26 por tienda y segmento (uds)").font = BOLD
header(ws0, 13, ["TIENDA","NOMBRE","ESTUDIANTE","CLÍNICA","DOCTOR","TOTAL","% ESTUDIANTE","VAR % TOTAL vs AGO-25","SEGMENTO DOMINANTE"])
for k, (t, tn) in enumerate(TIENDAS):
    rr = 14+k; j26 = c26[k]; j25 = c25[k]
    ws0.cell(row=rr, column=1, value=t); ws0.cell(row=rr, column=2, value=tn)
    for m, s in enumerate(["ESTUDIANTE","CLÍNICA","DOCTOR"]):
        ws0.cell(row=rr, column=3+m, value=f'=SUMIFS({rng(j26)},{SEGR},"{s}")').number_format = NUM
    ws0.cell(row=rr, column=6, value=f"=SUM({rng(j26)})").number_format = NUM
    ws0.cell(row=rr, column=7, value=f'=IF(F{rr}=0,"",C{rr}/F{rr})').number_format = PCT
    ws0.cell(row=rr, column=8, value=f'=IF(SUM({rng(j25)})=0,"",F{rr}/SUM({rng(j25)})-1)').number_format = PCT
    ws0.cell(row=rr, column=9, value=f'=INDEX($C$13:$E$13,MATCH(MAX(C{rr}:E{rr}),C{rr}:E{rr},0))')
    for cc in range(1, 10): ws0.cell(row=rr, column=cc).font = BF
ws0.conditional_formatting.add("C14:E20", ColorScaleRule(start_type="min", start_color="FFFFFF", end_type="max", end_color="5B9BD5"))
ws0.conditional_formatting.add("H14:H20", ColorScaleRule(start_type="num", start_value=-0.5, start_color="F8696B", mid_type="num", mid_value=0, mid_color="FFFFFF", end_type="num", end_value=0.5, end_color="63BE7B"))
ws0.cell(row=22, column=1, value="Hojas: Catalogo_Clasificado (SKU) · Segmento_x_Tienda · Familia_x_Tienda · Calendario_Temporadas (editable) · Plan_Temporada_Tienda · Top_SKU_Tienda_Segmento · Supuestos_y_Fuentes").font = Font(name=F, italic=True, color="595959")
for col, w in zip("ABCDEFGHI", [16,18,13,11,12,12,12,14,18]): ws0.column_dimensions[col].width = w
wb.save(OUT)
print("ok", n, "SKUs")
