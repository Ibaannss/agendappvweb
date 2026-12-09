from django.contrib import admin

from .forms import UsuarioChangeForm, UsuarioCreationForm
from .models import AdministradorSucursal, Rol, Usuario


@admin.register(Rol)
class RolAdmin(admin.ModelAdmin):
    list_display = ('id_rol', 'nombre', 'descripcion')
    search_fields = ('nombre',)
    ordering = ('id_rol',)


class AdministradorSucursalInline(admin.TabularInline):
    model = AdministradorSucursal
    extra = 1
    autocomplete_fields = ('sucursal',)


@admin.register(Usuario)
class UsuarioAdmin(admin.ModelAdmin):
    form = UsuarioChangeForm
    add_form = UsuarioCreationForm
    list_display = ('id_usuario', 'correo', 'nombre', 'apellido', 'id_rol', 'activo', 'is_staff', 'is_superuser')
    search_fields = ('correo', 'nombre', 'apellido')
    list_filter = ('activo', 'is_staff', 'is_superuser', 'id_rol')
    ordering = ('id_usuario',)
    inlines = [AdministradorSucursalInline]

    fieldsets = (
        ('Cuenta', {'fields': ('correo', 'nueva_password', 'confirmar_password')}),
        ('Datos personales', {'fields': ('nombre', 'apellido', 'telefono')}),
        ('Rol y estado', {'fields': ('id_rol', 'activo')}),
        ('Permisos', {'fields': ('is_staff', 'is_superuser')}),
    )

    add_fieldsets = (
        ('Cuenta', {'fields': ('correo', 'password1', 'password2')}),
        ('Datos personales', {'fields': ('nombre', 'apellido', 'telefono')}),
        ('Rol y estado', {'fields': ('id_rol', 'activo')}),
        ('Permisos', {'fields': ('is_staff', 'is_superuser')}),
    )

    def get_form(self, request, obj=None, change=False, **kwargs):
        # Al crear (obj=None) usamos el formulario que pide contraseña.
        if obj is None:
            kwargs['form'] = self.add_form
        return super().get_form(request, obj, change=change, **kwargs)

    def get_fieldsets(self, request, obj=None):
        if obj is None:
            return self.add_fieldsets
        return super().get_fieldsets(request, obj)


@admin.register(AdministradorSucursal)
class AdministradorSucursalAdmin(admin.ModelAdmin):
    list_display = ('usuario', 'sucursal')
    list_filter = ('sucursal',)
    search_fields = ('usuario__correo', 'usuario__nombre', 'sucursal__nombre')
