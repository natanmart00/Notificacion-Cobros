from src.sheets.google_sheets import ClienteGoogleSheets


class MovimientosRepositorio:
    """
    Acceso a la tabla 'movimientos'
    """

    #inicializa la conexion a la hoja
    def __init__(self):
        self.cliente = ClienteGoogleSheets()
        self.ws = self.cliente.obtener_hoja("movimientos")

    #obtiene todos los registros de la tabla
    def obtener_movimientos(self) -> list[dict]:
        return self.ws.get_all_records()

    def obtener_cargos_existentes(self) -> set[tuple[str, str]]:
        # negocio: una suscripcion solo puede tener un cargo por mes
        # framework: si "ultimo_mes_facturado" se pierde o se edita a mano, el
        # calculo de meses pendientes vuelve a empezar desde un mes antiguo
        # codigo: se volvian a insertar cargos ya cobrados (caso meses 9, 10 y 11)
        # resolucion: devuelve los pares ("mes", "suscripcion_id") ya cobrados
        # para que el servicio de facturacion los descarte antes de insertar
        return {
            (str(mov.get("mes", "")).strip(), str(mov.get("suscripcion_id", "")).strip())
            for mov in self.obtener_movimientos()
            if str(mov.get("tipo", "")).strip().upper() == "CARGO"
        }

    def insertar_cargos(self, filas: list[list]):
        """
        Inserta múltiples cargos de una sola vez
        """
        if not filas:
            return
        # negocio: cada movimiento necesita un "movimiento_id" unico y correlativo
        # framework: la hoja no genera ids automaticos al agregar filas por api
        # codigo: las filas nuevas quedaban con id vacio o repetido
        # resolucion: toma el id mas alto existente y numera desde el siguiente
        siguiente_id = self._obtener_ultimo_id() + 1
        filas_con_id = [
            [siguiente_id + indice] + list(fila[1:])
            for indice, fila in enumerate(filas)
        ]
        self.cliente.agregar_filas_tabla("movimientos", filas_con_id)

    def _obtener_ultimo_id(self) -> int:
        ids = self.ws.col_values(1, value_render_option="UNFORMATTED_VALUE")[1:]
        numericos = [int(valor) for valor in ids if isinstance(valor, (int, float))]
        return max(numericos, default=0)
