from getpass import getpass

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from authentication.models import AdministradorSucursal, Usuario
from catalogos.models import Sucursal


class Command(BaseCommand):
    help = 'Crea un administrador con acceso limitado a una sucursal.'

    def add_arguments(self, parser):
        parser.add_argument('--correo', required=True)
        parser.add_argument('--nombre', required=True)
        parser.add_argument('--apellido', required=True)
        parser.add_argument('--sucursal', required=True, type=int)

    def handle(self, *args, **options):
        if Usuario.objects.filter(correo__iexact=options['correo']).exists():
            raise CommandError('Ya existe una cuenta con ese correo.')
        sucursal = Sucursal.objects.filter(id_sucursal=options['sucursal'], activo=True).first()
        if not sucursal:
            raise CommandError('No existe una sucursal activa con ese ID.')
        password = getpass('Contraseña del administrador: ')
        confirmation = getpass('Repita la contraseña: ')
        if password != confirmation:
            raise CommandError('Las contraseñas no coinciden.')
        try:
            validate_password(password)
        except ValidationError as exc:
            raise CommandError('; '.join(exc.messages)) from exc
        usuario = Usuario.objects.create_user(
            correo=options['correo'], nombre=options['nombre'], apellido=options['apellido'],
            password=password, id_rol=1, activo=True, is_staff=False, is_superuser=False,
        )
        AdministradorSucursal.objects.create(usuario=usuario, sucursal=sucursal)
        self.stdout.write(self.style.SUCCESS(f'Administrador creado y limitado a sucursal #{sucursal.id_sucursal}.'))
