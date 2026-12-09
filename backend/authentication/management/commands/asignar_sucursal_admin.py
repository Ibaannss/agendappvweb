from django.core.management.base import BaseCommand, CommandError

from authentication.models import AdministradorSucursal, Usuario
from catalogos.models import Sucursal


class Command(BaseCommand):
    help = 'Asigna una sucursal a un usuario administrador.'

    def add_arguments(self, parser):
        parser.add_argument('--correo', required=True)
        parser.add_argument('--sucursal', required=True, type=int)

    def handle(self, *args, **options):
        usuario = Usuario.objects.filter(correo__iexact=options['correo'], activo=True).first()
        if not usuario or int(usuario.id_rol_id) != 1:
            raise CommandError('El correo debe pertenecer a una cuenta activa con rol ADMINISTRADOR (id_rol=1).')
        sucursal = Sucursal.objects.filter(id_sucursal=options['sucursal'], activo=True).first()
        if not sucursal:
            raise CommandError('No existe una sucursal activa con ese ID.')
        _, created = AdministradorSucursal.objects.get_or_create(usuario=usuario, sucursal=sucursal)
        self.stdout.write(self.style.SUCCESS('Asignación creada.' if created else 'La asignación ya existía.'))
