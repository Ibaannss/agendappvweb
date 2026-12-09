from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from reservas.models import Cita
from notificaciones.correo import enviar_aviso
from notificaciones.models import AvisoCitaEnviado


class Command(BaseCommand):
    help = 'Envía recordatorios de citas que comienzan dentro de las próximas 24 horas.'

    def handle(self, *args, **options):
        ahora = timezone.now()
        limite_inferior = ahora + timedelta(hours=23, minutes=45)
        limite_superior = ahora + timedelta(hours=24, minutes=15)
        citas = Cita.objects.filter(
            fecha_hora_inicio__gte=limite_inferior,
            fecha_hora_inicio__lt=limite_superior,
            estado__in=['PENDIENTE', 'CONFIRMADA'],
        ).exclude(avisoscitaenviado__tipo=AvisoCitaEnviado.RECORDATORIO)
        enviados = 0
        for cita in citas.iterator():
            try:
                enviados += int(enviar_aviso(cita, AvisoCitaEnviado.RECORDATORIO))
            except Exception as exc:
                self.stderr.write(f'No se pudo notificar la cita #{cita.id_cita}: {exc}')
        self.stdout.write(self.style.SUCCESS(f'Recordatorios enviados: {enviados}'))
