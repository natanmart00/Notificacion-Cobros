from datetime import date
import gspread
from src.config.settings import Settings


class ClienteGoogleSheets:
    """
    Cliente para Google Sheets.
    """

    # fecha base que usa google sheets para contar dias en celdas de tipo fecha
    FECHA_BASE_SHEETS = date(1899, 12, 30)
    # mismo formato de fecha que ya usan las filas historicas de "movimientos"
    FORMATO_FECHA = {"type": "DATE", "pattern": "dd/MM/yyyy"}

    #inicializa la conexion a Google Sheets
    def __init__(self):
        #accede a las credenciales del .env
        ruta_credenciales = Settings.ruta("GOOGLE_CREDENTIALS_PATH")

        #crea las credenciales de OAuth2
        #inicializa un cliente autorizado con las credenciales
        self.cliente = gspread.service_account(
            filename=str(ruta_credenciales),
            scopes=[
                #leer y modificar hojas de calculo
                "https://www.googleapis.com/auth/spreadsheets",
                #acceder a archivos de google drive
                "https://www.googleapis.com/auth/drive"
            ]
        )
        #abre una hoja de calculo especifica
        self.spreadsheet = self.cliente.open_by_key(
            #accede al valor de la hoja de calculo del .env
            Settings.valor("SPREADSHEET_ID")
        )

    #accede a una hoja especifica
    def obtener_hoja(self, nombre_hoja: str):
        return self.spreadsheet.worksheet(nombre_hoja)

    def obtener_tabla(self, nombre_hoja: str) -> dict | None:
        # negocio: cada hoja guarda sus datos dentro de una "tabla" con formato propio
        # framework: gspread no expone las tablas, solo la api cruda de metadatos
        # codigo: sin el identificador de la tabla no se puede escribir dentro de ella
        # resolucion: consulta los metadatos y devuelve la primera tabla de la hoja
        metadatos = self.spreadsheet.fetch_sheet_metadata(
            params={"fields": "sheets(properties(title,sheetId),tables)"}
        )
        for hoja in metadatos.get("sheets", []):
            if hoja["properties"]["title"] != nombre_hoja:
                continue
            tablas = hoja.get("tables", [])
            return tablas[0] if tablas else None
        return None

    def agregar_filas_tabla(self, nombre_hoja: str, filas: list[list]):
        # negocio: los registros nuevos deben verse igual que los existentes
        # framework: "append_rows" escribe debajo de la tabla sin extenderla, y con
        # "USER_ENTERED" sheets adivina el tipo y convierte "2026-12" en una fecha;
        # ademas "appendCells" de la api falla con error 500 si la tabla esta vacia
        # codigo: las filas quedaban fuera de la tabla, sin colores ni formato de
        # columna, y el mes se guardaba como numero de serie de fecha
        # resolucion: inserta filas justo al final de la tabla (empujando hacia
        # abajo cualquier dato suelto), escribe los valores ya tipados y amplia el
        # rango de la tabla, todo en una sola peticion para que sea atomico
        if not filas:
            return
        tabla = self.obtener_tabla(nombre_hoja)
        if not tabla:
            raise ValueError(f"La hoja '{nombre_hoja}' no tiene una tabla definida")
        rango = tabla["range"]
        # la api omite "sheetId" cuando vale 0; sin el la escritura caeria en otra hoja
        id_hoja = rango.get("sheetId", 0)
        fila_inicio = rango["endRowIndex"]
        fila_fin = fila_inicio + len(filas)
        # si la tabla solo tiene encabezado no se hereda su estilo en las filas nuevas
        tiene_cuerpo = fila_inicio - rango.get("startRowIndex", 0) > 1
        filas_celdas = [
            {"values": [self._convertir_celda(valor) for valor in fila]}
            for fila in filas
        ]
        self.spreadsheet.batch_update({"requests": [
            {"insertDimension": {
                "range": {
                    "sheetId": id_hoja,
                    "dimension": "ROWS",
                    "startIndex": fila_inicio,
                    "endIndex": fila_fin,
                },
                "inheritFromBefore": tiene_cuerpo,
            }},
            {"updateCells": {
                "rows": filas_celdas,
                "fields": "userEnteredValue,userEnteredFormat.numberFormat",
                "start": {
                    "sheetId": id_hoja,
                    "rowIndex": fila_inicio,
                    "columnIndex": rango.get("startColumnIndex", 0),
                },
            }},
            {"updateTable": {
                "table": {
                    "tableId": tabla["tableId"],
                    "range": {**rango, "sheetId": id_hoja, "endRowIndex": fila_fin},
                },
                "fields": "range",
            }},
        ]})

    def vaciar_tabla(self, nombre_hoja: str):
        # negocio: hojas derivadas como "dashboard" se recalculan completas cada vez
        # framework: borrar valores deja filas vacias que la tabla sigue contando
        # codigo: la tabla quedaba con huecos o con datos sueltos fuera de su rango
        # resolucion: elimina fisicamente las filas debajo del encabezado para que
        # la tabla quede solo con su encabezado y lista para recibir filas nuevas
        hoja = self.obtener_hoja(nombre_hoja)
        if hoja.row_count <= 1:
            return
        # sheets exige al menos una fila sin congelar, por eso se agrega una vacia
        # al final antes de borrar el bloque de datos
        hoja.add_rows(1)
        hoja.delete_rows(2, hoja.row_count - 1)

    def _convertir_celda(self, valor) -> dict:
        # negocio: cada columna debe recibir su tipo real (texto, numero o fecha)
        # framework: la api de celdas exige indicar el tipo de forma explicita
        # codigo: enviar todo como texto impedia sumas y filtros en looker studio
        # resolucion: traduce cada tipo de python al campo equivalente de la api;
        # "bool" va primero porque en python tambien es un "int"
        if valor is None or valor == "":
            return {}
        if isinstance(valor, bool):
            return {"userEnteredValue": {"boolValue": valor}}
        if isinstance(valor, date):
            dias = (valor - self.FECHA_BASE_SHEETS).days
            return {
                "userEnteredValue": {"numberValue": dias},
                "userEnteredFormat": {"numberFormat": self.FORMATO_FECHA},
            }
        if isinstance(valor, (int, float)):
            return {"userEnteredValue": {"numberValue": valor}}
        return {"userEnteredValue": {"stringValue": str(valor)}}
