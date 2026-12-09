from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.utils import timezone
from django.utils.html import escape

from .models import AvisoCitaEnviado


DIAS = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo']
MESES = [
    'enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio',
    'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre',
]


def _nombre(usuario):
    return f'{usuario.nombre} {usuario.apellido}'.strip()


def _fecha_larga(fecha):
    texto = f'{DIAS[fecha.weekday()]} {fecha.day} de {MESES[fecha.month - 1]} de {fecha.year}'
    return texto[0].upper() + texto[1:]


def datos_cita(cita):
    """Devuelve los datos de la cita listos para usar en las plantillas."""
    inicio = timezone.localtime(cita.fecha_hora_inicio)
    fin = timezone.localtime(cita.fecha_hora_fin)
    return {
        'codigo': cita.id_cita,
        'cliente': _nombre(cita.id_cliente),
        'cliente_correo': cita.id_cliente.correo,
        'profesional': _nombre(cita.id_profesional.id_usuario),
        'profesional_correo': cita.id_profesional.id_usuario.correo,
        'sucursal': cita.id_sucursal.nombre,
        'servicio': cita.id_servicio.nombre,
        'fecha': _fecha_larga(inicio),
        'hora': f'{inicio:%H:%M} a {fin:%H:%M}',
    }


PLANTILLAS = {
    AvisoCitaEnviado.CONFIRMACION: {
        'asunto': 'Tu cita está confirmada - AgendApp',
        'titulo': 'Tu cita está confirmada',
        'color': '#0f766e',
        'para': 'cliente',
        'intro': 'Hola {nombre}, tu reserva quedó agendada. Este es el detalle:',
        'nota': 'Si necesitas reprogramar o cancelar, puedes hacerlo desde AgendApp.',
    },
    AvisoCitaEnviado.RECORDATORIO: {
        'asunto': 'Recordatorio de tu cita - AgendApp',
        'titulo': 'Recordatorio de tu cita',
        'color': '#2563eb',
        'para': 'cliente',
        'intro': 'Hola {nombre}, te recordamos que tienes una cita agendada:',
        'nota': 'Llega unos minutos antes. Si no puedes asistir, cancela para liberar el horario.',
    },
    AvisoCitaEnviado.CANCELACION: {
        'asunto': 'Tu cita fue cancelada - AgendApp',
        'titulo': 'Tu cita fue cancelada',
        'color': '#b91c1c',
        'para': 'cliente',
        'intro': 'Hola {nombre}, tu cita fue cancelada. Este es el detalle:',
        'nota': 'Si no solicitaste esta cancelación, contáctanos para revisarlo.',
    },
    AvisoCitaEnviado.AVISO_PROFESIONAL: {
        'asunto': 'Nueva cita agendada - AgendApp',
        'titulo': 'Nueva cita en tu agenda',
        'color': '#0f766e',
        'para': 'profesional',
        'intro': 'Hola {nombre}, se agendó una nueva cita contigo:',
        'nota': 'Revisa tu agenda en AgendApp para ver el detalle completo.',
    },
    AvisoCitaEnviado.CANCELACION_PROF: {
        'asunto': 'Cita cancelada - AgendApp',
        'titulo': 'Una cita fue cancelada',
        'color': '#b91c1c',
        'para': 'profesional',
        'intro': 'Hola {nombre}, se canceló una cita de tu agenda:',
        'nota': 'El horario quedó disponible nuevamente en tu agenda.',
    },
}


def _destinatario(datos, para):
    if para == 'profesional':
        return datos['profesional_correo'], datos['profesional']
    return datos['cliente_correo'], datos['cliente']


def _filas(datos, para):
    if para == 'profesional':
        contraparte = ('Cliente', datos['cliente'])
    else:
        contraparte = ('Profesional', datos['profesional'])
    return [
        ('Código', f"#{datos['codigo']}"),
        ('Servicio', datos['servicio']),
        contraparte,
        ('Sucursal', datos['sucursal']),
        ('Fecha', datos['fecha']),
        ('Hora', datos['hora']),
    ]


def _texto(config, datos, nombre):
    lineas = [config['titulo'], '', config['intro'].format(nombre=nombre), '']
    for etiqueta, valor in _filas(datos, config['para']):
        lineas.append(f'{etiqueta}: {valor}')
    lineas += ['', config['nota'], '', 'AgendApp']
    return '\n'.join(lineas)


def _html(config, datos, nombre):
    filas = '\n'.join(
        f'''<tr>
              <td style="padding:11px 18px;color:#64748b;font-size:13px;border-bottom:1px solid #e2e8f0;">{escape(etiqueta)}</td>
              <td style="padding:11px 18px;color:#0f172a;font-size:14px;font-weight:600;text-align:right;border-bottom:1px solid #e2e8f0;">{escape(str(valor))}</td>
            </tr>'''
        for etiqueta, valor in _filas(datos, config['para'])
    )
    intro = escape(config['intro'].format(nombre=nombre))
    nota = escape(config['nota'])
    return f'''<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{escape(config['titulo'])}</title>
</head>
<body style="margin:0;padding:0;background:#f1f5f9;font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f1f5f9;padding:28px 12px;">
    <tr>
      <td align="center">
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;background:#ffffff;border-radius:16px;overflow:hidden;box-shadow:0 6px 24px rgba(15,23,42,0.08);">
          <tr>
            <td style="background:{config['color']};padding:28px 32px;color:#ffffff;">
              <div style="font-size:12px;letter-spacing:2px;text-transform:uppercase;opacity:0.85;">AgendApp</div>
              <h1 style="margin:8px 0 0;font-size:24px;line-height:1.25;font-weight:700;">{escape(config['titulo'])}</h1>
            </td>
          </tr>
          <tr>
            <td style="padding:28px 32px 8px;color:#334155;font-size:15px;line-height:1.6;">
              <p style="margin:0 0 20px;">{intro}</p>
              <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:12px;">
                {filas}
              </table>
              <p style="margin:20px 0 0;color:#64748b;font-size:13px;line-height:1.6;">{nota}</p>
            </td>
          </tr>
          <tr>
            <td style="padding:22px 32px 28px;border-top:1px solid #e2e8f0;color:#94a3b8;font-size:12px;line-height:1.5;">
              Este correo fue enviado automáticamente por AgendApp.<br>
              Por favor no respondas a este mensaje.
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>'''


def enviar_aviso(cita, tipo):
    """Envía un aviso por correo y registra el envío para no duplicarlo."""
    from django.db import IntegrityError

    config = PLANTILLAS.get(tipo)
    if config is None:
        raise ValueError(f'Tipo de aviso desconocido: {tipo}')

    datos = datos_cita(cita)
    destinatario, nombre = _destinatario(datos, config['para'])
    if not destinatario:
        return False

    try:
        aviso = AvisoCitaEnviado.objects.create(cita=cita, tipo=tipo)
    except IntegrityError:
        # Ya se envió este tipo de aviso para esta cita.
        return False

    try:
        mensaje = EmailMultiAlternatives(
            subject=config['asunto'],
            body=_texto(config, datos, nombre),
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[destinatario],
        )
        mensaje.attach_alternative(_html(config, datos, nombre), 'text/html')
        mensaje.send(fail_silently=False)
    except Exception:
        # Si el envío falla, liberamos el registro para reintentar más tarde.
        aviso.delete()
        raise
    return True
