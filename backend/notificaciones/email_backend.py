"""Backend de correo por HTTP para el plan Free de Render.

Render bloquea el tráfico SMTP saliente (puertos 25, 465 y 587) en los
servicios web gratuitos, por lo que Gmail SMTP no puede enviar correos en
producción. Este backend usa la API HTTP de Brevo (puerto 443) y solo
necesita la variable de entorno ``BREVO_API_KEY``.

Para activarlo, configura en Render:

    EMAIL_BACKEND=notificaciones.email_backend.BrevoEmailBackend
    BREVO_API_KEY=<tu clave de Brevo>

El remitente (``DEFAULT_FROM_EMAIL``) debe estar verificado en Brevo.
"""

import json
import logging
from email.utils import parseaddr
from urllib import error, request

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend

logger = logging.getLogger(__name__)

BREVO_ENDPOINT = 'https://api.brevo.com/v3/smtp/email'


class BrevoEmailBackend(BaseEmailBackend):
    """Envía los correos de Django a través de la API HTTP de Brevo."""

    def __init__(self, api_key=None, fail_silently=False, **kwargs):
        super().__init__(fail_silently=fail_silently)
        self.api_key = api_key or getattr(settings, 'BREVO_API_KEY', '')
        self.timeout = getattr(settings, 'BREVO_TIMEOUT', 20)
        self.ultima_respuesta = None

    def send_messages(self, email_messages):
        if not email_messages:
            return 0
        if not self.api_key:
            mensaje = 'BREVO_API_KEY no está configurada; no se pueden enviar correos.'
            if self.fail_silently:
                logger.error(mensaje)
                return 0
            raise RuntimeError(mensaje)

        enviados = 0
        for mensaje in email_messages:
            try:
                if self._enviar(mensaje):
                    enviados += 1
            except Exception:
                logger.exception('Error enviando correo a %s', ', '.join(mensaje.to or []))
                if not self.fail_silently:
                    raise
        return enviados

    def _enviar(self, mensaje):
        if not mensaje.to:
            logger.warning('Correo sin destinatarios: %s', mensaje.subject)
            return False

        data = json.dumps(self._payload(mensaje)).encode('utf-8')
        peticion = request.Request(
            BREVO_ENDPOINT,
            data=data,
            headers={
                'api-key': self.api_key,
                'Content-Type': 'application/json',
                'Accept': 'application/json',
            },
            method='POST',
        )
        try:
            with request.urlopen(peticion, timeout=self.timeout) as respuesta:
                cuerpo = respuesta.read().decode('utf-8', 'replace')
                self.ultima_respuesta = cuerpo
                logger.info('Brevo aceptó el correo: %s', cuerpo)
                return 200 <= respuesta.status < 300
        except error.HTTPError as exc:
            detalle = exc.read().decode('utf-8', 'replace')
            self.ultima_respuesta = detalle
            logger.error('Brevo respondió %s: %s', exc.code, detalle)
            raise
        except error.URLError as exc:
            self.ultima_respuesta = str(exc)
            logger.error('No se pudo conectar con Brevo: %s', exc)
            raise

    def listar_remitentes(self):
        """Devuelve los remitentes configurados en Brevo y si están verificados."""
        if not self.api_key:
            raise RuntimeError('BREVO_API_KEY no está configurada.')
        peticion = request.Request(
            'https://api.brevo.com/v3/senders',
            headers={'api-key': self.api_key, 'Accept': 'application/json'},
            method='GET',
        )
        with request.urlopen(peticion, timeout=self.timeout) as respuesta:
            datos = json.loads(respuesta.read().decode('utf-8'))
        return datos.get('senders', [])

    @staticmethod
    def _payload(mensaje):
        desde = mensaje.from_email or settings.DEFAULT_FROM_EMAIL
        nombre, correo = parseaddr(desde)
        sender = {'email': correo or desde}
        if nombre:
            sender['name'] = nombre

        texto = mensaje.body
        if isinstance(texto, bytes):
            texto = texto.decode('utf-8', 'replace')

        payload = {
            'sender': sender,
            'to': [{'email': direccion} for direccion in mensaje.to],
            'subject': mensaje.subject,
            'textContent': texto or ' ',
        }
        if mensaje.cc:
            payload['cc'] = [{'email': direccion} for direccion in mensaje.cc]
        if mensaje.bcc:
            payload['bcc'] = [{'email': direccion} for direccion in mensaje.bcc]
        if mensaje.reply_to:
            payload['replyTo'] = {'email': mensaje.reply_to[0]}

        for contenido, mimetype in getattr(mensaje, 'alternatives', []):
            if mimetype == 'text/html':
                if isinstance(contenido, bytes):
                    contenido = contenido.decode('utf-8', 'replace')
                payload['htmlContent'] = contenido
                break
        return payload
