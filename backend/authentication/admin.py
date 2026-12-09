from django.contrib import admin
from .models import Usuario, Rol, AdministradorSucursal

@admin.register(Rol)
class RolAdmin(admin.ModelAdmin):
    list_display = ('id_rol', 'nombre', 'descripcion')
    search_fields = ('nombre',)
    ordering = ('id_rol',)

@admin.register(Usuario)
class UsuarioAdmin(admin.ModelAdmin):
    list_display = ('id_usuario', 'correo', 'nombre', 'apellido', 'id_rol', 'activo', 'is_staff', 'is_superuser')
    search_fields = ('correo', 'nombre', 'apellido')
    list_filter = ('activo', 'is_staff', 'is_superuser', 'id_rol')
    ordering = ('id_usuario',)
    # Agrega esta línea para evitar el conflicto con Python 3.14:
    fields = ('correo', 'nombre', 'apellido', 'id_rol', 'activo', 'is_staff', 'is_superuser')


@admin.register(AdministradorSucursal)
class AdministradorSucursalAdmin(admin.ModelAdmin):
    list_display = ('usuario', 'sucursal')
    list_filter = ('sucursal',)
    search_fields = ('usuario__correo', 'usuario__nombre', 'sucursal__nombre')
