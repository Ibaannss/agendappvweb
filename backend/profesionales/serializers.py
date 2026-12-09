from rest_framework import serializers
from django.db import transaction
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from authentication.models import Usuario
from .models import Profesional, HorarioDisponible

class HorarioDisponibleSerializer(serializers.ModelSerializer):
    nombre_dia = serializers.SerializerMethodField(read_only=True)
    id_profesional = serializers.PrimaryKeyRelatedField(
        queryset=Profesional.objects.all(),
        required=True
    )

    class Meta:
        model = HorarioDisponible
        fields = [
            'id_horario',
            'id_profesional',
            'dia_semana',
            'nombre_dia',
            'hora_inicio',
            'hora_fin'
        ]

    def get_nombre_dia(self, obj):
        dias = ['Domingo', 'Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado']
        if hasattr(obj, 'dia_semana') and 0 <= obj.dia_semana <= 6:
            return dias[obj.dia_semana]
        return 'Desconocido'

    def validate(self, attrs):
        inicio = attrs.get('hora_inicio', getattr(self.instance, 'hora_inicio', None))
        fin = attrs.get('hora_fin', getattr(self.instance, 'hora_fin', None))
        dia = attrs.get('dia_semana', getattr(self.instance, 'dia_semana', None))
        if dia is not None and not 0 <= dia <= 6:
            raise serializers.ValidationError({'dia_semana': 'El día debe estar entre 0 (domingo) y 6 (sábado).'})
        if inicio is not None and fin is not None and fin <= inicio:
            raise serializers.ValidationError({'hora_fin': 'La hora de término debe ser posterior al inicio.'})
        profesional = attrs.get('id_profesional', getattr(self.instance, 'id_profesional', None))
        if profesional and dia is not None and inicio is not None and fin is not None:
            cruces = HorarioDisponible.objects.filter(
                id_profesional=profesional, dia_semana=dia,
                hora_inicio__lt=fin, hora_fin__gt=inicio,
            )
            if self.instance:
                cruces = cruces.exclude(id_horario=self.instance.id_horario)
            if cruces.exists():
                raise serializers.ValidationError({'hora_inicio': 'Esta franja se cruza con otro horario del profesional.'})
        return attrs


class ProfesionalSerializer(serializers.ModelSerializer):
    nombre_completo = serializers.SerializerMethodField()
    correo = serializers.SerializerMethodField()
    telefono = serializers.SerializerMethodField()
    nombre_sucursal = serializers.SerializerMethodField()
    horarios = HorarioDisponibleSerializer(many=True, read_only=True)
    servicios = serializers.SerializerMethodField(read_only=True)

    # Campos de solo escritura para el formulario de alta
    nombre = serializers.CharField(write_only=True, required=False)
    apellido = serializers.CharField(write_only=True, required=False)
    correo_nuevo = serializers.EmailField(write_only=True, required=False)
    telefono_nuevo = serializers.CharField(write_only=True, required=False, allow_blank=True)
    password = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = Profesional
        fields = [
            'id_profesional',
            'id_usuario',
            'nombre_completo',
            'correo',
            'telefono',
            'nombre_sucursal',
            'especialidad',
            'porcentaje_comision',
            'estado_laboral',
            'horarios',
            'servicios',
            'nombre',
            'apellido',
            'correo_nuevo',
            'telefono_nuevo',
            'password',
        ]
        # Si el modelo Profesional tiene id_sucursal o id_local en BD, los dejamos flexibles:
        extra_kwargs = {
            'id_usuario': {'required': False, 'allow_null': True}
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Adaptación dinámica al nombre del campo de sucursal en el modelo (id_sucursal o id_local)
        for campo_fk in ['id_sucursal', 'id_local']:
            if hasattr(self.Meta.model, campo_fk):
                if campo_fk not in self.fields:
                    self.fields[campo_fk] = serializers.PrimaryKeyRelatedField(
                        queryset=self.Meta.model._meta.get_field(campo_fk).related_model.objects.all(),
                        required=False,
                        allow_null=True
                    )

    def get_nombre_completo(self, obj):
        try:
            return f"{obj.id_usuario.nombre} {obj.id_usuario.apellido}".strip()
        except Exception:
            return f"Profesional #{obj.id_profesional}"

    def get_correo(self, obj):
        try:
            return obj.id_usuario.correo or ""
        except Exception:
            return ""

    def get_telefono(self, obj):
        try:
            return obj.id_usuario.telefono or ""
        except Exception:
            return ""

    def get_nombre_sucursal(self, obj):
        try:
            sucursal = getattr(obj, 'id_sucursal', getattr(obj, 'id_local', None))
            if sucursal:
                return getattr(sucursal, 'nombre_comercial', getattr(sucursal, 'nombre', 'Principal'))
        except Exception:
            pass
        return "Principal"

    def get_servicios(self, obj):
        servicios = getattr(obj, 'servicios_activos', None)
        if servicios is None:
            servicios = obj.servicios.filter(activo=True).order_by('nombre')
        return [
            {
                'id_servicio': s.id_servicio,
                'id_sucursal': s.id_sucursal_id,
                'nombre': s.nombre,
                'descripcion': s.descripcion,
                'precio': str(s.precio),
                'duracion_minutos': s.duracion_minutos,
            }
            for s in servicios
        ]

    def validate(self, attrs):
        # El alta necesita sucursal, datos personales y credenciales completas.
        if self.instance is None:
            errores = {}
            if not attrs.get('id_sucursal'):
                errores['id_sucursal'] = 'Debe seleccionar una sucursal.'
            if not (attrs.get('nombre') or '').strip():
                errores['nombre'] = 'El nombre es obligatorio.'
            if not (attrs.get('apellido') or '').strip():
                errores['apellido'] = 'El apellido es obligatorio.'
            if not (attrs.get('correo_nuevo') or '').strip():
                errores['correo_nuevo'] = 'El correo es obligatorio.'
            if not attrs.get('password'):
                errores['password'] = 'La contraseña inicial es obligatoria.'
            if errores:
                raise serializers.ValidationError(errores)
        elif 'correo_nuevo' in attrs and not (attrs.get('correo_nuevo') or '').strip():
            raise serializers.ValidationError({'correo_nuevo': 'El correo no puede quedar vacío.'})
        return attrs

    def create(self, validated_data):
        nombre = validated_data.pop('nombre', '')
        apellido = validated_data.pop('apellido', '')
        correo = validated_data.pop('correo_nuevo', '')
        telefono = validated_data.pop('telefono_nuevo', '')
        raw_password = validated_data.pop('password', None)
        if not validated_data.get('id_usuario') and not raw_password:
            raise serializers.ValidationError({'password': 'La contraseña inicial es obligatoria.'})

        with transaction.atomic():
            usuario = validated_data.get('id_usuario', None)
            if not usuario and correo:
                # Validar si el correo ya existe para evitar la excepción IntegrityError
                usuario_existente = Usuario.objects.filter(correo=correo).first()
                if usuario_existente:
                    usuario = usuario_existente
                else:
                    usuario = Usuario.objects.create(
                        nombre=nombre,
                        apellido=apellido,
                        correo=correo,
                        telefono=telefono,
                        id_rol_id=2,  # PROFESIONAL
                        activo=True
                    )
                    usuario.set_password(raw_password)
                    usuario.save()

                validated_data['id_usuario'] = usuario

            return super().create(validated_data)

    def validate_correo_nuevo(self, value):
        correo = value.strip().lower()
        qs = Usuario.objects.filter(correo__iexact=correo)
        if self.instance:
            qs = qs.exclude(pk=self.instance.id_usuario_id)
        if qs.exists():
            raise serializers.ValidationError('Ya existe una cuenta con este correo.')
        return correo

    def validate_password(self, value):
        try:
            validate_password(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(list(exc.messages)) from exc
        return value

    def update(self, instance, validated_data):
        user_fields = {
            'nombre': 'nombre', 'apellido': 'apellido',
            'correo_nuevo': 'correo', 'telefono_nuevo': 'telefono',
        }
        user = instance.id_usuario
        for serializer_field, model_field in user_fields.items():
            if serializer_field in validated_data:
                setattr(user, model_field, validated_data.pop(serializer_field))
        password = validated_data.pop('password', None)
        if password:
            user.set_password(password)
        user.save()
        return super().update(instance, validated_data)


class AsignarServiciosSerializer(serializers.Serializer):
    servicios_ids = serializers.ListField(
        child=serializers.IntegerField(),
        write_only=True
    )
