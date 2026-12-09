from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny
from django.contrib.auth.hashers import check_password, make_password
from django.db import IntegrityError
from .models import Usuario
from profesionales.models import Profesional  # <-- 1. IMPORTACIÓN AGREGADA
from django.conf import settings
from django.core.mail import send_mail
from django.core.signing import TimestampSigner, BadSignature, SignatureExpired
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework_simplejwt.tokens import RefreshToken

class RegistroClienteView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        nombre = request.data.get('nombre', '').strip()
        apellido = request.data.get('apellido', '').strip()
        correo = request.data.get('correo', '').strip().lower()
        telefono = request.data.get('telefono', '').strip()
        clave = request.data.get('password') or request.data.get('clave', '')

        if not nombre or not apellido or not correo or not clave:
            return Response(
                {"error": "Nombre, apellido, correo y contraseña son obligatorios."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            validate_password(clave)
        except DjangoValidationError as exc:
            return Response({"error": list(exc.detail)}, status=status.HTTP_400_BAD_REQUEST)

        if Usuario.objects.filter(correo=correo).exists():
            return Response(
                {"error": "Ya existe una cuenta registrada con este correo electrónico."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Instanciar el usuario
            usuario = Usuario(
                nombre=nombre,
                apellido=apellido,
                correo=correo,
                telefono=telefono,
                activo=True
            )

            # Asignar rol (FK o campo entero)
            if hasattr(usuario, 'id_rol_id'):
                usuario.id_rol_id = 3
            elif hasattr(usuario, 'id_rol'):
                usuario.id_rol = 3

            # Asignar contraseña según la definición del modelo
            if hasattr(usuario, 'set_password'):
                usuario.set_password(clave)
            elif hasattr(usuario, 'password'):
                usuario.password = make_password(clave)
            elif hasattr(usuario, 'clave_hash'):
                usuario.clave_hash = make_password(clave)
            elif hasattr(usuario, 'clave'):
                usuario.clave = make_password(clave)

            usuario.save()

            # Obtener ID de rol
            rol_id_val = getattr(usuario, 'id_rol_id', getattr(usuario, 'id_rol', 3))
            if hasattr(rol_id_val, 'id_rol'):
                rol_id_val = rol_id_val.id_rol

            return Response({
                "mensaje": "Cliente registrado exitosamente.",
                "usuario": {
                    "id_usuario": getattr(usuario, 'id_usuario', getattr(usuario, 'id', None)),
                    "nombre": usuario.nombre,
                    "apellido": usuario.apellido,
                    "correo": usuario.correo,
                    "id_rol": rol_id_val,
                    "rol": "CLIENTE"
                }
            }, status=status.HTTP_201_CREATED)

        except IntegrityError as e:
            return Response(
                {"error": f"Error de integridad en BD: {str(e)}"},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            return Response(
                {"error": f"Error interno del servidor: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        correo = request.data.get('correo', '').strip().lower()
        clave = request.data.get('clave') or request.data.get('password', '')

        if not correo or not clave:
            return Response({"error": "Debe ingresar correo y contraseña."}, status=status.HTTP_400_BAD_REQUEST)

        # Buscar usuario insensible a mayúsculas/minúsculas
        usuario = Usuario.objects.filter(correo__iexact=correo).first()

        if not usuario:
            return Response({"error": "Credenciales inválidas o cuenta inactiva."}, status=status.HTTP_401_UNAUTHORIZED)

        if not usuario.activo:
            return Response({"error": "Credenciales inválidas o cuenta inactiva."}, status=status.HTTP_401_UNAUTHORIZED)

        user_pk = getattr(usuario, 'id_usuario', getattr(usuario, 'id', None))
        # Extraer hash o clave guardada
        hash_almacenado = (
            getattr(usuario, 'clave_hash', None) or 
            getattr(usuario, 'password', None) or 
            getattr(usuario, 'clave', None) or 
            ''
        )

        # Comparaciones posibles
        coincide_django = check_password(clave, hash_almacenado)

        valido = coincide_django

        if not valido:
            return Response({"error": "Credenciales inválidas."}, status=status.HTTP_401_UNAUTHORIZED)

        # Determinar rol
        rol_id_val = getattr(usuario, 'id_rol_id', getattr(usuario, 'id_rol', 3))
        if hasattr(rol_id_val, 'id_rol'):
            rol_id_val = rol_id_val.id_rol

        rol_id_int = int(rol_id_val or 3)
        roles_map = {1: 'ADMINISTRADOR', 2: 'PROFESIONAL', 3: 'CLIENTE', 4: 'CLIENTE'}
        rol_nombre = roles_map.get(rol_id_int, 'CLIENTE')

        # Payload base del usuario
        usuario_data = {
            "id_usuario": user_pk,
            "nombre": usuario.nombre,
            "apellido": usuario.apellido,
            "correo": usuario.correo,
            "telefono": getattr(usuario, 'telefono', '') or '',
            "id_rol": rol_id_int,
            "rol": rol_nombre
        }

        # <-- 2. BLOQUE AGREGADO: Si es PROFESIONAL, buscamos su perfil en la BD
        if rol_id_int == 2 or rol_nombre == 'PROFESIONAL':
            perfil = Profesional.objects.filter(id_usuario=usuario).first()
            if perfil:
                usuario_data["id_profesional"] = getattr(perfil, 'id_profesional', getattr(perfil, 'id', None))
                usuario_data["especialidad"] = perfil.especialidad or ""
                usuario_data["id_sucursal"] = getattr(perfil, 'id_sucursal_id', None)
            else:
                usuario_data["id_profesional"] = None
                usuario_data["especialidad"] = "General"

        refresh = RefreshToken.for_user(usuario)
        access = refresh.access_token
        access['rol'] = rol_nombre
        access['id_usuario'] = user_pk
        return Response({
            "mensaje": "Inicio de sesión exitoso",
            "usuario": usuario_data,
            "access": str(access),
            "refresh": str(refresh),
        }, status=status.HTTP_200_OK)
    



class SolicitarRecuperacionClaveView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        correo = request.data.get('correo', '').strip().lower()
        origen = request.data.get('origen', 'roles').strip().lower()

        if not correo:
            return Response(
                {"error": "Debes ingresar un correo electrónico válido."},
                status=status.HTTP_400_BAD_REQUEST
            )

        usuario = Usuario.objects.filter(correo__iexact=correo, activo=True).first()
        respuesta = {
            "mensaje": "Si el correo está registrado en AgendApp, recibirás el enlace para restablecer tu contraseña."
        }

        if usuario:
            signer = TimestampSigner(salt='agendapp-password-reset')
            firma_clave = (usuario.password or '')[-12:]
            token = signer.sign(f"{usuario.id_usuario}:{firma_clave}")
            reset_url = f"{settings.FRONTEND_BASE_URL}/recuperar_clave.html?token={token}&origen={origen}"

            send_mail(
                subject="Recuperación de contraseña - AgendApp",
                message=f"Hola {usuario.nombre}, restablece tu clave aquí: {reset_url}",
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[usuario.correo],
                fail_silently=True,
            )
            if settings.DEBUG:
                respuesta["debug_reset_url"] = reset_url

        return Response(respuesta, status=status.HTTP_200_OK)


class ConfirmarRecuperacionClaveView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        token = request.data.get('token', '').strip()
        nueva_clave = request.data.get('nueva_clave') or request.data.get('password', '')
        confirmar_clave = request.data.get('confirmar_clave', '')

        if not token or not nueva_clave:
            return Response(
                {"error": "El token y la nueva contraseña son obligatorios."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if len(nueva_clave) < 6:
            return Response(
                {"error": "La nueva contraseña debe tener al menos 6 caracteres."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if confirmar_clave and nueva_clave != confirmar_clave:
            return Response(
                {"error": "Las contraseñas no coinciden."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            signer = TimestampSigner(salt='agendapp-password-reset')
            payload = signer.unsign(token, max_age=900)  # Válido por 15 minutos
            user_id_str, firma_clave = payload.split(':', 1)
            usuario = Usuario.objects.filter(id_usuario=int(user_id_str), activo=True).first()

            if not usuario or (usuario.password or '')[-12:] != firma_clave:
                return Response(
                    {"error": "El enlace es inválido o ya fue utilizado."},
                    status=status.HTTP_400_BAD_REQUEST
                )
        except SignatureExpired:
            return Response(
                {"error": "El enlace ha expirado (15 minutos). Solicita uno nuevo."},
                status=status.HTTP_400_BAD_REQUEST
            )
        except (BadSignature, ValueError):
            return Response(
                {"error": "El enlace de recuperación no es válido."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Guarda la nueva contraseña cifrada (pbkdf2_sha256) en la columna clave_hash
        usuario.set_password(nueva_clave)
        usuario.save(update_fields=['password'])

        return Response(
            {"mensaje": "Contraseña actualizada correctamente. Redirigiendo..."},
            status=status.HTTP_200_OK
        )
