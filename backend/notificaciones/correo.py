from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone


def datos_cita(cita):
    inicio = timezone.localtime(cita.fecha_hora_inicio)
    cliente = cita.id_cliente
    profesional = cita.id_profesional
    sucursal = cita.id_sucursal
    servicio = cita.id_servicio
    nombre_profesional = f'{profesional.id_usuario.nombre} {profesional.id_usuario.apellido}'.strip()
    cuerpo = (
        f'Hola {cliente.nombre},\n\n'
        f'Tu cita está confirmada.\n'
        f'Sucursal: {sucursal.nombre}\n'
        f'Servicio: {servicio.nombre}\n'
        f'Profesional: {nombre_profesional}\n'
        f'Fecha: {inicio:%d-%m-%Y}\n'
        f'Hora: {inicio:%H:%M}\n\n'
        'AgendApp'
    )
    return cuerpo


def enviar_aviso(cita, tipo):
    from .models import AvisoCitaEnviado
    from django.db import IntegrityError

    try:
        aviso = AvisoCitaEnviado.objects.create(cita=cita, tipo=tipo)
    except IntegrityError:
        return False
    try:
        send_mail(
            subject='Confirmación de cita - AgendApp' if tipo == AvisoCitaEnviado.CONFIRMACION else 'Recordatorio de cita - AgendApp',
            message=datos_cita(cita),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[cita.id_cliente.correo],
            fail_silently=False,
        )
    except Exception:
        aviso.delete()
        raise
    return True
