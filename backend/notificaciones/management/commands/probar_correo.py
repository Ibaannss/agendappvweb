from email.utils import parseaddr

from django.conf import settings
from django.core.mail import EmailMultiAlternatives, get_connection
from django.core.management.base import BaseCommand, CommandError

from notificaciones.email_backend import BrevoEmailBackend


class Command(BaseCommand):
    help = 'Envía un correo de prueba y valida el remitente configurado.'

    def add_arguments(self, parser):
        parser.add_argument('destinatario', help='Correo que recibirá la prueba.')

    def handle(self, *args, **options):
        destinatario = options['destinatario']
        _, remitente = parseaddr(settings.DEFAULT_FROM_EMAIL)

        self.stdout.write(f'Backend: {settings.EMAIL_BACKEND}')
        self.stdout.write(f'Remitente: {settings.DEFAULT_FROM_EMAIL}')

        conexion = get_connection()
        if isinstance(conexion, BrevoEmailBackend):
            self._revisar_remitente(conexion, remitente)

        texto = (
            'Este es un correo de prueba de AgendApp.\n'
            'Si lo recibes, el envío de correos está funcionando.'
        )
        html = (
            '<div style="font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,'
            'sans-serif;padding:24px;background:#f1f5f9;">'
            '<div style="max-width:520px;margin:0 auto;background:#ffffff;'
            'border-radius:14px;padding:26px;border:1px solid #e2e8f0;color:#334155;">'
            '<h2 style="margin:0 0 12px;color:#0f766e;">AgendApp</h2>'
            '<p style="margin:0 0 10px;">Este es un correo de prueba.</p>'
            '<p style="margin:0;color:#64748b;font-size:13px;">'
            'Si lo recibes, el envío de correos está funcionando.</p>'
            '</div></div>'
        )

        mensaje = EmailMultiAlternatives(
            subject='Prueba de correo - AgendApp',
            body=texto,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[destinatario],
        )
        mensaje.attach_alternative(html, 'text/html')

        try:
            enviados = conexion.send_messages([mensaje])
        except Exception as exc:
            raise CommandError(f'No se pudo enviar el correo: {exc}') from exc

        respuesta = getattr(conexion, 'ultima_respuesta', None)
        if respuesta:
            self.stdout.write(f'Respuesta de Brevo: {respuesta}')

        if enviados:
            self.stdout.write(self.style.SUCCESS(f'Correo aceptado para {destinatario}.'))
            self.stdout.write(
                'Revisa la bandeja de entrada y la carpeta Spam. '
                'Si no llega, revisa Transactional > Logs en Brevo.'
            )
        else:
            self.stdout.write(self.style.WARNING('El backend no envió ningún correo.'))

    def _revisar_remitente(self, conexion, remitente):
        try:
            remitentes = conexion.listar_remitentes()
        except Exception as exc:
            self.stdout.write(
                self.style.WARNING(f'No se pudieron consultar los remitentes de Brevo: {exc}')
            )
            return

        if not remitentes:
            raise CommandError(
                'Brevo no tiene remitentes configurados. '
                'Agrega y verifica uno en Brevo > Senders.'
            )

        activos = {
            str(item.get('email', '')).lower()
            for item in remitentes
            if item.get('active')
        }
        self.stdout.write('Remitentes en Brevo:')
        for item in remitentes:
            estado = 'verificado' if item.get('active') else 'NO verificado'
            self.stdout.write(f"  - {item.get('email')} ({estado})")

        if remitente.lower() not in activos:
            raise CommandError(
                f'El remitente "{remitente}" no está verificado en Brevo. '
                'Verifícalo en Brevo > Senders o cambia DEFAULT_FROM_EMAIL '
                'a uno de los remitentes verificados que aparecen arriba.'
            )
