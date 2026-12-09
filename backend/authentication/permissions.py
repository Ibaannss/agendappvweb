from rest_framework.permissions import BasePermission

from .models import AdministradorSucursal


def role_id(user):
    try:
        return int(user.id_rol_id)
    except (AttributeError, TypeError, ValueError):
        try:
            return int(user.id_rol.id_rol)
        except (AttributeError, TypeError, ValueError):
            return 0


def branch_ids_for(user):
    if getattr(user, 'is_superuser', False):
        from catalogos.models import Sucursal
        return list(Sucursal.objects.values_list('id_sucursal', flat=True))
    return list(AdministradorSucursal.objects.filter(usuario=user).values_list('sucursal_id', flat=True))


def is_admin(user):
    return bool(user and user.is_authenticated and (role_id(user) == 1 or getattr(user, 'is_superuser', False)))


def is_professional(user):
    return bool(user and user.is_authenticated and role_id(user) == 2)


def is_client(user):
    return bool(user and user.is_authenticated and role_id(user) in (3, 4))


def may_manage_branch(user, branch_id):
    if not is_admin(user):
        return False
    if getattr(user, 'is_superuser', False):
        return True
    return int(branch_id) in set(branch_ids_for(user))


class IsBranchAdmin(BasePermission):
    def has_permission(self, request, view):
        return is_admin(request.user)


class IsProfessionalOrBranchAdmin(BasePermission):
    def has_permission(self, request, view):
        return is_professional(request.user) or is_admin(request.user)

