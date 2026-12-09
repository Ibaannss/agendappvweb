from django import forms
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from .models import Usuario


class UsuarioCreationForm(forms.ModelForm):
    """Formulario del admin para crear usuarios con contraseña."""

    password1 = forms.CharField(
        label='Contraseña',
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
    )
    password2 = forms.CharField(
        label='Confirmar contraseña',
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
    )

    class Meta:
        model = Usuario
        fields = (
            'correo', 'nombre', 'apellido', 'telefono',
            'id_rol', 'activo', 'is_staff', 'is_superuser',
        )

    def clean_password2(self):
        password1 = self.cleaned_data.get('password1')
        password2 = self.cleaned_data.get('password2')
        if password1 and password2 and password1 != password2:
            raise ValidationError('Las contraseñas no coinciden.')
        if password2:
            validate_password(password2, self.instance)
        return password2

    def save(self, commit=True):
        usuario = super().save(commit=False)
        usuario.set_password(self.cleaned_data['password1'])
        if commit:
            usuario.save()
        return usuario


class UsuarioChangeForm(forms.ModelForm):
    """Formulario del admin para editar usuarios y cambiar su contraseña."""

    nueva_password = forms.CharField(
        label='Nueva contraseña',
        required=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
        help_text='Déjala vacía para conservar la contraseña actual.',
    )
    confirmar_password = forms.CharField(
        label='Confirmar nueva contraseña',
        required=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
    )

    class Meta:
        model = Usuario
        fields = (
            'correo', 'nombre', 'apellido', 'telefono',
            'id_rol', 'activo', 'is_staff', 'is_superuser',
        )

    def clean(self):
        cleaned_data = super().clean()
        nueva = cleaned_data.get('nueva_password')
        confirmar = cleaned_data.get('confirmar_password')
        if nueva or confirmar:
            if nueva != confirmar:
                self.add_error('confirmar_password', 'Las contraseñas no coinciden.')
            elif nueva:
                validate_password(nueva, self.instance)
        return cleaned_data

    def save(self, commit=True):
        usuario = super().save(commit=False)
        nueva = self.cleaned_data.get('nueva_password')
        if nueva:
            usuario.set_password(nueva)
        if commit:
            usuario.save()
        return usuario
