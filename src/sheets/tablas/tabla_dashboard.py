from src.sheets.google_sheets import ClienteGoogleSheets


class Dashboard:
    """
    Hoja derivada para visualización (Looker / consultas)
    Se sobrescribe completamente en cada ejecución
    """

    #creamos la conexion a la hoja dashboard
    def __init__(self):
        self.cliente = ClienteGoogleSheets()

    def sobrescribir(self, filas: list[list]):
        # negocio: looker studio muestra a los usuarios la deuda pendiente por mes
        # framework: looker lee la hoja como fuente de datos y fija el tipo de
        # cada columna; "USER_ENTERED" convertia "2026-12" en fecha numerica
        # codigo: los datos quedaban fuera de la tabla (que solo tenia encabezado)
        # y la columna "mes" mezclaba fechas y texto, rompiendo el reporte
        # resolucion: vacia la tabla y la rellena con valores tipados, dejando
        # "mes" siempre como texto "AAAA-MM" y los montos como numero
        self.cliente.vaciar_tabla("dashboard")
        self.cliente.agregar_filas_tabla("dashboard", filas)
