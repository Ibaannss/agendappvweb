from datetime import datetime, time, timedelta
from django.utils import timezone

HORA_ALMUERZO_INICIO = time(12, 0)
HORA_ALMUERZO_FIN = time(13, 0)
ETIQUETA_ALMUERZO = "Hora de almuerzo"


def rango_almuerzo_dia(fecha, tz=None):
    """Retorna (inicio, fin) aware para el bloque fijo de almuerzo de una fecha."""
    tz = tz or timezone.get_current_timezone()
    inicio = timezone.make_aware(datetime.combine(fecha, HORA_ALMUERZO_INICIO), tz)
    fin = timezone.make_aware(datetime.combine(fecha, HORA_ALMUERZO_FIN), tz)
    return inicio, fin


def _a_tz_actual(dt, tz):
    if timezone.is_naive(dt):
        return timezone.make_aware(dt, tz)
    return timezone.localtime(dt, tz)


def cruza_almuerzo(inicio, fin):
    """Indica si el intervalo [inicio, fin) se solapa con el bloque 12:00-13:00."""
    if not inicio or not fin or fin <= inicio:
        return False

    tz = timezone.get_current_timezone()
    inicio_local = _a_tz_actual(inicio, tz)
    fin_local = _a_tz_actual(fin, tz)

    dia_cursor = inicio_local.date()
    dia_limite = fin_local.date()
    while dia_cursor <= dia_limite:
        alm_inicio, alm_fin = rango_almuerzo_dia(dia_cursor, tz)
        if inicio_local < alm_fin and fin_local > alm_inicio:
            return True
        dia_cursor += timedelta(days=1)

    return False


def metadata_bloque_almuerzo(aplica_en_jornada=True):
    """Estructura descriptiva del bloque de almuerzo para respuestas de disponibilidad."""
    return {
        "hora_inicio": HORA_ALMUERZO_INICIO.strftime("%H:%M"),
        "hora_fin": HORA_ALMUERZO_FIN.strftime("%H:%M"),
        "etiqueta": ETIQUETA_ALMUERZO,
        "activo": True,
        "aplica_en_jornada": aplica_en_jornada,
    }
