# © 2026 Martín Viera. Todos los derechos reservados.

"""
conectores.py — MV SQL NLP
==================================================================
Conector universal de bases de datos. El objetivo: adaptarse al 100%
de las bases relacionales del cliente sin tocar código.

Motores soportados:
  - SQLite            (archivo local — incluida la demo)
  - SQL Server        (pyodbc, ODBC Driver 17/18)
  - Microsoft Fabric  (pyodbc + Entra ID — ver docs/FABRIC.md)
  - MySQL / MariaDB   (pymysql)
  - PostgreSQL        (psycopg2)

Cada motor implementa la misma interfaz:
  conectar() -> extraer_catalogo() -> ejecutar(sql, limite)
y el resto del sistema (RAG, generación, validador, UI) no cambia.
==================================================================
"""

import os
import re
import sqlite3
from urllib.request import pathname2url

from catalogo import extraer_catalogo_sqlite, extraer_catalogo_mssql


class SQLNoPermitido(Exception):
    """El SQL que se intentó ejecutar no es de solo lectura."""


# Operaciones que nunca se ejecutan. Se matchean con \b (límite de
# palabra) y no como substring con espacio: "delete " no matchea
# "DELETE\nFROM" ni "DELETE\tFROM", y esa era justamente la forma de
# saltearse el filtro que hacía motor.py.
#
# La lista es deliberadamente corta. Como acá arriba ya se exige un solo
# statement que empiece con SELECT/WITH, lo único que queda por frenar es
# un CTE modificador (WITH x AS (DELETE ... RETURNING) SELECT ...), que es
# el caso real que sí pasa esos dos chequeos. Agregar palabras "por las
# dudas" tiene costo: REPLACE(), por ejemplo, es una función de texto
# legítima en un SELECT, y bloquearla rompería consultas válidas del
# cliente. Por eso REPLACE solo se frena en su forma peligrosa
# (REPLACE INTO), y no se filtran SET/CALL/DO/LOAD, que no pueden
# aparecer como statement con las dos reglas de arriba puestas.
_PROHIBIDAS = re.compile(
    r"\b(insert|update|delete|drop|alter|truncate|create|"
    r"exec|execute|merge|grant|revoke|attach|detach|vacuum|reindex|pragma|"
    # 'into' cubre las tres formas de ESCRITURA que arrancan con SELECT y
    # pasarían el prefijo: 'SELECT ... INTO OUTFILE/DUMPFILE' (MySQL escribe
    # un archivo en el server → RCE), 'REPLACE INTO', y 'SELECT ... INTO
    # tabla' (SQL Server/Postgres crean una tabla). Un 'into' dentro de un
    # literal de texto no dispara: los literales se sacan antes de buscar.
    r"into|"
    # Funciones de lectura/escritura del filesystem del server. Son SELECT
    # puros, así que la barrera vieja los dejaba pasar y filtraban /etc/passwd
    # o escribían archivos con las credenciales del cliente.
    r"load_file|outfile|dumpfile|sys_exec|sys_eval|"     # MySQL
    r"pg_read_\w+|pg_ls_\w+|pg_stat_file|"               # Postgres: archivos
    r"lo_export|lo_import|"
    # Postgres: funciones que ejecutan el SQL que reciben como TEXTO. Nada de
    # lo que va adentro de ese texto se puede controlar, ni los permisos.
    r"dblink\w*|(?:query|table|schema|database|cursor)_to_xml\w*|ts_stat|"
    r"crosstab\w*|connectby|xpath_table|"
    r"set_config|pg_terminate_backend|pg_cancel_backend|pg_reload_conf|"
    r"openrowset|opendatasource|openquery|xp_cmdshell|"  # SQL Server
    r"load_extension|"                                   # SQLite
    r"utl_file|dbms_)"                                   # Oracle (por si acaso)
    r"\b"
    r"|\bxp_|\bsp_executesql",
    re.IGNORECASE,
)

# SQL Server no necesita ';' para encadenar sentencias: «SELECT 1 SHUTDOWN» es
# un batch válido. Estas son palabras reservadas de T-SQL: sin corchetes no
# pueden ser una columna, así que ahí no hay falso positivo posible.
_PROHIBIDAS_TSQL = re.compile(
    r"\b(backup|restore|dbcc|kill|deny|shutdown|reconfigure|waitfor|writetext|"
    r"updatetext|setuser|trigger|declare|set)\b", re.IGNORECASE)


# Versión rápida para ENTENDER un SQL (control_resultado busca los JOIN con
# esto). NO sirve como barrera: ver codigo_sql() más abajo.
_COMENTARIO_BLOQUE = re.compile(r"/\*.*?\*/", re.DOTALL)
_COMENTARIO_LINEA = re.compile(r"--[^\n]*")
_LITERAL = re.compile(r"'(?:[^']|'')*'")


def _sin_comentarios(sql):
    return _COMENTARIO_LINEA.sub(" ", _COMENTARIO_BLOQUE.sub(" ", sql))


def _sin_literales(sql):
    return _LITERAL.sub("''", sql)


# ── Lectura del SQL carácter por carácter ─────────────────────────────
# Antes se sacaban los comentarios con una regex y DESPUÉS los literales, y ese
# orden se podía dar vuelta: en «SELECT '--' DROP TABLE clientes» el «--» está
# adentro de un texto, pero la regex lo tomaba por comentario y borraba el DROP
# antes de mirarlo. SQL Server lo ejecutaba. La única forma de saber qué es
# texto, qué es comentario y qué es código es leer de izquierda a derecha, y
# con las reglas del motor: cada uno cita distinto.
#
# Variantes: "ansi" (SQLite), "tsql", "postgres", "mysql" y "mysql_sin_barra"
# (MySQL con NO_BACKSLASH_ESCAPES: ahí la barra invertida no escapa).
_VARIANTES = {
    "sqlite": ("ansi",),
    "sqlserver": ("tsql",),
    "fabric": ("tsql",),
    "postgres": ("postgres",),
    "mysql": ("mysql", "mysql_sin_barra"),
}
_TODAS = ("ansi", "tsql", "postgres", "mysql", "mysql_sin_barra")
_DOLAR = re.compile(r"\$(?:[^\W\d]\w*)?\$")


def variantes_sql(motor=None):
    """Cómo hay que leer el SQL de ese motor. Sin motor, de todas las formas."""
    return _VARIANTES.get(motor, _TODAS)


def _fin_cita(sql, i, cierre, barra):
    """Índice siguiente al cierre de la cita que empieza en i (o el final)."""
    n = len(sql)
    j = i + 1
    while j < n:
        if barra and sql[j] == "\\":
            j += 2
        elif sql[j] == cierre:
            if sql[j + 1:j + 2] != cierre:
                return j + 1
            j += 2                               # comilla duplicada = escapada
        else:
            j += 1
    return n


def _fin_comentario(sql, i, anidado):
    """Índice siguiente al «*/» del comentario que empieza en i (o el final)."""
    n, j, nivel = len(sql), i + 2, 1
    while j < n:
        if sql.startswith("*/", j):
            nivel, j = nivel - 1, j + 2
            if not nivel:
                return j
        elif anidado and sql.startswith("/*", j):
            nivel, j = nivel + 1, j + 2
        else:
            j += 1
    return n


def codigo_sql(sql, variante="ansi"):
    """[(tipo, texto)] con lo que el motor lee como código.

    Tipos: "cod" (código tal cual), "cit" (identificador citado, sin las
    comillas) y "lit" (un texto: su contenido no se devuelve). Los
    comentarios salen como un espacio.
    """
    mysql = variante.startswith("mysql")
    barra = variante == "mysql"
    salida, n, i, ini = [], len(sql), 0, 0

    def cortar(hasta):
        if hasta > ini:
            salida.append(("cod", sql[ini:hasta]))

    while i < n:
        c = sql[i]
        pieza = None
        if c == "'":
            previo = sql[i - 1:i].lower() if i else ""
            suelta = not re.match(r"\w", sql[i - 2:i - 1] if i > 1 else " ")
            escapa = barra or (variante == "postgres" and previo == "e" and suelta)
            fin, pieza = _fin_cita(sql, i, "'", escapa), ("lit", "")
        elif c == '"' or (c == "`" and variante not in ("postgres", "tsql")):
            fin = _fin_cita(sql, i, c, barra and c == '"')
            pieza = ("cit", sql[i + 1:fin - 1].replace(c * 2, c))
        elif c == "[" and variante in ("ansi", "tsql"):
            fin = _fin_cita(sql, i, "]", False) if variante == "tsql" else (sql.find("]", i) + 1 or n)
            pieza = ("cit", sql[i + 1:fin - 1])
        elif sql.startswith("/*", i):
            fin, pieza = _fin_comentario(sql, i, variante in ("tsql", "postgres")), ("cod", " ")
        elif (sql.startswith("--", i) and (not mysql or i + 2 >= n or sql[i + 2] <= " ")) or \
                (c == "#" and mysql):
            fin = sql.find("\n", i)
            fin, pieza = (n if fin < 0 else fin), ("cod", " ")
        elif c == "$" and variante == "postgres" and not re.match(r"\w", sql[i - 1:i] or " "):
            m = _DOLAR.match(sql, i)
            if m:
                cierre = sql.find(m.group(), m.end())
                fin, pieza = (n if cierre < 0 else cierre + len(m.group())), ("lit", "")
        if pieza is None:
            i += 1
            continue
        cortar(i)
        salida.append(pieza)
        i = ini = fin
    cortar(n)
    return salida


def _para_buscar(piezas, con_citados=True):
    """El código como texto, con los literales vacíos y sin signos en lo citado."""
    partes = []
    for tipo, txt in piezas:
        if tipo == "cod":
            partes.append(txt)
        elif tipo == "lit":
            partes.append("''")
        else:
            partes.append('"' + (re.sub(r"[^\w\s]", " ", txt) if con_citados else "") + '"')
    return "".join(partes)


def asegurar_solo_lectura(sql, motor=None):
    """Barrera de solo-lectura, en el punto de ejecución.

    Antes esto vivía solo en motor.py (el orquestador). Cualquier camino
    que no pasara por ahí — por ejemplo una celda SQL de un cuaderno, que
    se guarda en un JSON local sin validar — llegaba al cursor sin
    control. Ahora la regla se aplica acá, que es por donde pasan todos
    los caminos sin excepción.

    `motor` dice cómo leer comillas y comentarios. Sin motor se lee de todas
    las formas y alcanza con que UNA encuentre algo prohibido.

    Lanza SQLNoPermitido si el SQL no es una lectura pura.
    """
    if not sql or not sql.strip():
        raise SQLNoPermitido("La consulta está vacía.")
    for variante in variantes_sql(motor):
        _asegurar_variante(sql, variante)
    return True


def _asegurar_variante(sql, variante):
    # «/*! … */» y «/*M! … */» parecen comentarios y MySQL/MariaDB los EJECUTA.
    if variante.startswith("mysql") and re.search(r"/\*M?!", sql):
        raise SQLNoPermitido(
            "No se permiten comentarios ejecutables («/*! … */»).")
    # U&"p\0067_read_file": un nombre escrito con códigos no se puede revisar.
    if variante == "postgres" and re.search(r"(?i)\bu&\"", sql):
        raise SQLNoPermitido(
            "No se permiten identificadores escritos con códigos Unicode (U&).")

    piezas = codigo_sql(sql, variante)
    # Sobre la versión sin literales se buscan ';' y operaciones: un ';' o un
    # 'into' escondido dentro de un string de datos ni ayuda a un atacante ni
    # debe frenar una consulta legítima que solo lo lleva como texto.
    sin_lit = _para_buscar(piezas).strip()

    # Un solo statement: un ";" con algo después es encadenamiento
    # ("SELECT 1; DROP TABLE x"). El ";" final suelto es inofensivo.
    if ";" in sin_lit.rstrip().rstrip(";"):
        raise SQLNoPermitido(
            "No se permite ejecutar varias sentencias en una sola consulta.")

    if not re.match(r"^\s*(select|with)\b", sin_lit, re.IGNORECASE):
        raise SQLNoPermitido(
            "MV SQL NLP es de solo lectura: la consulta debe empezar con "
            "SELECT o WITH.")

    hallada = _PROHIBIDAS.search(sin_lit)
    if not hallada and variante == "tsql":
        hallada = _PROHIBIDAS_TSQL.search(_para_buscar(piezas, con_citados=False))
    if hallada:
        raise SQLNoPermitido(
            f"Operación no permitida: '{hallada.group(0).strip()}'. "
            "MV SQL NLP nunca modifica tu base de datos.")


MOTORES = {
    "sqlite":    {"nombre": "SQLite (archivo)",   "dialecto": "SQLite"},
    "sqlserver": {"nombre": "SQL Server",         "dialecto": "SQL Server (T-SQL)"},
    "fabric":    {"nombre": "Microsoft Fabric",   "dialecto": "SQL Server (T-SQL)"},
    "mysql":     {"nombre": "MySQL / MariaDB",    "dialecto": "MySQL"},
    "postgres":  {"nombre": "PostgreSQL",         "dialecto": "PostgreSQL"},
}

# ──────────────────────────────────────────────────────────────
# Microsoft Fabric
# ──────────────────────────────────────────────────────────────
# El SQL analytics endpoint de un Lakehouse y el de un Warehouse hablan
# TDS, el mismo protocolo que SQL Server, en el 1433. O sea que pyodbc y
# todo el resto del motor (dialecto T-SQL, TOP, catálogo por sys.*)
# sirven tal cual. Lo único distinto —y es lo que hace falta agregar— es
# CÓMO se autentica: Fabric NO acepta usuario y contraseña de SQL. Solo
# Entra ID (el ex Azure AD).
#
# Por eso esto no es un motor nuevo de verdad: es el de SQL Server con
# otra forma de entrar. Comparte dialecto a propósito, así el prompt de
# generación, _aplicar_limite y el extractor de catálogo no se enteran.

#: Modos de autenticación, en el orden en que conviene ofrecerlos.
AUTH_FABRIC = {
    # Lo que usa una persona desde su laptop: abre el navegador y resuelve
    # MFA ahí. No hay secreto que guardar en ningún lado.
    "interactivo": "ActiveDirectoryInteractive",
    # Lo que usa un agente, un job o cualquier cosa desatendida: el
    # usuario es el Application (client) ID y la contraseña es el secreto
    # del app registration. Ese service principal tiene que estar agregado
    # al workspace de Fabric con permiso de lectura.
    "spn": "ActiveDirectoryServicePrincipal",
    # Dentro de un notebook de Fabric, de una VM de Azure o con `az login`
    # hecho: el driver encuentra la identidad solo. Sin credenciales.
    "automatico": "ActiveDirectoryDefault",
}

#: Driver mínimo. El 17 no soporta ActiveDirectoryDefault, así que pedir
#: el 18 evita un fallo que aparece recién al conectar y culpa a la red.
DRIVER_FABRIC = "ODBC Driver 18 for SQL Server"


def cadena_fabric(servidor, base, auth="interactivo", usuario=None,
                  password=None, driver=None):
    """Arma la cadena ODBC para el SQL endpoint de Fabric.

    Función aparte y pura —no abre nada— porque es el punto donde se
    decide la postura de seguridad de la conexión, y eso se tiene que
    poder probar sin un tenant de Azure delante.

    Dos invariantes que NO se negocian:

      * `Encrypt=yes`. Fabric va por internet; sin cifrar, las consultas
        y los datos del cliente viajan en claro.
      * NUNCA `TrustServerCertificate=yes`. En el SQL Server de acá al
        lado eso se usa porque los servidores internos tienen
        certificados autofirmados. Fabric tiene un certificado público de
        verdad, así que aceptarle cualquiera solo sirve para que un
        intermediario se haga pasar por Microsoft. Es la diferencia entre
        "cifrado" y "cifrado con alguien que sabés quién es".
    """
    if auth not in AUTH_FABRIC:
        raise ValueError(
            f"Modo de autenticación desconocido: {auth!r}. "
            f"Usá uno de: {', '.join(AUTH_FABRIC)}")
    if not servidor:
        raise ValueError(
            "Falta el servidor. Copialo del portal de Fabric: en el Lakehouse "
            "o el Warehouse, Settings → SQL analytics endpoint → SQL "
            "connection string (termina en .datawarehouse.fabric.microsoft.com).")
    if not base:
        raise ValueError("Falta el nombre del Lakehouse o Warehouse.")

    partes = [
        f"DRIVER={{{driver or DRIVER_FABRIC}}}",
        f"SERVER={servidor}",
        f"DATABASE={base}",
        f"Authentication={AUTH_FABRIC[auth]}",
        "Encrypt=yes",
        # El navegador de la autenticación interactiva se lleva su tiempo:
        # con los 30 de siempre, cerrar sesión y volver a loguearse llega
        # tarde y el error dice "timeout", que manda a mirar la red.
        f"Connection Timeout={60 if auth == 'interactivo' else 30}",
    ]

    if auth == "spn":
        if not usuario or not password:
            raise ValueError(
                "El modo service principal necesita el Application (client) ID "
                "como usuario y el secreto del app registration como password.")
        partes += [f"UID={usuario}", f"PWD={password}"]
    elif auth == "interactivo" and usuario:
        # Opcional: precarga el mail en la pantalla de Microsoft.
        partes.append(f"UID={usuario}")

    return ";".join(partes) + ";"



class ConexionBD:
    """Conexión + catálogo + ejecución segura, para cualquier motor soportado."""

    def __init__(self, motor, ruta=None, servidor=None, puerto=None,
                 base=None, usuario=None, password=None, driver=None,
                 ssh=None, auth=None):
        """ssh: dict opcional para conectarse a través de un túnel SSH
        {host, puerto, usuario, password | clave_privada}. Sirve cuando la
        base no está expuesta a internet y solo se llega por el servidor
        de la empresa — que es como debería estar siempre."""
        self.motor = motor
        self.dialecto = MOTORES[motor]["dialecto"]
        self.ruta = ruta
        self.params = dict(servidor=servidor, puerto=puerto, base=base,
                           usuario=usuario, password=password, driver=driver,
                           auth=auth)
        self.ssh = ssh or None
        self._tunel = None
        self._con = None
        # Qué pasó con el tope en la última ejecución (ver ejecutar()).
        self.ultimo_recorte = None

    # ── túnel SSH (opcional) ──────────────────────────────────
    def _abrir_tunel(self):
        """Levanta el túnel y reapunta host/puerto al extremo local.

        Requiere `pip install sshtunnel`. Si no está instalado se avisa
        con un mensaje accionable en vez de un ImportError críptico.
        """
        try:
            from sshtunnel import SSHTunnelForwarder
        except ImportError:
            raise RuntimeError(
                "Para usar túnel SSH instalá el paquete: pip install sshtunnel")

        s = self.ssh
        destino_host = self.params["servidor"] or "127.0.0.1"
        destino_puerto = int(self.params["puerto"] or
                             MOTORES[self.motor].get("puerto_default") or 0)
        if not destino_puerto:
            raise RuntimeError("Indicá el puerto de la base para usar túnel SSH.")

        kwargs = dict(
            ssh_username=s.get("usuario"),
            remote_bind_address=(destino_host, destino_puerto),
        )
        if s.get("clave_privada"):
            kwargs["ssh_pkey"] = s["clave_privada"]
            if s.get("passphrase"):
                kwargs["ssh_private_key_password"] = s["passphrase"]
        else:
            kwargs["ssh_password"] = s.get("password")

        self._tunel = SSHTunnelForwarder(
            (s.get("host"), int(s.get("puerto") or 22)), **kwargs)
        self._tunel.start()
        # a partir de acá la base se ve en localhost:<puerto_local>
        self.params["servidor"] = "127.0.0.1"
        self.params["puerto"] = self._tunel.local_bind_port

    # ── conexión ──────────────────────────────────────────────
    def conectar(self):
        if self.ssh and self.motor != "sqlite":
            self._abrir_tunel()
        p = self.params
        if self.motor == "sqlite":
            # mode=ro: el propio SQLite rechaza cualquier escritura, sin
            # depender de que el SQL se haya validado antes. Se arma la URI
            # con pathname2url para que ande igual con rutas de Windows y
            # con espacios en el nombre.
            uri = f"file:{pathname2url(os.path.abspath(self.ruta))}?mode=ro"
            try:
                self._con = sqlite3.connect(uri, uri=True, check_same_thread=False)
            except sqlite3.OperationalError as e:
                # mode=ro no crea el archivo si no existe (a diferencia del
                # connect común, que devolvía una base vacía y dejaba al
                # usuario mirando "0 tablas" sin entender por qué).
                if not os.path.exists(self.ruta):
                    raise FileNotFoundError(
                        f"No se encontró la base de datos: {self.ruta}\n"
                        "Revisá la ruta. Si querés probar sin base propia, "
                        "generá la demo con: python generar_db_demo.py") from e
                raise
        elif self.motor == "sqlserver":
            import pyodbc
            driver = p["driver"] or "ODBC Driver 17 for SQL Server"
            servidor = p["servidor"] + (f",{p['puerto']}" if p.get("puerto") else "")
            cadena = (f"DRIVER={{{driver}}};SERVER={servidor};DATABASE={p['base']};"
                      f"UID={p['usuario']};PWD={p['password']};"
                      f"TrustServerCertificate=yes;Connection Timeout=30;")
            self._con = pyodbc.connect(cadena, readonly=True)
        elif self.motor == "fabric":
            import pyodbc
            self._con = pyodbc.connect(
                cadena_fabric(servidor=p["servidor"], base=p["base"],
                              auth=p.get("auth") or "interactivo",
                              usuario=p.get("usuario"), password=p.get("password"),
                              driver=p.get("driver")),
                readonly=True)
        elif self.motor == "mysql":
            import pymysql
            self._con = pymysql.connect(
                host=p["servidor"], port=int(p.get("puerto") or 3306),
                database=p["base"], user=p["usuario"], password=p["password"],
                connect_timeout=30, read_timeout=120)
            # Read-only a nivel sesión, igual que ya se hacía en Postgres y
            # SQL Server. Es defensa en profundidad: la barrera principal es
            # asegurar_solo_lectura(). Si el servidor es viejo y no soporta
            # la sentencia, se sigue igual en vez de dejar al cliente sin
            # poder conectarse.
            try:
                with self._con.cursor() as _c:
                    _c.execute("SET SESSION TRANSACTION READ ONLY")
            except Exception:
                pass
        elif self.motor == "postgres":
            import psycopg2
            self._con = psycopg2.connect(
                host=p["servidor"], port=int(p.get("puerto") or 5432),
                dbname=p["base"], user=p["usuario"], password=p["password"],
                connect_timeout=30)
            self._con.set_session(readonly=True)
        else:
            raise ValueError(f"Motor no soportado: {self.motor}")
        return self

    def cerrar(self):
        if self._con is not None:
            try:
                self._con.close()
            finally:
                self._con = None
        # el túnel se cierra siempre, aunque la conexión ya estuviera caída:
        # dejarlo abierto deja un puerto escuchando en la máquina del cliente
        if self._tunel is not None:
            try:
                self._tunel.stop()
            finally:
                self._tunel = None

    # ── catálogo ──────────────────────────────────────────────
    def extraer_catalogo(self):
        if self.motor == "sqlite":
            return extraer_catalogo_sqlite(self.ruta)
        if self.motor in ("sqlserver", "fabric"):
            # Mismo extractor: Fabric expone las mismas vistas sys.*. Lo que
            # cambia es QUÉ tienen adentro, y de eso se ocupa catalogo.py.
            return extraer_catalogo_mssql(self._con)
        if self.motor in ("mysql", "postgres"):
            return _extraer_catalogo_information_schema(self._con, self.motor,
                                                        self.params.get("base"))
        raise ValueError(self.motor)

    # ── ejecución segura ──────────────────────────────────────
    @property
    def marcador_param(self):
        """Marcador de parámetros del driver: '?' o '%s' según el motor."""
        return "%s" if self.motor in ("mysql", "postgres") else "?"

    def ejecutar(self, sql, limite=5000, params=None):
        """Ejecuta un SELECT y devuelve (columnas, filas, sql_ejecutado).

        `limite` None o 0 = SIN tope: no se agrega TOP/LIMIT y se traen
        todas las filas (de a bloques, sin cortar). Es lo que usa el dueño /
        administrador y el modo abierto. Un número > 0 es un tope explícito
        (los roles restringidos): si recorta, queda anotado en
        `self.ultimo_recorte` con el total real para poder AVISARLO — nunca
        un recorte mudo.

        `params` permite consultas parametrizadas (las variables de los
        cuadernos): el valor viaja aparte del SQL, así que su contenido
        nunca se interpreta como código.

        Lanza SQLNoPermitido si el SQL no es de solo lectura: la barrera
        está acá, en el punto de ejecución, y no solo en motor.py. Vale
        igual con o sin tope.
        """
        asegurar_solo_lectura(sql, self.motor)
        tope = tope_filas(limite)
        original = sql
        # Con tope se pide UNA fila de más: que vuelva es la prueba de que
        # el resultado tiene más y hay que avisar.
        if tope:
            sql = _aplicar_limite(sql, self.dialecto, tope + 1)
        cur = self._con.cursor()
        try:
            if params:
                cur.execute(sql, tuple(params))
            else:
                cur.execute(sql)
        except Exception:
            # En PostgreSQL un error deja la transacción abortada y TODA
            # consulta siguiente falla con InFailedSqlTransaction hasta
            # reconectar: una consulta mal escrita dejaba la sesión inservible.
            if self.motor == "postgres":
                try:
                    self._con.rollback()
                except Exception:           # noqa: BLE001 — el error que importa es el de arriba
                    pass
            raise
        cols = [d[0] for d in cur.description]
        if tope:
            # fetchmany en vez de fetchall: red de seguridad si el tope no
            # se pudo inyectar en el SQL. _aplicar_limite no puede meter TOP
            # en una consulta que empieza con WITH (SQL Server) y el prompt
            # pide CTEs, así que sin esto una consulta con CTE traía la tabla
            # entera a memoria.
            filas = [tuple(r) for r in cur.fetchmany(tope + 1)]
        else:
            filas = []
            while True:
                bloque = cur.fetchmany(_BLOQUE_FILAS)
                if not bloque:
                    break
                filas.extend(tuple(r) for r in bloque)
        if self.motor == "postgres":
            self._con.rollback()  # cerrar la transacción read-only
        recortado = bool(tope) and len(filas) > tope
        total = len(filas)
        if recortado:
            filas = filas[:tope]
            total = self.contar(original, params)
        self.ultimo_recorte = {"recortado": recortado, "tope": tope,
                               "total": total, "filas": len(filas)}
        return cols, filas, sql

    def contar(self, sql, params=None):
        """Total real de filas de un SELECT, o None si no se pudo contar.

        Primero `SELECT COUNT(*) FROM (<sql>) t`. SQL Server no acepta un
        WITH adentro de una subconsulta: ahí (o si el COUNT falla por otra
        razón) se recorre el cursor contando de a bloques, sin guardar las
        filas. Todo pasa por la misma barrera de solo lectura.
        """
        asegurar_solo_lectura(sql, self.motor)
        # Sin tocar comentarios ni literales (sacarlos podría cambiar un
        # '--' dentro de un texto). Los saltos de línea alrededor alcanzan
        # para que un comentario de línea final no se coma el paréntesis.
        base = sql.strip().rstrip(";").strip()
        intentos = []
        if not re.match(r"(?i)^\s*with\b", base) or "sql server" not in self.dialecto.lower():
            intentos.append(f"SELECT COUNT(*) FROM (\n{base}\n) t")
        intentos.append(None)                    # recorrer el cursor
        for q in intentos:
            try:
                cur = self._con.cursor()
                a_correr = q if q else base
                asegurar_solo_lectura(a_correr, self.motor)
                if params:
                    cur.execute(a_correr, tuple(params))
                else:
                    cur.execute(a_correr)
                if q:
                    total = int(cur.fetchone()[0])
                else:
                    total = 0
                    while True:
                        bloque = cur.fetchmany(_BLOQUE_FILAS)
                        if not bloque:
                            break
                        total += len(bloque)
                if self.motor == "postgres":
                    self._con.rollback()
                return total
            except Exception:
                if self.motor == "postgres":
                    try:
                        self._con.rollback()
                    except Exception:
                        pass
                continue
        return None


#: Filas por bloque al traer un resultado sin tope (memoria acotada por
#: vuelta del driver, no por el tamaño total).
_BLOQUE_FILAS = 50_000


def tope_filas(limite):
    """Normaliza un tope: None/0/negativo/no numérico = sin tope (None)."""
    try:
        n = int(limite) if limite is not None else 0
    except (TypeError, ValueError):
        n = 0
    return n if n > 0 else None


def _aplicar_limite(sql, dialecto, limite):
    """Fuerza un tope de filas si la consulta no lo trae."""
    s = sql.lower()
    if "sql server" in dialecto.lower():
        if " top " not in s and "offset " not in s and "fetch " not in s:
            sql = re.sub(r"(?i)^(\s*select\s+)(distinct\s+)?",
                         lambda m: m.group(1) + (m.group(2) or "") + f"TOP {limite} ",
                         sql, count=1)
    else:
        if not re.search(r"\blimit\s+\d+", s):
            sql = sql.rstrip("; \n") + f"\nLIMIT {limite}"
    return sql


def _extraer_catalogo_information_schema(con, motor, base):
    """Catálogo genérico vía INFORMATION_SCHEMA (MySQL y PostgreSQL)."""
    cur = con.cursor()
    catalogo = {"tablas": {}, "fks": [], "joins_inferidos": {}}

    if motor == "mysql":
        filtro_schema, param = "table_schema = %s", (base,)
        q_fks = """
            SELECT table_name, column_name, referenced_table_name, referenced_column_name
            FROM information_schema.key_column_usage
            WHERE referenced_table_name IS NOT NULL AND table_schema = %s"""
    else:  # postgres
        filtro_schema, param = "table_schema = 'public'", ()
        q_fks = """
            SELECT tc.table_name, kcu.column_name, ccu.table_name, ccu.column_name
            FROM information_schema.table_constraints tc
            JOIN information_schema.key_column_usage kcu
              ON tc.constraint_name = kcu.constraint_name
            JOIN information_schema.constraint_column_usage ccu
              ON tc.constraint_name = ccu.constraint_name
            WHERE tc.constraint_type = 'FOREIGN KEY' AND tc.table_schema = 'public'"""

    cur.execute(f"""
        SELECT table_name, column_name, data_type,
               CASE WHEN is_nullable = 'YES' THEN 1 ELSE 0 END
        FROM information_schema.columns
        WHERE {filtro_schema}
        ORDER BY table_name, ordinal_position""", param)
    columnas_por_tabla = {}
    for tabla, columna, tipo, nullable in cur.fetchall():
        catalogo["tablas"].setdefault(tabla, {"columnas": [], "n_filas": None, "muestras": {}})
        catalogo["tablas"][tabla]["columnas"].append(
            {"columna": columna, "tipo": tipo, "nullable": bool(nullable), "pk": False})
        columnas_por_tabla.setdefault(tabla, []).append(columna)

    # PKs
    if motor == "mysql":
        cur.execute("""
            SELECT table_name, column_name FROM information_schema.key_column_usage
            WHERE constraint_name = 'PRIMARY' AND table_schema = %s""", (base,))
    else:
        cur.execute("""
            SELECT tc.table_name, kcu.column_name
            FROM information_schema.table_constraints tc
            JOIN information_schema.key_column_usage kcu
              ON tc.constraint_name = kcu.constraint_name
            WHERE tc.constraint_type = 'PRIMARY KEY' AND tc.table_schema = 'public'""")
    pks = set(cur.fetchall())
    for tabla, info in catalogo["tablas"].items():
        for c in info["columnas"]:
            if (tabla, c["columna"]) in pks:
                c["pk"] = True

    # conteo de filas (aproximado, barato)
    try:
        if motor == "mysql":
            cur.execute("""SELECT table_name, table_rows FROM information_schema.tables
                           WHERE table_schema = %s""", (base,))
        else:
            cur.execute("""SELECT relname, reltuples::bigint FROM pg_class c
                           JOIN pg_namespace n ON n.oid = c.relnamespace
                           WHERE n.nspname = 'public' AND c.relkind = 'r'""")
        for tabla, filas in cur.fetchall():
            if tabla in catalogo["tablas"]:
                catalogo["tablas"][tabla]["n_filas"] = int(filas or 0)
    except Exception:
        pass

    # FKs
    cur.execute(q_fks, param if motor == "mysql" else ())
    for to_, co, td, cd in cur.fetchall():
        catalogo["fks"].append({"tabla_origen": to_, "columna_origen": co,
                                "tabla_destino": td, "columna_destino": cd})

    # joins inferidos por nombre
    col_a_tablas = {}
    for t, cols in columnas_por_tabla.items():
        for c in cols:
            if c.lower().endswith("_id") or c.lower().startswith("id"):
                col_a_tablas.setdefault(c, []).append(t)
    catalogo["joins_inferidos"] = {c: ts for c, ts in col_a_tablas.items() if len(ts) > 1}

    if motor == "postgres":
        con.rollback()
    return catalogo
