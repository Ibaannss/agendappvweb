from rest_framework import viewsets, permissions
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied, NotFound
from .models import Sucursal, Servicio
from .serializers import SucursalSerializer, ServicioSerializer
from authentication.permissions import IsBranchAdmin, branch_ids_for, is_admin, may_manage_branch

class SucursalViewSet(viewsets.ModelViewSet):
    queryset = Sucursal.objects.all()
    serializer_class = SucursalSerializer
    def get_permissions(self):
        if self.request.method in permissions.SAFE_METHODS:
            return [permissions.AllowAny()]
        return [IsAuthenticated(), IsBranchAdmin()]

    def get_queryset(self):
        user = self.request.user
        if is_admin(user):
            return Sucursal.objects.filter(id_sucursal__in=branch_ids_for(user))
        return Sucursal.objects.filter(activo=True)

    def perform_create(self, serializer):
        if not getattr(self.request.user, 'is_superuser', False):
            raise PermissionDenied('Solo un superadministrador puede crear una sucursal; luego debe asignarla al administrador local.')
        serializer.save()

    def get_object(self):
        obj = Sucursal.objects.filter(pk=self.kwargs.get(self.lookup_field, self.kwargs.get('pk'))).first()
        if obj is None:
            raise NotFound()
        if self.request.method in permissions.SAFE_METHODS and obj.activo:
            return obj
        if not may_manage_branch(self.request.user, obj.id_sucursal):
            raise PermissionDenied('No puede modificar otra sucursal.')
        self.check_object_permissions(self.request, obj)
        return obj


class ServicioViewSet(viewsets.ModelViewSet):
    queryset = Servicio.objects.all()
    serializer_class = ServicioSerializer

    def get_permissions(self):
        if self.request.method in permissions.SAFE_METHODS:
            return [permissions.AllowAny()]
        return [IsAuthenticated(), IsBranchAdmin()]

    def get_queryset(self):
        user = self.request.user
        if is_admin(user):
            queryset = Servicio.objects.filter(id_sucursal_id__in=branch_ids_for(user))
        else:
            queryset = Servicio.objects.filter(activo=True, id_sucursal__activo=True)
        sucursal_id = self.request.query_params.get('sucursal')
        if sucursal_id:
            queryset = queryset.filter(id_sucursal_id=sucursal_id)
        return queryset

    def _check_branch(self, branch_id):
        if not may_manage_branch(self.request.user, branch_id):
            raise PermissionDenied('No puede administrar servicios de otra sucursal.')

    def get_object(self):
        obj = Servicio.objects.filter(pk=self.kwargs.get(self.lookup_field, self.kwargs.get('pk'))).first()
        if obj is None:
            raise NotFound()
        if self.request.method in permissions.SAFE_METHODS and obj.activo and obj.id_sucursal.activo:
            return obj
        self._check_branch(obj.id_sucursal_id)
        self.check_object_permissions(self.request, obj)
        return obj

    def perform_create(self, serializer):
        sucursal = serializer.validated_data['id_sucursal']
        self._check_branch(sucursal.id_sucursal)
        serializer.save()

    def perform_update(self, serializer):
        sucursal = serializer.validated_data.get('id_sucursal', serializer.instance.id_sucursal)
        self._check_branch(sucursal.id_sucursal)
        serializer.save()

    def perform_destroy(self, instance):
        self._check_branch(instance.id_sucursal_id)
        instance.activo = False
        instance.save(update_fields=['activo'])

