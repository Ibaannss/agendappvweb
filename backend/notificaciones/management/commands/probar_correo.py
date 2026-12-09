from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Envía un correo de prueba para validar la configuración de correo.'

    def add_arguments(self, parser):
        parser.add_argument('destinatario', help='Correo que recibirá la prueba.')

    def handle(self, *args, **options):
        destinatario = options['destinatario']
        self.stdout.write(f'Backend: {settings.EMAIL_BACKEND}')
        self.stdout.write(f'Remitente: {settings.DEFAULT_FROM_EMAIL}')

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
            enviados = mensaje.send(fail_silently=False)
        except Exception as exc:
            raise CommandError(f'No se pudo enviar el correo: {exc}') from exc

        if enviados:
            self.stdout.write(self.style.SUCCESS(f'Correo enviado a {destinatario}.'))
        else:
            self.stdout.write(self.style.WARNING('El backend no envió ningún correo.'))
