from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ('authentication', '0003_alter_rol_options'),
        ('catalogos', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='AdministradorSucursal',
            fields=[
                ('id', models.BigAutoField(primary_key=True, serialize=False)),
                ('sucursal', models.ForeignKey(db_column='id_sucursal', on_delete=django.db.models.deletion.CASCADE, to='catalogos.sucursal')),
                ('usuario', models.ForeignKey(db_column='id_usuario', on_delete=django.db.models.deletion.CASCADE, to='authentication.usuario')),
            ],
            options={'db_table': 'administrador_sucursal'},
        ),
        migrations.AddConstraint(
            model_name='administradorsucursal',
            constraint=models.UniqueConstraint(fields=('usuario', 'sucursal'), name='uq_admin_sucursal'),
        ),
    ]
