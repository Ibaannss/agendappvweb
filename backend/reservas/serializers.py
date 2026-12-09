from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers
from .models import Cita, BloqueoAgenda
from .almuerzo import cruza_almuerzo
from catalogos.models import Servicio
from profesionales.models import HorarioDisponible, ProfesionalServicio

class CitaReadSerializer(serializers.ModelSerializer):
    cliente_nombre = serializers.SerializerMethodField()
    profesional_nombre = serializers.SerializerMethodField()
    servicio_nombre = serializers.ReadOnlyField(source='id_servicio.nombre')
    sucursal_nombre = serializers.ReadOnlyField(source='id_sucursal.nombre')
    precio = serializers.ReadOnlyField(source='id_servicio.precio')

    class Meta:
        model = Cita
        fields = [
            'id_cita',
            'id_sucursal',
            'sucursal_nombre',
            'id_cliente',
            'cliente_nombre',
            'id_profesional',
            'profesional_nombre',
            'id_servicio',
            'servicio_nombre',
            'precio',
            'fecha_hora_inicio',
            'fecha_hora_fin',
            'estado',
            'fecha_creacion'
        ]

    def get_cliente_nombre(self, obj):
        if not obj.id_cliente:
            return "Sin cliente"
        return f"{obj.id_cliente.nombre} {obj.id_cliente.apellido}".strip()

    def get_profesional_nombre(self, obj):
        if not obj.id_profesional or not hasattr(obj.id_profesional, 'id_usuario'):
            return "Sin profesional"
        return f"{obj.id_profesional.id_usuario.nombre} {obj.id_profesional.id_usuario.apellido}".strip()


class CitaCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Cita
        fields = [
            'id_cita',
            'id_sucursal',
            'id_cliente',
            'id_profesional',
            'id_servicio',
            'fecha_hora_inicio',
            'fecha_hora_fin',
            'estado'
        ]
        extra_kwargs = {
            'fecha_hora_fin': {'required': False},
            'estado': {'default': 'CONFIRMADA'},
            # El cliente se obtiene siempre del JWT; nunca se acepta del cuerpo.
            # La sucursal se deduce del profesional si no viene informada.
            'id_cliente': {'read_only': True},
            'id_sucursal': {'required': False},
        }

    def validate(self, attrs):
        # --- INICIO BLOQUE NUEVO (Solo para PATCH exclusivo de estado) ---
        campos_agenda = {'id_profesional', 'id_servicio', 'fecha_hora_inicio', 'fecha_hora_fin'}
        if self.instance is not None and not any(campo in attrs for campo in campos_agenda):
            if self.instance.estado == 'CANCELADA' and attrs.get('estado') != 'CANCELADA':
                raise serializers.ValidationError({
                    "estado": "No se puede finalizar una cita que ya fue cancelada."
                })
            return attrs
        # --- FIN BLOQUE NUEVO ---
        profesional = attrs.get('id_profesional', getattr(self.instance, 'id_profesional', None))
        servicio = attrs.get('id_servicio', getattr(self.instance, 'id_servicio', None))
        inicio = attrs.get('fecha_hora_inicio', getattr(self.instance, 'fecha_hora_inicio', None))
        sucursal = attrs.get('id_sucursal', getattr(self.instance, 'id_sucursal', None))
        request = self.context.get('request')
        if self.instance is None and request and request.user.is_authenticated:
            attrs['id_cliente'] = request.user
        cliente = attrs.get('id_cliente') or getattr(self.instance, 'id_cliente', None)

        if profesional and servicio:
            if not servicio.activo or not profesional.id_sucursal.activo:
                raise serializers.ValidationError({'id_servicio': 'La sucursal y el servicio deben estar activos.'})
            if profesional.id_sucursal_id != servicio.id_sucursal_id:
                raise serializers.ValidationError({'id_servicio': 'El servicio no pertenece a la sucursal del profesional.'})
            if not ProfesionalServicio.objects.filter(id_profesional=profesional, id_servicio=servicio).exists():
                raise serializers.ValidationError({'id_servicio': 'El profesional no ofrece este servicio.'})
            if (profesional.estado_laboral or '').upper() not in ('ACTIVO', 'ACTIVE'):
                raise serializers.ValidationError({'id_profesional': 'El profesional no está habilitado para recibir reservas.'})
            if sucursal and sucursal.id_sucursal != profesional.id_sucursal_id:
                raise serializers.ValidationError({'id_sucursal': 'La sucursal no coincide con la del profesional y el servicio.'})
            attrs['id_sucursal'] = profesional.id_sucursal

        if cliente and int(getattr(cliente, 'id_rol_id', 0)) not in (3, 4):
            raise serializers.ValidationError({'id_cliente': 'Solo una cuenta de cliente puede reservar una cita.'})

        if not inicio:
            raise serializers.ValidationError({"fecha_hora_inicio": "Debe especificar la fecha y hora de inicio."})

        if not profesional or not servicio:
            raise serializers.ValidationError('Debe indicar profesional y servicio.')

        # 1. Calcular automáticamente la hora de fin según la duración del servicio
        duracion = getattr(servicio, 'duracion_minutos', getattr(servicio, 'duracion_min', 30))
        fin = inicio + timedelta(minutes=duracion)
        attrs['fecha_hora_fin'] = fin

        # 2. Validar que no sea un DÍA anterior a hoy (evita el bloqueo por diferencia horaria UTC/Chile)
        ahora_local = timezone.localtime(timezone.now()).date()
        fecha_reserva = inicio.date() if hasattr(inicio, 'date') else inicio

        if fecha_reserva < ahora_local:
            raise serializers.ValidationError({
                "fecha_hora_inicio": "No se pueden agendar citas en fechas anteriores a hoy."
            })

        dia_postgres = (fecha_reserva.weekday() + 1) % 7
        hora_inicio_local = timezone.localtime(inicio).time()
        hora_fin_local = timezone.localtime(fin).time()
        turnos = HorarioDisponible.objects.filter(id_profesional=profesional, dia_semana=dia_postgres)
        if not any(h.hora_inicio <= hora_inicio_local and h.hora_fin >= hora_fin_local for h in turnos):
            raise serializers.ValidationError({'fecha_hora_inicio': 'La cita debe quedar dentro de un turno laboral vigente.'})

        # 3. Validar solapamiento con otras citas activas del profesional
        citas_solapadas = Cita.objects.filter(
            id_profesional=profesional,
            fecha_hora_inicio__lt=fin,
            fecha_hora_fin__gt=inicio
        ).exclude(estado='CANCELADA')

        if self.instance:
            citas_solapadas = citas_solapadas.exclude(id_cita=self.instance.id_cita)

        if citas_solapadas.exists():
            raise serializers.ValidationError({
                "solapamiento": "El profesional ya tiene una cita reservada en este intervalo de tiempo."
            })

        # 4. Validar bloque fijo de almuerzo (12:00 - 13:00)
        if cruza_almuerzo(inicio, fin):
            raise serializers.ValidationError({
                "almuerzo": "El rango de 12:00 a 13:00 está inhabilitado por hora de almuerzo de los profesionales."
            })

        # 5. Validar colisión con bloqueos de agenda
        bloqueos = BloqueoAgenda.objects.filter(
            id_profesional=profesional,
            fecha_inicio__lt=fin,
            fecha_fin__gt=inicio
        )
        if bloqueos.exists():
            raise serializers.ValidationError({
                "bloqueo": "El horario seleccionado coincide con un bloqueo de agenda del profesional."
            })

        return attrs


class BloqueoAgendaSerializer(serializers.ModelSerializer):
    class Meta:
        model = BloqueoAgenda
        fields = '__all__'
