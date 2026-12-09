from django.db import models
from reservas.models import Cita


class AvisoCitaEnviado(models.Model):
    CONFIRMACION = 'CONFIRMACION'
    RECORDATORIO = 'RECORDATORIO'
    CANCELACION = 'CANCELACION'
    AVISO_PROFESIONAL = 'AVISO_PROFESIONAL'
    CANCELACION_PROF = 'CANCELACION_PROF'
    TIPOS = [
        (CONFIRMACION, 'Confirmación al cliente'),
        (RECORDATORIO, 'Recordatorio al cliente'),
        (CANCELACION, 'Cancelación al cliente'),
        (AVISO_PROFESIONAL, 'Nueva cita al profesional'),
        (CANCELACION_PROF, 'Cancelación al profesional'),
    ]

    id = models.BigAutoField(primary_key=True)
    cita = models.ForeignKey(Cita, on_delete=models.CASCADE, db_column='id_cita')
    tipo = models.CharField(max_length=20, choices=TIPOS)
    enviado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'aviso_cita_enviado'
        constraints = [models.UniqueConstraint(fields=['cita', 'tipo'], name='uq_aviso_cita_tipo')]
