"""Clasificación de catálogo dental: Familia/Especialidad -> Segmento cliente (Estudiante/Clínica/Doctor) -> Temporada."""
import re, pandas as pd
# (regex sobre CATEGORIA+DESCRIPCION, familia, segmento_principal, segmento_secundario)
# Orden importa: la primera regla que hace match gana.
RULES = [
 (r"VARIOS|VARIAS|PMVVL|PAQUETERIA|BAJA PACK|CAJA ENVIOS|REPOSICION DE TARJETA", "No producto / genéricos", "NO PRODUCTO", "-"),
 (r"^BASICO|BASICO ?1 ?X ?4", "Instrumental básico de diagnóstico", "ESTUDIANTE", "DOCTOR"),
 (r"ARCOS? DE YOUNG|^IPC|I\. P\. C|STARTER|MYQUICKMAT|BRIX|PAPACARIE|FOSFATO|TPH|FINAL TOUCH|RELYX|BLOQUE DE MEZCLA", "Operatoria / restauración", "DOCTOR", "ESTUDIANTE"),
 (r"EMPUJADOR", "Ortodoncia", "DOCTOR", "-"),
 (r"CK6|CRANE KAPLAN|CUCHILLO|TIRAPUENTE", "Cirugía / periodoncia / instrumental", "DOCTOR", "ESTUDIANTE"),
 (r"PASTA PROFIL|PROFILACT|MI PASTE|EASYPICK|INTERDENTAL", "Prevención / profilaxis", "CLÍNICA", "DOCTOR"),
 (r"MECHA|PINCEL|CONFORMADOR", "Prótesis / laboratorio", "ESTUDIANTE", "DOCTOR"),
 (r"CLEAN STAND|CLEN STAND|TRAVERSE", "Endodoncia", "DOCTOR", "ESTUDIANTE"),
 (r"PUTTY", "Impresión y prótesis clínica", "DOCTOR", "ESTUDIANTE"),
 (r"UNIDAD DENTAL", "Equipo y aparatología", "DOCTOR", "CLÍNICA"),
 (r"CUBREZAPATO", "Bioseguridad y desechables", "CLÍNICA", "ESTUDIANTE"),
 (r"^LENTE", "Uniforme / protección personal", "ESTUDIANTE", "CLÍNICA"),
 (r"^FDIAM|FDIAM|BLISTER C/\d+ (FG|HP)", "Fresas", "DOCTOR", "ESTUDIANTE"),
 (r"LOCALIZADOR DE APICE", "Endodoncia", "DOCTOR", "ESTUDIANTE"),
 (r"PORCELAIN PRIMER", "Operatoria / restauración", "DOCTOR", "ESTUDIANTE"),
 (r"^ARTRAP", "No producto / genéricos", "NO PRODUCTO", "-"),
 # --- PRECLÍNICA / ENSEÑANZA (estudiante) ---
 (r"TIPODONTO|DIENTES|MACRODIENTE|CUBOS NISSIN|NISSIN PULPA|CRANEO|TABLILLAS DIENTES|KIT DIENTES|DIENTE", "Preclínica (tipodontos/dientes)", "ESTUDIANTE", "-"),
 (r"VICTOR GUERRERO|MILKO|ROBERTO TELLO|KIT PREPARACION|KIT DE PREPARACION|KIT ROA", "Kits de curso/preparación", "ESTUDIANTE", "-"),
 (r"ARTICULADOR|CERA|ENCERADOR|RODILLOS|PREFORMAS|YESO|ZOCALO|MUFLA|PLACA BASE|PLACA DE TRABAJO|MODELINA|LOSETA|GODETE|MECHERO|SOPLETE|PLATINA|VIBRADOR|RECORTADOR|INVESTIMENT|FORMADORES DE GUARDA|FLEXO|SEPARADOR YESO|DURALAY|TRIMER|MORTERO|COFRE|ACETATO|LAPIZ", "Prótesis / laboratorio", "ESTUDIANTE", "DOCTOR"),
 (r"ACRILICO|MONOMERO|PULIDOR ACRILICO|FRESONES|PIEDRAS|PIEDRA", "Acrílicos y pulido de laboratorio", "ESTUDIANTE", "DOCTOR"),
 (r"ESPATULA|CUCHARILLA|PORTA AMALGAMA|CINCEL|HACHUELA|HOLLEMBACK|CLOIDE|BRUÑIDOR|CONDENSADOR|EMPACADOR|APLICADOR DE DYCAL|PK THOMAS|KIT ESPATULAS|GRADILLA|CAJAS|ESTUCHE|CASSETTE|FRESERO|MANGO", "Instrumental de operatoria/kit escolar", "ESTUDIANTE", "DOCTOR"),
 (r"LENTES|BATA|MANDIL|CARETA|GORRO PANADERO", "Uniforme / protección personal", "ESTUDIANTE", "CLÍNICA"),
 # --- BIOSEGURIDAD / DESECHABLES (clínica) ---
 (r"GUANTE|CUBREBOCA|GORRO|BABERO|EYECTOR|VASOS|CAMPOS|CUBRE ?CHAROLA|CUBRE ?JERINGA|BARRERA|FUNDAS|BOLSA|ESTERILIZ|CINTA TESTIGO|INDICADOR|INTEGRADOR|DESINFEC|TOALLAS|CONTENEDOR|RECOLECTOR|ALCOHOL|GASAS|ALGOD|ABATELENGUA|APLICADORES DE MADERA|DESECHABLE|CONSUMIBLE|CONSEPSIS|LIMPIADOR|PORTA GASAS|AGUA +DESTILADA|BOQUILLA|PUNTAS JERINGA|PUNTAS INTRAORALES|RIÑONERA|CHAROLA", "Bioseguridad y desechables", "CLÍNICA", "ESTUDIANTE"),
 (r"ANESTESI|AGUJA|JERINGA CARPULE|CARPULE", "Anestesia", "CLÍNICA", "DOCTOR"),
 (r"PROFILAXIS|PASTA DENTAL|CEPILLO DENTAL|CEPILLOS DENTALES|CEPILLO NANO|HILO DENTAL|VARNISH|FLUOR|REVELADOR DE PLACA|PASTILLAS REVELADORAS|SELLADOR|DIAMINA|INACTIVADOR|DETECTOR DE CARIES|CEPILLOS$|CEPILLOS ", "Prevención / profilaxis", "CLÍNICA", "DOCTOR"),
 (r"RADIOGRAF|PLACA.? DE FOSFORO|PLACAS DE FOSFORO|REVELADOR|FIJADOR|COLIMADOR|NEGATOSCOPIO|CAJA DE REVELADO|SENSOR|PORTA RADIO|GANCHOS PARA RADIO|CODIFICADOR|CINTAS CODIFICADORAS", "Radiología", "CLÍNICA", "DOCTOR"),
 # --- ESPECIALIDADES (doctor) ---
 (r"BRACKET|BANDA(S)? (SIN|CON|T)|BANDAS T|TUBOS|ARCO|MODULO|LIGA|LIGADURA|CADENA|RESORTE|ALAMBRE|ORTHO|ORTODON|BOTONES|GANCHOS BOLA|PORTA ?RETENEDOR|SPIKES|SEPARADORES|ESPACIADOR|TORNILLO|SOLDADURA|FLUX|RESINAPARA|PORTA ELASTICO|BASES GRAFF|ALETAS|CONVERTIDOR|ADAPTADOR|ESTYRELLA|PINZAS CORTE|PLANTILLA|REMOVEDOR|LAPIZ LIGADOR|ACENTADOR", "Ortodoncia", "DOCTOR", "-"),
 (r"LIMA(S)?\b|GUT+APERCHA|PUNTAS DE PAPEL|CEMENTOS ENDO|HIDROXIDO|GATES|PEESO|EDTA|ENDO|TOPES|PORTA ?LIMAS|CALIBRADORES GUT|NAVITIP|IRRIG|CALCIMOL|ESCAREADOR|EUGENOL|OXIDO DE ZINC|PASTA ZINQUENOLICA|PROVICOL", "Endodoncia", "DOCTOR", "ESTUDIANTE"),
 (r"SUTURA|BISTURI|FORCEP|ELEVADOR|LEGRA|PORTA AGUJA|TIJERA|HEMOSTATIC|CURETA|LIMA HUESO|RETRACTOR|ABREBOCA|SEPARADOR|DISECCION|CANULA|CEPILLOS +QUIRURGICOS|CARBURO +CIRUGIA|FRESAS CARBURO CIRUGIA|PAD +SUTURA|RIÑON|CAIMAN|SIERRA|ARCO SIERRA|PINZA", "Cirugía / periodoncia / instrumental", "DOCTOR", "ESTUDIANTE"),
 (r"CORONA|CORONAS|PORTA MATRIZ", "Odontopediatría / coronas", "DOCTOR", "ESTUDIANTE"),
 (r"BLANQUE", "Estética (blanqueamiento)", "DOCTOR", "CLÍNICA"),
 (r"RESINA|ADHESIV|ACIDO|GRABADOR|IONOMERO|CEMENTO|BISA?C?K?RYL|SILANO|ACONDICIONADOR|DESENSIBIL|DESNSIBIL|CENTION|AMALGAMA|MICROBRUSH|APLICADORES|POSTES|RIBBOND|PINS|FLOW|COMPOSOFT|GRANDIOSO|PERMASEAL|OPAL|CAVITY|ECOCERAM|DIACOM|SNAPS|OPTRA|CAPSULA|COLORIMETRO|MODELADO|ACTIVADOR|CATALIZADOR|PUNTAS (MEZCLADORAS|DISPENSADORAS)|PISTOLA|DIQUE|GRAPA|PORTA GRAPA|PERFORADORA|ISOTAPE|OPALDAM|BANDA MATRIZ|BANDA CELULOIDE|TIRA CELULOIDE|MATRI[CZ]|CUÑA|ANILLO|RETRACCION|HILOS RETRACTOR|EMPACADOR|GLICK|PAPEL ARTICULAR|OCLUSION|SPRAY|OKKLEAN|REGISTRO DE MORDIDA|DIENTES", "Operatoria / restauración", "DOCTOR", "ESTUDIANTE"),
 (r"IMPRESI|IMPRECION|CONDENSACION|CONDENZACION|ADICION|ALGINATO|POLISULFURO|POLYSULFURO|SILICON|TRAYS?|RIMLOCK|DURATRAY|MEDIDAS|AQUAPRES|ACONDICIONADOR DE TEJIDO|UFI GEL|FLEXI|MERON", "Impresión y prótesis clínica", "DOCTOR", "ESTUDIANTE"),
 (r"PULID|DISCO|LIJA|MANDRIL|TAZAS|COPAS|POLVO PULIDO|PASTA DIAMANTADA|MANTA|GLAZE|DIAPOL|SPIN TEK|TWINKY|KIT GLOSS|OXIDO DE ALUMINIO|TIRAS ACERO|FLEXITRIPES", "Pulido y acabado", "DOCTOR", "ESTUDIANTE"),
 (r"FRESA|FRESAS", "Fresas", "DOCTOR", "ESTUDIANTE"),
 (r"PIEZA|CONTRANGULO|MICROMOT|MICROMOTEOR|LAMPARA|EQUIPO|SCALER|AEROPULIDOR|MICROARENADOR|REOSTATO|PUNTAS P/LAMPARA|COMBOS|LUBRICANTE|REPUESTO|REPARACION|AFILADO|JERINGA TRIPLE|AMALGAMADOR|COMPRESOR|AUTOCLAVE|ESPEJOS FOTOGRAFIA|CONTRASTES|CAMARA|PUNTA", "Equipo y aparatología", "DOCTOR", "CLÍNICA"),
 (r"ESPEJO|EXPLORADOR|SONDA|EXCAVADOR|PINZAS|VERNIER|REGLA|CALIBRADOR|PORTA|JUEGO", "Instrumental básico de diagnóstico", "ESTUDIANTE", "DOCTOR"),
 (r"JERINGA|GOTERO|BOTELLA|DISPENSADOR|GLICERINA|GAS\b|DISOLVENTE|CLIP|PAPELES", "Insumos generales", "CLÍNICA", "-"),
]
COMPILED = [(re.compile(rx), fam, s1, s2) for rx, fam, s1, s2 in RULES]

def clasificar(cat, desc):
    cat = str(cat or "").upper(); desc = str(desc or "").upper()
    if cat in ("BAJA",): return ("Baja / descontinuado", "BAJA", "-")
    for i, txt in enumerate((cat, desc)):   # primero categoría, luego descripción
        if i == 0 and txt in ("", "NAN", "NUEVO", "EXCEPTOS", "BASICOS"): continue
        for rx, fam, s1, s2 in COMPILED:
            if rx.search(txt): return (fam, s1, s2)
    return ("Sin clasificar", "SIN CLASIFICAR", "-")

# ---- Temporadas (intensidad 1=baja,2=media,3=alta por mes) ----
# Supuestos de calendario (Baja California): semestres universitarios inician ~ago y ~feb;
# compras de listas escolares jul-ago y ene-feb; exámenes/clínicas finales may y nov;
# doctores: Buen Fin (nov) y cierre fiscal (dic) para deducir; ortodoncia/estética repuntan ene (propósitos) y jun-jul (vacaciones);
# clínica: temporada respiratoria nov-feb (cubrebocas, desinfección).
MESES = ["Ene","Feb","Mar","Abr","May","Jun","Jul","Ago","Sep","Oct","Nov","Dic"]
TEMPORADA = {
 "ESTUDIANTE": [3,3,2,1,2,1,3,3,2,1,2,1],
 "CLÍNICA":    [3,2,2,2,2,2,2,2,2,2,3,3],
 "DOCTOR":     [3,2,2,2,2,2,2,2,2,2,3,3],
}
FAM_TEMP = {  # sobreescribe por familia cuando difiere del segmento
 "Preclínica (tipodontos/dientes)":       ([3,3,1,1,1,1,3,3,2,1,1,1], "Regreso a clases (Jul-Ago / Ene-Feb)"),
 "Kits de curso/preparación":              ([3,3,1,1,1,1,3,3,2,1,1,1], "Regreso a clases (Jul-Ago / Ene-Feb)"),
 "Prótesis / laboratorio":                 ([3,3,2,2,2,1,2,3,3,2,2,1], "Inicio de semestre + prácticas de laboratorio"),
 "Acrílicos y pulido de laboratorio":      ([3,3,2,2,2,1,2,3,3,2,2,1], "Inicio de semestre + prácticas de laboratorio"),
 "Instrumental de operatoria/kit escolar": ([3,3,1,1,1,1,3,3,2,1,1,1], "Regreso a clases (listas de instrumental)"),
 "Instrumental básico de diagnóstico":     ([3,3,1,1,1,1,3,3,2,1,2,2], "Regreso a clases + reposición doctores"),
 "Uniforme / protección personal":         ([3,3,1,1,1,1,3,3,1,1,1,1], "Regreso a clases"),
 "Bioseguridad y desechables":             ([3,3,2,2,3,2,2,3,3,2,3,3], "Todo el año; picos clínicas escolares (Feb/Ago-Sep/May/Nov) y temp. respiratoria (Nov-Feb)"),
 "Anestesia":                              ([2,2,2,2,3,2,2,2,2,2,3,3], "Estable; picos cierre de clínicas escolares (May/Nov) y Dic"),
 "Prevención / profilaxis":                ([2,2,2,3,2,2,3,2,2,2,2,1], "Campañas (Abr Día del Niño, Jul vacaciones) / Semana Nal. Salud Bucal (Abr y Oct-Nov)"),
 "Radiología":                             ([2,2,2,2,2,2,2,2,2,2,3,3], "Reposición; picos Buen Fin y cierre fiscal"),
 "Ortodoncia":                             ([3,2,2,2,2,3,3,2,2,2,2,2], "Ene (propósitos) y Jun-Jul (vacaciones, inicio tratamientos jóvenes)"),
 "Endodoncia":                             ([2,3,2,2,3,2,2,2,3,2,3,2], "Doctores estable; estudiantes clínica (Feb-May / Sep-Nov)"),
 "Cirugía / periodoncia / instrumental":   ([3,3,2,2,2,1,2,3,3,2,3,2], "Inicio semestre (instrumental) + reposición"),
 "Odontopediatría / coronas":              ([2,2,2,3,2,2,3,2,2,2,2,1], "Vacaciones y Día del Niño (Abr); clínica infantil escolar"),
 "Estética (blanqueamiento)":              ([2,2,2,2,2,2,1,1,1,2,3,3], "Pre-fiestas (Nov-Dic), San Valentín/bodas (Feb, Abr-Jun)"),
 "Operatoria / restauración":              ([3,3,2,2,3,2,2,3,3,2,3,3], "Estable; picos inicio y cierre de clínicas escolares + cierre fiscal"),
 "Impresión y prótesis clínica":           ([2,3,2,2,3,2,2,3,3,2,3,2], "Clínicas escolares y reposición"),
 "Pulido y acabado":                       ([2,3,2,2,2,2,2,3,3,2,2,2], "Inicio de semestre"),
 "Fresas":                                 ([3,3,2,2,2,2,3,3,3,2,2,2], "Regreso a clases (listas) + consumo continuo"),
 "Equipo y aparatología":                  ([2,1,1,1,2,1,2,2,1,1,3,3], "Buen Fin (Nov) y cierre fiscal (Dic); graduaciones (May-Jun)"),
 "Insumos generales":                      ([2,2,2,2,2,2,2,2,2,2,2,2], "Estable"),
}
# Calendario REAL (generado por recalc_estacionalidad.py desde el export SICAR).
# Si existe calendario_real.json junto a este archivo, sustituye al supuesto por familia.
import json as _json, os as _os
_REAL_PATH = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "calendario_real.json")
FAM_TEMP_REAL = {}
if _os.path.exists(_REAL_PATH):
    with open(_REAL_PATH, encoding="utf-8") as _f:
        FAM_TEMP_REAL = {k: (v["niveles"], v["motivo"]) for k, v in _json.load(_f).items()}

def temporada(fam, seg):
    if fam in FAM_TEMP_REAL: return FAM_TEMP_REAL[fam]
    if fam in FAM_TEMP: return FAM_TEMP[fam]
    return (TEMPORADA.get(seg, [2]*12), "Estable")
