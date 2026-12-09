from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.exceptions import PermissionDenied
from rest_framework.exceptions import NotFound
from django.db import transaction
from django.db.models import Prefetch

from .models import Profesional, HorarioDisponible, ProfesionalServicio
from .serializers import (
    ProfesionalSerializer,
    HorarioDisponibleSerializer,
    AsignarServiciosSerializer
)
from catalogos.models import Servicio
from authentication.permissions import IsBranchAdmin, branch_ids_for, is_admin, may_manage_branch


class ProfesionalViewSet(viewsets.ModelViewSet):
    # Traer todos los profesionales sin filtrar por texto rígido de estado laboral
    queryset = Profesional.objects.select_related('id_usuario', 'id_sucursal').prefetch_related(
        'horarios',
        Prefetch(
            'servicios',
            queryset=Servicio.objects.filter(activo=True).order_by('nombre'),
            to_attr='servicios_activos',
        ),
    )
    serializer_class = ProfesionalSerializer

    def get_permissions(self):
        if self.request.method in ('GET', 'HEAD', 'OPTIONS'):
            return [AllowAny()]
        return [IsAuthenticated(), IsBranchAdmin()]

    def get_queryset(self):
        if is_admin(self.request.user):
            queryset = self.queryset.filter(id_sucursal_id__in=branch_ids_for(self.request.user))
        elif self.request.method in ('GET', 'HEAD', 'OPTIONS'):
            queryset = self.queryset.filter(estado_laboral__iexact='ACTIVO', id_sucursal__activo=True)
        else:
            queryset = Profesional.objects.none()
        sucursal_id = self.request.query_params.get('sucursal')
        servicio_id = self.request.query_params.get('servicio')

        if sucursal_id:
            queryset = queryset.filter(id_sucursal_id=sucursal_id)
        if servicio_id:
            if not servicio_id.isdecimal():
                return queryset.none()
            profesionales_ids = ProfesionalServicio.objects.filter(
                id_servicio_id=int(servicio_id)
            ).values_list('id_profesional_id', flat=True)
            queryset = queryset.filter(id_profesional__in=profesionales_ids)
        return queryset.distinct()

    def _check_branch(self, branch_id):
        if not may_manage_branch(self.request.user, branch_id):
            raise PermissionDenied('No puede administrar profesionales de otra sucursal.')

    def perform_create(self, serializer):
        self._check_branch(serializer.validated_data['id_sucursal'].id_sucursal)
        serializer.save()

    def get_object(self):
        if is_admin(self.request.user) and self.action != 'list':
            obj = Profesional.objects.filter(pk=self.kwargs.get(self.lookup_field, self.kwargs.get('pk'))).first()
            if obj is None:
                raise NotFound()
            self._check_branch(obj.id_sucursal_id)
            self.check_object_permissions(self.request, obj)
            return obj
        return super().get_object()

    def perform_update(self, serializer):
        sucursal = serializer.validated_data.get('id_sucursal', serializer.instance.id_sucursal)
        self._check_branch(sucursal.id_sucursal)
        profesional = serializer.save()
        estado = (profesional.estado_laboral or '').upper()
        if estado in ('ACTIVO', 'INACTIVO'):
            usuario = profesional.id_usuario
            usuario.activo = estado == 'ACTIVO'
            usuario.save(update_fields=['activo'])

    # Baja lógica para preservar el historial de citas y liberar agenda futura.
    def destroy(self, request, *args, **kwargs):
        profesional = self.get_object()
        self._check_branch(profesional.id_sucursal_id)
        profesional.estado_laboral = 'INACTIVO'
        profesional.save(update_fields=['estado_laboral'])
        usuario = profesional.id_usuario
        usuario.activo = False
        usuario.save(update_fields=['activo'])

        return Response(status=status.HTTP_204_NO_CONTENT)

    # Endpoint personalizado: POST /api/personal/profesionales/{id}/asignar_servicios/
    @action(detail=True, methods=['post'], serializer_class=AsignarServiciosSerializer)
    def asignar_servicios(self, request, pk=None):
        profesional = self.get_object()
        self._check_branch(profesional.id_sucursal_id)
        serializer = AsignarServiciosSerializer(data=request.data)

        if serializer.is_valid():
            servicios_ids = serializer.validated_data['servicios_ids']
            servicios = list(Servicio.objects.filter(id_servicio__in=servicios_ids, id_sucursal_id=profesional.id_sucursal_id, activo=True))
            if len(servicios) != len(set(servicios_ids)):
                return Response({'servicios_ids': 'Todos los servicios deben pertenecer a la sucursal del profesional y estar activos.'}, status=status.HTTP_400_BAD_REQUEST)
            
            # Limpiar y registrar en tabla intermedia ProfesionalServicio
            with transaction.atomic():
                ProfesionalServicio.objects.filter(id_profesional=profesional).delete()
                for servicio_obj in servicios:
                    ProfesionalServicio.objects.create(id_profesional=profesional, id_servicio=servicio_obj)

            return Response(
                {"mensaje": "Servicios asignados correctamente al profesional.", "servicios_ids": servicios_ids},
                status=status.HTTP_200_OK
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class HorarioDisponibleViewSet(viewsets.ModelViewSet):
    queryset = HorarioDisponible.objects.all().order_by('dia_semana', 'hora_inicio')
    serializer_class = HorarioDisponibleSerializer
    permission_classes = [IsAuthenticated, IsBranchAdmin]

    def get_queryset(self):
        queryset = HorarioDisponible.objects.filter(id_profesional__id_sucursal_id__in=branch_ids_for(self.request.user))
        profesional_id = self.request.query_params.get('profesional')
        if profesional_id:
            queryset = queryset.filter(id_profesional_id=profesional_id)
        return queryset

    def get_object(self):
        obj = HorarioDisponible.objects.filter(pk=self.kwargs.get(self.lookup_field, self.kwargs.get('pk'))).first()
        if obj is None:
            raise NotFound()
        self._check_profesional(obj.id_profesional)
        self.check_object_permissions(self.request, obj)
        return obj

    def _check_profesional(self, profesional):
        if not may_manage_branch(self.request.user, profesional.id_sucursal_id):
            raise PermissionDenied('No puede modificar horarios de otra sucursal.')

    def perform_create(self, serializer):
        self._check_profesional(serializer.validated_data['id_profesional'])
        serializer.save()

    def perform_update(self, serializer):
        profesional = serializer.validated_data.get('id_profesional', serializer.instance.id_profesional)
        self._check_profesional(profesional)
        serializer.save()
