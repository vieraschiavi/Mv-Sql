# © 2026 Martín Viera. Todos los derechos reservados.

"""
equipo.py — MV SQL NLP
==================================================================
Usuarios, roles y permisos.

Esto es lo que separa a MV SQL NLP de conectar Claude a la base por
MCP: con MCP, cualquiera que tenga la credencial ve TODA la base y no
queda registro de nada. Acá cada persona entra con su usuario, ve solo
las tablas que le corresponden, y todo lo que consulta queda auditado.

Sin equipo configurado la app funciona igual que siempre (un solo
usuario, acceso total): la seguridad se activa cuando hace falta, no
molesta al que la instala para probar.

El archivo equipo.json vive junto a la app. Los PIN se guardan
hasheados con PBKDF2-SHA256 y sal por usuario — nunca en texto plano.
==================================================================
"""

import hashlib
import json
import os
import re
import secrets
import time
from datetime import datetime

from conectores import codigo_sql, variantes_sql
from licencia import plan_licencia_vigente

import rutas

RUTA = rutas.en_datos("equipo.json")

# Cuántos usuarios de equipo permite cada plan. La landing lo promete así
# (web/index.html, planes Personal/Profesional: "1 usuario"; Empresa:
# "hasta 5 puestos") — hasta acá no había ningún código que lo hiciera
# cumplir, cualquier plan pago podía cargar equipos sin límite.
#
# None = sin límite (propietario, y durante el trial: la landing promete
# "todo incluido" los 7 días, mismo criterio que funciones_avanzadas_habilitadas
# en licencia.py para stored procedures/optimizador CTE).
LIMITE_PUESTOS_DEFECTO = 1
LIMITE_PUESTOS_EMPRESA = 5


def limite_puestos():
    """Cuántos usuarios de equipo admite la licencia vigente ahora mismo."""
    plan = plan_licencia_vigente()
    if plan is None or plan == "propietario":
        return None
    if plan == "empresa":
        return LIMITE_PUESTOS_EMPRESA
    return LIMITE_PUESTOS_DEFECTO

# Permisos de cada rol. `tablas` con "*" significa todas.
# `limite_filas`: tope de filas por consulta. 0 = SIN tope. El administrador
# (y el modo abierto, que es el dueño) no tiene tope: pedido del dueño, «sin
# límite de tamaño». Los topes de analista y lector son una decisión de
# PERMISOS, no técnica: se pueden cambiar desde el panel del equipo
# (`fijar_limite_filas`) y, cuando recortan, la app avisa con el total real.
ROLES = {
    "admin": {
        "nombre": "Administrador",
        "descripcion": "Acceso total. Gestiona el equipo y ve la auditoría.",
        "tablas": "*", "limite_filas": 0,
        "puede_exportar": True, "puede_sp": True, "ve_auditoria": True,
        "gestiona_equipo": True,
    },
    "analista": {
        "nombre": "Analista",
        "descripcion": "Consulta y exporta las tablas asignadas.",
        "tablas": "*", "limite_filas": 20000,
        "puede_exportar": True, "puede_sp": True, "ve_auditoria": False,
        "gestiona_equipo": False,
    },
    "lector": {
        "nombre": "Lector",
        "descripcion": "Solo consulta. No exporta ni genera procedures.",
        "tablas": "*", "limite_filas": 2000,
        "puede_exportar": False, "puede_sp": False, "ve_auditoria": False,
        "gestiona_equipo": False,
    },
}

ITERACIONES = 120_000


def _hash_pin(pin: str, sal: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(sal),
                               ITERACIONES).hex()


def cargar() -> dict:
    """Configuración del equipo. Si no existe, equipo vacío (modo abierto)."""
    if not os.path.exists(RUTA):
        return {"activo": False, "usuarios": []}
    try:
        with open(RUTA, encoding="utf-8") as f:
            cfg = json.load(f)
        cfg.setdefault("activo", False)
        cfg.setdefault("usuarios", [])
        return cfg
    except (json.JSONDecodeError, OSError):
        return {"activo": False, "usuarios": []}


def guardar(cfg: dict) -> None:
    tmp = RUTA + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.replace(tmp, RUTA)


def crear_usuario(nombre: str, rol: str, pin: str, tablas=None) -> dict:
    """Agrega un usuario. `tablas`=None hereda las del rol."""
    if rol not in ROLES:
        raise ValueError(f"Rol desconocido: {rol}")
    nombre = (nombre or "").strip()
    if not nombre:
        raise ValueError("El nombre no puede estar vacío.")
    # El nombre se muestra después en el panel del equipo, que se renderiza
    # como HTML. Sin esto, un usuario llamado "<img src=x onerror=...>"
    # ejecutaba en el navegador del admin. Se valida acá además de escapar
    # al mostrarlo: la entrada sucia no debería llegar a guardarse.
    if any(c in nombre for c in "<>\"'&"):
        raise ValueError("El nombre no puede tener < > \" ' ni &.")
    if len(nombre) > 60:
        raise ValueError("El nombre no puede pasar de 60 caracteres.")
    if not pin or len(str(pin)) < 4:
        raise ValueError("El PIN debe tener al menos 4 dígitos.")

    cfg = cargar()
    if any(u["nombre"].lower() == nombre.lower() for u in cfg["usuarios"]):
        raise ValueError(f"Ya existe un usuario llamado {nombre}.")

    limite = limite_puestos()
    if limite is not None and len(cfg["usuarios"]) >= limite:
        raise ValueError(
            f"Tu licencia permite hasta {limite} usuario(s) de equipo. "
            "Mejorá tu plan en mvsqlnlp.com para agregar más."
        )

    sal = secrets.token_hex(16)
    usuario = {
        "nombre": nombre, "rol": rol, "sal": sal, "pin": _hash_pin(str(pin), sal),
        "tablas": tablas if tablas is not None else ROLES[rol]["tablas"],
        "creado": datetime.now().isoformat(timespec="seconds"),
    }
    cfg["usuarios"].append(usuario)
    cfg["activo"] = True          # con el primer usuario se activa el control
    guardar(cfg)
    return usuario


def eliminar_usuario(nombre: str) -> None:
    cfg = cargar()
    quedan = [u for u in cfg["usuarios"] if u["nombre"].lower() != nombre.lower()]
    # No dejar el equipo sin ningún administrador: sería imposible volver a entrar.
    if quedan and not any(u["rol"] == "admin" for u in quedan):
        raise ValueError("No podés eliminar al último administrador.")
    cfg["usuarios"] = quedan
    if not quedan:
        cfg["activo"] = False     # sin usuarios, vuelve al modo abierto
    guardar(cfg)


# Freno a la fuerza bruta: un PIN de 4 dígitos son 10.000 combinaciones y en
# modo servidor cualquiera de la red llega a la pantalla de entrada. En memoria
# del proceso: alcanza, porque reiniciar la app es cosa del dueño de la máquina.
INTENTOS_PIN = 5                 # fallos seguidos antes de hacer esperar
ESPERA_PIN = 60                  # segundos del primer freno; se duplica por fallo
ESPERA_PIN_MAX = 900             # tope: 15 minutos
_fallos = {}                     # nombre en minúscula → (fallos seguidos, hasta cuándo)


def espera_pin(nombre: str) -> int:
    """Segundos que faltan para poder volver a probar el PIN de ese usuario."""
    _, hasta = _fallos.get((nombre or "").lower(), (0, 0.0))
    return max(0, int(hasta - time.monotonic() + 0.999))


def autenticar(nombre: str, pin: str):
    """Devuelve el usuario si el PIN es correcto, si no None.

    Con el usuario frenado (`espera_pin` > 0) devuelve None sin mirar el PIN.
    """
    clave = (nombre or "").lower()
    if espera_pin(clave):
        return None
    for u in cargar()["usuarios"]:
        if u["nombre"].lower() == clave:
            esperado = u["pin"]
            calculado = _hash_pin(str(pin), u["sal"])
            # comparación en tiempo constante: no filtra el PIN por timing
            if secrets.compare_digest(esperado, calculado):
                _fallos.pop(clave, None)
                return u
            n = _fallos.get(clave, (0, 0.0))[0] + 1
            demora = (min(ESPERA_PIN * 2 ** min(n - INTENTOS_PIN, 10), ESPERA_PIN_MAX)
                      if n >= INTENTOS_PIN else 0)
            _fallos[clave] = (n, time.monotonic() + demora if demora else 0.0)
            return None
    return None


def limites_filas() -> dict:
    """Tope de filas vigente por rol ({rol: n}, 0 = sin tope).

    Parte de los valores de ROLES y aplica lo que el administrador haya
    cambiado desde el panel (guardado en equipo.json, `limites_filas`).
    """
    guardados = cargar().get("limites_filas") or {}
    efectivos = {}
    for rol, datos in ROLES.items():
        n = guardados.get(rol, datos["limite_filas"])
        try:
            n = int(n)
        except (TypeError, ValueError):
            n = datos["limite_filas"]
        efectivos[rol] = max(0, n)
    return efectivos


def fijar_limite_filas(rol: str, limite) -> None:
    """Cambia el tope de filas de un rol. 0 (o vacío) = sin tope."""
    if rol not in ROLES:
        raise ValueError(f"Rol desconocido: {rol}")
    try:
        n = int(limite or 0)
    except (TypeError, ValueError):
        raise ValueError("El tope de filas tiene que ser un número entero (0 = sin tope).")
    if n < 0:
        raise ValueError("El tope de filas no puede ser negativo (0 = sin tope).")
    cfg = cargar()
    cfg.setdefault("limites_filas", {})[rol] = n
    guardar(cfg)


def permisos(usuario) -> dict:
    """Permisos efectivos. Sin usuario (modo abierto) = acceso total, sin
    tope de filas: es el dueño de la instalación."""
    if not usuario:
        return dict(ROLES["admin"], tablas="*", rol="admin", nombre_usuario="",
                    limite_filas=0)
    base = dict(ROLES.get(usuario["rol"], ROLES["lector"]))
    base["limite_filas"] = limites_filas().get(usuario["rol"], base["limite_filas"])
    base["tablas"] = usuario.get("tablas", base["tablas"])
    base["rol"] = usuario["rol"]
    base["nombre_usuario"] = usuario["nombre"]
    return base


def tablas_visibles(catalogo: dict, perm: dict) -> dict:
    """Recorta el catálogo del esquema a lo que el usuario puede ver.

    Es la defensa real: si la tabla no está en el catálogo, la IA nunca
    se entera de que existe y no puede generar SQL contra ella.
    """
    if perm.get("tablas") == "*":
        return catalogo
    permitidas = {t.lower() for t in perm.get("tablas", [])}
    filtrado = dict(catalogo)
    filtrado["tablas"] = {k: v for k, v in catalogo.get("tablas", {}).items()
                          if k.lower() in permitidas}
    # Las FKs y los joins inferidos también se recortan: una FK a una tabla
    # prohibida lleva su NOMBRE al system prompt (catalogo_a_fichas la escribe
    # como "Relaciones"), así que la IA se enteraba de que 'nomina_sueldos'
    # existe aunque la tabla no estuviera en el catálogo. Solo sobreviven las
    # relaciones donde las dos puntas están permitidas.
    def _ok(fk):
        return (fk.get("tabla_origen", "").lower() in permitidas and
                fk.get("tabla_destino", "").lower() in permitidas)
    filtrado["fks"] = [fk for fk in catalogo.get("fks", []) if _ok(fk)]
    # joins_inferidos es {columna: [tablas que la comparten]}: se recorta cada
    # lista a tablas permitidas y se descarta la columna si quedan menos de 2
    # (un join necesita dos puntas). Así no se filtra el nombre de una tabla
    # prohibida por la puerta de atrás de una relación inferida.
    ji_recortado = {}
    for col, tablas in catalogo.get("joins_inferidos", {}).items():
        visibles = [t for t in tablas if t.lower() in permitidas]
        if len(visibles) > 1:
            ji_recortado[col] = visibles
    filtrado["joins_inferidos"] = ji_recortado
    return filtrado


def puede_consultar_tablas(tablas_usadas, perm: dict) -> tuple:
    """(permitido, tablas_prohibidas) para el SQL ya generado."""
    if perm.get("tablas") == "*":
        return True, []
    permitidas = {t.lower() for t in perm.get("tablas", [])}
    prohibidas = [t for t in tablas_usadas if t.lower() not in permitidas]
    return (not prohibidas), prohibidas


# ── Qué tablas toca un SQL ────────────────────────────────────────────
# Se recorre el código palabra por palabra. Antes eran dos regex («FROM x»,
# «JOIN x») y dejaban afuera «FROM clientes, sueldos», «FROM/**/sueldos»,
# «FROM (sueldos)», «TABLE sueldos» y «WITH sueldos AS (SELECT * FROM sueldos)»,
# donde el nombre del CTE tapaba a la tabla real.
_PALABRA = re.compile(r"[^\W\d][\w$#]*|#[\w#]+|[(),.;{}]|[^\s\w]|\d[\w.]*")
# Después de estas palabras viene una tabla.
_ANTES_DE_TABLA = {"from", "join", "straight_join", "apply", "table"}
# Estas cierran la lista de tablas de un FROM: una coma posterior ya no la sigue.
_FIN_FROM = {"where", "group", "having", "order", "limit", "offset", "fetch", "union",
             "intersect", "except", "minus", "window", "select", "for", "qualify"}
# «FOR SYSTEM_TIME …» y «USE INDEX FOR JOIN|ORDER BY|GROUP BY (…)» van ADENTRO
# de la lista de tablas: no la cierran.
_FOR_DE_TABLA = {"system_time", "join", "order", "group"}
_RESERVADAS = _ANTES_DE_TABLA | _FIN_FROM | {"on", "using", "as", "with", "in"}
# Funciones que arman filas sin leer una tabla. Cualquier otra que aparezca
# donde va una tabla cuenta como tabla: puede leer lo que quiera por dentro, y
# en SQL Server «FROM sueldos (NOLOCK)» es la tabla, no una función.
_FUNCION_SIN_TABLA = re.compile(
    r"(?i)generate_series|generate_subscripts|unnest|openjson|string_split|"
    r"string_to_table|regexp_split_to_table|jsonb?_\w+|xmltable")
# FROM que no lee una tabla: EXTRACT(YEAR FROM x), TRIM(BOTH ' ' FROM x)…
_FUNCION_CON_FROM = {"extract", "trim", "substring", "substr", "overlay", "position"}
# Palabras que pueden venir pegadas a FROM/JOIN antes de la tabla.
_SALTEAR = {"lateral", "only", "{", "oj"}


def _fuera_del_catalogo(partes, motor, base):
    """«otra_base.dbo.clientes» no es la tabla `clientes` del catálogo."""
    if len(partes) > 2:
        return not base or partes[-3].lower() != base.lower()
    if len(partes) == 2:
        esquema = partes[0].lower()
        if motor == "postgres":
            return esquema != "public"
        if motor == "mysql" and base:
            return esquema != base.lower()
    return False


def _tablas_variante(sql, variante, motor, base):
    toks = []                                    # (texto, citado)
    for tipo, txt in codigo_sql(sql, variante):
        if tipo == "cit":
            toks.append((txt, True))
        elif tipo == "lit":
            toks.append(("", True))
        else:
            toks += [(m.group(), False) for m in _PALABRA.finditer(txt)]

    def clave(j):
        """La palabra en minúscula si es código sin citar; si no, ""."""
        return toks[j][0].lower() if 0 <= j < len(toks) and not toks[j][1] else ""

    def es_nombre(j):
        return 0 <= j < len(toks) and bool(toks[j][0]) and (
            toks[j][1] or toks[j][0][0].isalpha() or toks[j][0][0] in "_#")

    # En PostgreSQL y MySQL un CTE sin RECURSIVE no se ve a sí mismo: adentro
    # de su propio cuerpo ese nombre es la tabla real.
    recursivo_implicito = variante in ("ansi", "tsql")
    vistas = []
    # Un nivel por paréntesis: espera tabla, sigue en el FROM, qué lo abrió,
    # CTEs visibles, si el WITH es recursivo y el CTE que este paréntesis define.
    def nivel(espera=False, funcion="", define=None):
        return {"espera": espera, "from": espera, "funcion": funcion, "ctes": set(),
                "recursivo": recursivo_implicito, "define": define}

    pila = [nivel()]
    i, n = 0, len(toks)
    while i < n:
        act, k = pila[-1], clave(i)
        if k == "(":
            if act["espera"]:
                sub = clave(i + 1) in ("select", "with", "values", "table")
                pila.append(nivel(espera=not sub))
                act["espera"] = False
            else:
                pila.append(nivel(funcion=clave(i - 1)))
            i += 1
            continue
        if k == ")":
            if len(pila) > 1:
                cerrado = pila.pop()
                if cerrado["define"]:
                    pila[-1]["ctes"].add(cerrado["define"])
            i += 1
            continue
        if k == "recursive" and clave(i - 1) == "with":
            act["recursivo"] = True
        # «nombre [(cols)] AS [NOT] [MATERIALIZED] (» detrás de WITH o de una coma
        if es_nombre(i) and not act["espera"] and clave(i - 1) in ("with", "recursive", ","):
            j = i + 1
            if clave(j) == "(":
                while j < n and clave(j) != ")":
                    j += 1
                j += 1
            if clave(j) == "as":
                j += 1
                while clave(j) in ("not", "materialized"):
                    j += 1
                if clave(j) == "(":
                    cte = toks[i][0].lower()
                    if act["recursivo"]:
                        act["ctes"].add(cte)
                    pila.append(nivel(define=cte))
                    i = j + 1
                    continue
        if act["espera"]:
            if k in _SALTEAR and es_nombre(i + 1):
                i += 1
                continue
            act["espera"] = False
            if es_nombre(i) and k not in _RESERVADAS:
                partes, j = [toks[i][0]], i + 1
                while clave(j) == ".":           # a..b (SQL Server) también vale
                    if es_nombre(j + 1):
                        partes.append(toks[j + 1][0])
                        j += 2
                    else:
                        partes.append("")
                        j += 1
                if clave(j) != "(" or not _FUNCION_SIN_TABLA.fullmatch(partes[-1]):
                    es_cte = len(partes) == 1 and any(
                        partes[0].lower() in p["ctes"] for p in pila)
                    nombre = (".".join(partes) if _fuera_del_catalogo(partes, motor, base)
                              else partes[-1])
                    if not es_cte and nombre not in vistas:
                        vistas.append(nombre)
                i = j
                continue
        if k in _ANTES_DE_TABLA and not (k == "apply" and clave(i - 1) not in ("cross", "outer")) \
                and not (k == "join" and clave(i - 1) == "for"):
            distinto = k == "from" and clave(i - 1) == "distinct" and clave(i - 2) in ("is", "not")
            if not distinto and not (k == "from" and act["funcion"] in _FUNCION_CON_FROM):
                act["espera"] = act["from"] = True
        elif k == "in" and variante == "ansi" and es_nombre(i + 1):   # SQLite: «x IN sueldos»
            act["espera"] = True
        elif k == "," and act["from"]:
            act["espera"] = True
        elif k in _FIN_FROM and clave(i - 1) != "for" and not (
                k == "for" and clave(i + 1) in _FOR_DE_TABLA):
            act["from"] = False
        i += 1
    return vistas


def tablas_en_sql(sql: str, motor: str = None, base: str = None) -> list:
    """Tablas que un SQL referencia de verdad (FROM/JOIN), sin los CTE.

    Es lo que hay que chequear contra los permisos: no alcanza con mirar
    qué tablas conoce la IA (eso solo limita lo que puede GENERAR), porque
    una celda SQL de cuaderno la escribe el usuario a mano y puede nombrar
    cualquier tabla. Se extrae acá, en el módulo de permisos, para que el
    control sea el mismo venga el SQL de la IA o del teclado del usuario.

    `motor` y `base` (los de la conexión) dicen cómo leer comillas y qué
    esquema es el del catálogo; una tabla de otra base sale con su nombre
    completo, así nunca pasa por la homónima permitida.
    """
    vistas = []
    for variante in variantes_sql(motor):
        for t in _tablas_variante(sql or "", variante, motor, base):
            if t not in vistas:
                vistas.append(t)
    return vistas


def conexion_de(motor_mvsql) -> tuple:
    """(motor, base) de la conexión activa, para leer el SQL como lo lee ella."""
    cx = getattr(motor_mvsql, "cx", None)
    return getattr(cx, "motor", None), (getattr(cx, "params", None) or {}).get("base")


def puede_consultar_sql(sql: str, perm: dict, motor: str = None, base: str = None) -> tuple:
    """(permitido, tablas_prohibidas) a partir del SQL crudo.

    Combina la extracción de tablas reales con el chequeo de permisos: es
    la barrera correcta para cualquier SQL que se vaya a ejecutar, sin
    depender de que quien llama sepa qué tablas toca.
    """
    return puede_consultar_tablas(tablas_en_sql(sql, motor, base), perm)
