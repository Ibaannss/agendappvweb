from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True
    dependencies = [('reservas', '0001_initial')]
    operations = [
        migrations.CreateModel(
            name='AvisoCitaEnviado',
            fields=[
                ('id', models.BigAutoField(primary_key=True, serialize=False)),
                ('tipo', models.CharField(choices=[('CONFIRMACION', 'Confirmación'), ('RECORDATORIO', 'Recordatorio')], max_length=20)),
                ('enviado_en', models.DateTimeField(auto_now_add=True)),
                ('cita', models.ForeignKey(db_column='id_cita', on_delete=django.db.models.deletion.CASCADE, to='reservas.cita')),
            ],
            options={'db_table': 'aviso_cita_enviado'},
        ),
        migrations.AddConstraint(
            model_name='avisocitaenviado',
            constraint=models.UniqueConstraint(fields=('cita', 'tipo'), name='uq_aviso_cita_tipo'),
        ),
    ]
