-- Ejecutar una vez sobre PostgreSQL, después de confirmar que no existan
-- reservas activas solapadas. La exclusión en BD protege incluso ante carreras.
CREATE EXTENSION IF NOT EXISTS btree_gist;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'ex_cita_profesional_intervalo_activo'
    ) THEN
        ALTER TABLE cita
        ADD CONSTRAINT ex_cita_profesional_intervalo_activo
        EXCLUDE USING gist (
            id_profesional WITH =,
            tstzrange(fecha_hora_inicio, fecha_hora_fin, '[)') WITH &&
        ) WHERE (estado <> 'CANCELADA');
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS ix_cita_profesional_inicio_estado
    ON cita USING btree (id_profesional, fecha_hora_inicio, estado);

CREATE INDEX IF NOT EXISTS ix_cita_sucursal_inicio
    ON cita USING btree (id_sucursal, fecha_hora_inicio);

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'ck_cita_horas_validas'
    ) THEN
        ALTER TABLE cita
        ADD CONSTRAINT ck_cita_horas_validas CHECK (fecha_hora_fin > fecha_hora_inicio);
    END IF;
END $$;
