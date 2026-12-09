from datetime import datetime, timedelta
from django.utils import timezone
from django.db import transaction
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.db.models import Q, Count, Sum

from .models import Cita, BloqueoAgenda
from .almuerzo import (
    HORA_ALMUERZO_FIN,
    HORA_ALMUERZO_INICIO,
    metadata_bloque_almuerzo,
    rango_almuerzo_dia,
)
from .serializers import CitaReadSerializer, CitaCreateSerializer, BloqueoAgendaSerializer
from profesionales.models import HorarioDisponible, Profesional, ProfesionalServicio
from catalogos.models import Servicio
from authentication.permissions import IsBranchAdmin, is_admin, is_client, is_professional, branch_ids_for, may_manage_branch
from notificaciones.correo import enviar_aviso
from notificaciones.models import AvisoCitaEnviado


class CitaViewSet(viewsets.ModelViewSet):
    queryset = Cita.objects.select_related(
        'id_cliente', 'id_profesional__id_usuario', 'id_servicio', 'id_sucursal'
    ).order_by('-fecha_hora_inicio')
    permission_classes = [IsAuthenticated]

    def get_permissions(self):
        # drf-spectacular instancia la vista para generar /api/schema/. En ese
        # contexto no hay usuario autenticado y no debe lanzarse PermissionDenied;
        # de lo contrario Swagger recibe un 403 al cargar el esquema.
        if getattr(self, 'swagger_fake_view', False):
            return [IsAuthenticated()]
        user = self.request.user
        action = getattr(self, 'action', None)
        if action in ('list', 'retrieve'):
            return [IsAuthenticated()]
        if action == 'create':
            if not is_client(user):
                raise PermissionDenied('Solo un cliente autenticado puede reservar una cita.')
            return [IsAuthenticated()]
        if action == 'cancelar_cita':
            if not (is_admin(user) or is_professional(user) or is_client(user)):
                raise PermissionDenied('Rol sin permiso para modificar citas.')
            return [IsAuthenticated()]
        if action == 'partial_update' and is_client(user):
            return [IsAuthenticated()]
        if action in ('partial_update', 'update', 'confirmar_cita', 'completar_cita'):
            if not (is_admin(user) or is_professional(user)):
                raise PermissionDenied('Solo el profesional responsable o un administrador puede cambiar este estado.')
            return [IsAuthenticated()]
        return [IsAuthenticated()]

    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            return CitaCreateSerializer
        return CitaReadSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        user = self.request.user
        action = getattr(self, 'action', None)
        if is_client(user):
            queryset = queryset.filter(id_cliente=user)
        elif is_professional(user):
            queryset = queryset.filter(id_profesional__id_usuario=user)
        elif is_admin(user):
            if action in ('list', None):
                queryset = queryset.filter(id_sucursal_id__in=branch_ids_for(user))
        else:
            return queryset.none()
        cliente_id = self.request.query_params.get('cliente')
        profesional_id = self.request.query_params.get('profesional')
        estado = self.request.query_params.get('estado')
        fecha = self.request.query_params.get('fecha')  # <-- Soporte filtro fecha YYYY-MM-DD

        if cliente_id and is_admin(user):
            queryset = queryset.filter(id_cliente_id=cliente_id)
        if profesional_id:
            queryset = queryset.filter(id_profesional_id=profesional_id)
        if estado:
            queryset = queryset.filter(estado=estado)
        if fecha:
            try:
                fecha_obj = datetime.strptime(fecha, "%Y-%m-%d").date()
                inicio_dia = timezone.make_aware(datetime.combine(fecha_obj, datetime.min.time()))
                fin_dia = inicio_dia + timedelta(days=1)
                queryset = queryset.filter(fecha_hora_inicio__gte=inicio_dia, fecha_hora_inicio__lt=fin_dia)
            except ValueError:
                pass

        return queryset

    def get_object(self):
        # Para IDs de otro tenant, resolver el objeto global y devolver 403 por
        # autorización de objeto en vez de ocultar el intento como un 404.
        if is_admin(self.request.user) and self.action not in ('list',):
            lookup_url_kwarg = self.lookup_url_kwarg or self.lookup_field
            obj = Cita.objects.filter(**{self.lookup_field: self.kwargs[lookup_url_kwarg]}).first()
            if obj is None:
                from rest_framework.exceptions import NotFound
                raise NotFound()
            if not may_manage_branch(self.request.user, obj.id_sucursal_id):
                raise PermissionDenied('No puede acceder a citas de otra sucursal.')
            return obj
        obj = super().get_object()
        if is_client(self.request.user) and obj.id_cliente_id != self.request.user.id_usuario:
            raise PermissionDenied('Solo puede acceder a sus propias citas.')
        if is_professional(self.request.user) and obj.id_profesional.id_usuario_id != self.request.user.id_usuario:
            raise PermissionDenied('Solo puede acceder a su propia agenda.')
        return obj

    def create(self, request, *args, **kwargs):
        try:
            with transaction.atomic():
                candidate = self.get_serializer(data=request.data)
                if not candidate.is_valid():
                    if 'solapamiento' in candidate.errors or 'bloqueo' in candidate.errors:
                        return Response({'error': 'El bloque acaba de dejar de estar disponible. Selecciona otro horario.'}, status=status.HTTP_409_CONFLICT)
                    from rest_framework.exceptions import ValidationError
                    raise ValidationError(candidate.errors)
                profesional_id = candidate.validated_data['id_profesional'].id_profesional
                profesional = Profesional.objects.select_for_update().filter(id_profesional=profesional_id).first()
                if profesional is None:
                    return Response({'error': 'El profesional ya no está disponible.'}, status=status.HTTP_409_CONFLICT)
                inicio = candidate.validated_data['fecha_hora_inicio']
                fin = candidate.validated_data['fecha_hora_fin']
                conflicto = Cita.objects.filter(
                    id_profesional_id=profesional_id,
                    fecha_hora_inicio__lt=fin,
                    fecha_hora_fin__gt=inicio,
                ).exclude(estado='CANCELADA').exists()
                bloqueo = BloqueoAgenda.objects.filter(
                    id_profesional_id=profesional_id,
                    fecha_inicio__lt=fin,
                    fecha_fin__gt=inicio,
                ).exists()
                if conflicto or bloqueo:
                    return Response({'error': 'El bloque acaba de dejar de estar disponible. Selecciona otro horario.'}, status=status.HTTP_409_CONFLICT)
                cita = candidate.save(estado='CONFIRMADA')
                transaction.on_commit(lambda: self._notificar(
                    cita.pk,
                    (AvisoCitaEnviado.CONFIRMACION, AvisoCitaEnviado.AVISO_PROFESIONAL),
                ))
        except IntegrityError:
            return Response({'error': 'El horario acaba de ser reservado por otra persona. Elige otro bloque.'}, status=status.HTTP_409_CONFLICT)
        read_serializer = CitaReadSerializer(cita)
        return Response(read_serializer.data, status=status.HTTP_201_CREATED)

    @staticmethod
    def _notificar(cita_id, tipos):
        """Envía en segundo plano los avisos indicados y registra cualquier fallo."""
        import logging

        logger = logging.getLogger(__name__)
        try:
            cita = Cita.objects.select_related(
                'id_cliente', 'id_sucursal', 'id_servicio', 'id_profesional__id_usuario'
            ).get(pk=cita_id)
        except Exception:
            logger.exception('No se pudo cargar la cita %s para notificar', cita_id)
            return
        for tipo in tipos:
            try:
                enviar_aviso(cita, tipo)
            except Exception:
                logger.exception('No se pudo enviar el aviso %s de la cita %s', tipo, cita_id)

    @action(detail=True, methods=['post', 'patch'], url_path='confirmar')
    def confirmar_cita(self, request, pk=None):
        """Marca la cita como CONFIRMADA por el profesional."""
        cita = self.get_object()
        if is_professional(request.user) and cita.id_profesional.id_usuario_id != request.user.id_usuario:
            raise PermissionDenied('Solo el profesional responsable puede confirmar esta cita.')
        if cita.estado == 'CANCELADA':
            return Response({'error': 'No se puede confirmar una cita cancelada.'}, status=status.HTTP_400_BAD_REQUEST)
        if cita.estado not in ('PENDIENTE', 'CONFIRMADA'):
            return Response({'error': 'Solo se pueden confirmar citas pendientes o ya confirmadas.'}, status=status.HTTP_400_BAD_REQUEST)
        cita.estado = 'CONFIRMADA'
        cita.save()
        transaction.on_commit(lambda: self._notificar(cita.pk, (AvisoCitaEnviado.CONFIRMACION,)))
        return Response({"mensaje": f"Cita #{cita.id_cita} confirmada exitosamente.", "estado": cita.estado}, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post', 'patch'], url_path='completar')
    def completar_cita(self, request, pk=None):
        """Marca la cita como COMPLETADA / FINALIZADA."""
        cita = self.get_object()
        if is_professional(request.user) and cita.id_profesional.id_usuario_id != request.user.id_usuario:
            raise PermissionDenied('Solo el profesional responsable puede completar esta cita.')
        if cita.estado == 'CANCELADA':
            return Response({'error': 'No se puede completar una cita cancelada.'}, status=status.HTTP_400_BAD_REQUEST)
        if cita.estado not in ('PENDIENTE', 'CONFIRMADA'):
            return Response({'error': 'Solo se pueden completar citas pendientes o confirmadas.'}, status=status.HTTP_400_BAD_REQUEST)
        cita.estado = 'COMPLETADA'
        cita.save()
        return Response({"mensaje": f"Cita #{cita.id_cita} completada.", "estado": cita.estado}, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post', 'patch'], url_path='cancelar')
    def cancelar_cita(self, request, pk=None):
        """Cancela la cita liberando el slot para otros usuarios."""
        cita = self.get_object()
        if is_client(request.user) and cita.id_cliente_id != request.user.id_usuario:
            raise PermissionDenied('Solo puede cancelar sus propias citas.')
        if cita.estado == 'CANCELADA':
            return Response({"mensaje": "La cita ya se encuentra cancelada."}, status=status.HTTP_400_BAD_REQUEST)
        if cita.estado in ('COMPLETADA', 'NO_ASISTIO'):
            return Response({"error": "No se puede cancelar una cita ya finalizada."}, status=status.HTTP_400_BAD_REQUEST)
        
        cita.estado = 'CANCELADA'
        cita.save()
        transaction.on_commit(lambda: self._notificar(
            cita.pk,
            (AvisoCitaEnviado.CANCELACION, AvisoCitaEnviado.CANCELACION_PROF),
        ))
        return Response({"mensaje": f"Cita #{cita.id_cita} cancelada exitosamente.", "estado": cita.estado}, status=status.HTTP_200_OK)

    def perform_update(self, serializer):
        anterior = serializer.instance.estado
        nuevo = serializer.validated_data.get('estado', anterior)
        if is_client(self.request.user):
            if set(serializer.validated_data) != {'fecha_hora_inicio', 'fecha_hora_fin', 'id_sucursal'} or anterior not in ('PENDIENTE', 'CONFIRMADA'):
                raise PermissionDenied('El cliente solo puede reprogramar una cita activa propia.')
        transiciones = {
            'PENDIENTE': {'CONFIRMADA', 'COMPLETADA', 'CANCELADA'},
            'CONFIRMADA': {'COMPLETADA', 'CANCELADA', 'NO_ASISTIO'},
            'COMPLETADA': set(),
            'NO_ASISTIO': set(),
            'CANCELADA': set(),
        }
        if nuevo != anterior and nuevo not in transiciones.get(anterior, set()):
            raise ValidationError({'estado': f'Transición no permitida: {anterior} -> {nuevo}.'})
        serializer.save()
        if nuevo == 'CANCELADA' and anterior != 'CANCELADA':
            transaction.on_commit(lambda: self._notificar(
                serializer.instance.pk,
                (AvisoCitaEnviado.CANCELACION, AvisoCitaEnviado.CANCELACION_PROF),
            ))


class BloqueoAgendaViewSet(viewsets.ModelViewSet):
    queryset = BloqueoAgenda.objects.all()
    serializer_class = BloqueoAgendaSerializer
    permission_classes = [IsBranchAdmin]

    def get_queryset(self):
        qs = super().get_queryset()
        if not is_admin(self.request.user):
            return qs.none()
        return qs.filter(id_profesional__id_sucursal_id__in=branch_ids_for(self.request.user))

    def perform_create(self, serializer):
        profesional = serializer.validated_data['id_profesional']
        if not may_manage_branch(self.request.user, profesional.id_sucursal_id):
            raise PermissionDenied('No puede administrar la agenda de otra sucursal.')
        serializer.save()

    def perform_update(self, serializer):
        profesional = serializer.validated_data.get('id_profesional', serializer.instance.id_profesional)
        if not may_manage_branch(self.request.user, profesional.id_sucursal_id):
            raise PermissionDenied('No puede administrar la agenda de otra sucursal.')
        serializer.save()


class DisponibilidadView(APIView):
    """
    Cálculo de slots disponibles:
    GET /api/reservas/disponibilidad/?profesional=1&servicio=1&fecha=2026-08-31
    """
    permission_classes = [AllowAny]

    def get(self, request):
        profesional_id = request.query_params.get('profesional')
        servicio_id = request.query_params.get('servicio')
        fecha_str = request.query_params.get('fecha')

        if not (profesional_id and servicio_id and fecha_str):
            return Response(
                {"error": "Debe proporcionar profesional, servicio y fecha (YYYY-MM-DD)."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            fecha_consulta = datetime.strptime(fecha_str, "%Y-%m-%d").date()
        except ValueError:
            return Response({"error": "Formato de fecha inválido. Use YYYY-MM-DD."}, status=status.HTTP_400_BAD_REQUEST)
        if fecha_consulta < timezone.localdate():
            return Response({"fecha": fecha_str, "slots": [], "total_slots": 0, "mensaje": "No se puede consultar disponibilidad en fechas pasadas."}, status=status.HTTP_200_OK)

        # 1. Obtener Servicio
        try:
            servicio = Servicio.objects.get(id_servicio=servicio_id, activo=True)
        except Servicio.DoesNotExist:
            return Response({"error": "Servicio no encontrado o inactivo."}, status=status.HTTP_404_NOT_FOUND)

        duracion_min = getattr(servicio, 'duracion_minutos', getattr(servicio, 'duracion_min', 30))

        profesional = Profesional.objects.filter(id_profesional=profesional_id, estado_laboral__iexact='ACTIVO', id_sucursal_id=servicio.id_sucursal_id).first()
        if profesional is None:
            return Response({'error': 'Profesional no encontrado o inactivo en la sucursal del servicio.'}, status=status.HTTP_404_NOT_FOUND)
        if not ProfesionalServicio.objects.filter(id_profesional=profesional, id_servicio=servicio).exists():
            return Response({'error': 'El profesional no ofrece el servicio seleccionado.'}, status=status.HTTP_400_BAD_REQUEST)

        # 2. Conversión a día PostgreSQL (0=Dom, 1=Lun, ..., 6=Sáb)
        dia_postgres = (fecha_consulta.weekday() + 1) % 7

        # 3. Consultar horario laboral
        horarios = HorarioDisponible.objects.filter(id_profesional_id=profesional_id, dia_semana=dia_postgres)
        if not horarios.exists():
            return Response({
                "fecha": fecha_str,
                "slots_disponibles": [],
                "slots": [],
                "total_slots": 0,
                "bloque_almuerzo": metadata_bloque_almuerzo(aplica_en_jornada=False),
                "mensaje": "El profesional no atiende este día."
            })

        # 4. Obtener citas y bloqueos existentes
        tz = timezone.get_current_timezone()
        inicio_dia = timezone.make_aware(datetime.combine(fecha_consulta, datetime.min.time()), tz)
        fin_dia = timezone.make_aware(datetime.combine(fecha_consulta, datetime.max.time()), tz)
        almuerzo_inicio, almuerzo_fin = rango_almuerzo_dia(fecha_consulta, tz)
        aplica_en_jornada = any(
            h.hora_inicio < HORA_ALMUERZO_FIN and h.hora_fin > HORA_ALMUERZO_INICIO
            for h in horarios
        )

        citas_ocupadas = Cita.objects.filter(
            id_profesional_id=profesional_id,
            fecha_hora_inicio__lt=fin_dia,
            fecha_hora_fin__gt=inicio_dia
        ).exclude(estado='CANCELADA')

        bloqueos = BloqueoAgenda.objects.filter(
            id_profesional_id=profesional_id,
            fecha_inicio__lt=fin_dia,
            fecha_fin__gt=inicio_dia
        )

        slots_disponibles = []

        # 5. Generar bloques excluyendo citas, bloqueos y la hora de almuerzo (12:00-13:00)
        for h in horarios:
            cursor = timezone.make_aware(datetime.combine(fecha_consulta, h.hora_inicio), tz)
            limite = timezone.make_aware(datetime.combine(fecha_consulta, h.hora_fin), tz)

            while cursor + timedelta(minutes=duracion_min) <= limite:
                slot_fin = cursor + timedelta(minutes=duracion_min)

                choca_cita = any(
                    (cursor < c.fecha_hora_fin and slot_fin > c.fecha_hora_inicio)
                    for c in citas_ocupadas
                )

                choca_bloqueo = any(
                    (cursor < b.fecha_fin and slot_fin > b.fecha_inicio)
                    for b in bloqueos
                )

                choca_almuerzo = (cursor < almuerzo_fin and slot_fin > almuerzo_inicio)

                if not choca_cita and not choca_bloqueo and not choca_almuerzo:
                    slots_disponibles.append({
                        "hora_inicio": cursor.strftime("%H:%M"),
                        "hora_fin": slot_fin.strftime("%H:%M"),
                        "datetime_inicio": cursor.isoformat(),
                        "datetime_fin": slot_fin.isoformat()
                    })

                cursor += timedelta(minutes=30)

        return Response({
            "profesional_id": profesional_id,
            "servicio": servicio.nombre,
            "duracion_min": duracion_min,
            "fecha": fecha_str,
            "total_slots": len(slots_disponibles),
            "bloque_almuerzo": metadata_bloque_almuerzo(aplica_en_jornada=aplica_en_jornada),
            "slots": slots_disponibles
        })


class MetricasAdminView(APIView):
    permission_classes = [IsBranchAdmin]

    def get(self, request):
        citas = Cita.objects.filter(id_sucursal_id__in=branch_ids_for(request.user))
        for key in ('desde', 'hasta'):
            value = request.query_params.get(key)
            if not value:
                continue
            try:
                fecha = datetime.strptime(value, '%Y-%m-%d').date()
            except ValueError:
                return Response({'error': f'El parámetro {key} debe tener formato YYYY-MM-DD.'}, status=status.HTTP_400_BAD_REQUEST)
            limite = timezone.make_aware(datetime.combine(fecha, datetime.min.time()))
            if key == 'desde':
                citas = citas.filter(fecha_hora_inicio__gte=limite)
            else:
                citas = citas.filter(fecha_hora_inicio__lt=limite + timedelta(days=1))

        estados = {row['estado']: row['total'] for row in citas.values('estado').annotate(total=Count('id_cita'))}
        completadas = estados.get('COMPLETADA', 0)
        ausentes = estados.get('NO_ASISTIO', 0)
        total_observadas = completadas + ausentes
        agregados = citas.filter(estado__in=['PENDIENTE', 'CONFIRMADA']).aggregate(
            ingresos_estimados=Sum('id_servicio__precio')
        )
        por_profesional = citas.values(
            'id_profesional_id', 'id_profesional__id_usuario__nombre', 'id_profesional__id_usuario__apellido'
        ).annotate(total=Count('id_cita', filter=Q(estado__in=['PENDIENTE', 'CONFIRMADA', 'COMPLETADA', 'NO_ASISTIO'])))
        return Response({
            'total_citas': sum(estados.values()),
            'estados': estados,
            'ingresos_estimados': str(agregados['ingresos_estimados'] or 0),
            'tasa_asistencia': round(completadas / total_observadas * 100, 1) if total_observadas else None,
            'por_profesional': list(por_profesional),
        })
