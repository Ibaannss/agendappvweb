-- Esquema inicial del MVP para una base PostgreSQL nueva.
-- Las tablas mantenidas por Django (administrador_sucursal y aviso_cita_enviado)
-- se crean al ejecutar `python manage.py migrate`.
CREATE TABLE roles (
    id_rol SMALLSERIAL PRIMARY KEY,
    nombre VARCHAR(30) NOT NULL UNIQUE,
    descripcion VARCHAR(150)
);

INSERT INTO roles (id_rol, nombre, descripcion) VALUES
    (1, 'ADMINISTRADOR', 'Administrador de sucursal'),
    (2, 'PROFESIONAL', 'Profesional de servicios'),
    (3, 'CLIENTE', 'Cliente de la plataforma')
ON CONFLICT (id_rol) DO NOTHING;

CREATE TABLE usuario (
    id_usuario BIGSERIAL PRIMARY KEY,
    id_rol SMALLINT NOT NULL REFERENCES roles(id_rol),
    nombre VARCHAR(50) NOT NULL,
    apellido VARCHAR(50) NOT NULL,
    correo VARCHAR(150) NOT NULL UNIQUE,
    telefono VARCHAR(20),
    clave_hash VARCHAR(255) NOT NULL,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    fecha_creacion TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_login TIMESTAMPTZ,
    is_staff BOOLEAN NOT NULL DEFAULT FALSE,
    is_superuser BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE sucursal (
    id_sucursal BIGSERIAL PRIMARY KEY,
    nombre_comercial VARCHAR(100) NOT NULL,
    rut_empresa VARCHAR(12),
    telefono VARCHAR(20),
    direccion VARCHAR(255),
    correo VARCHAR(150),
    estado BOOLEAN NOT NULL DEFAULT TRUE,
    fecha_creacion TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE servicio (
    id_servicio BIGSERIAL PRIMARY KEY,
    id_sucursal BIGINT NOT NULL REFERENCES sucursal(id_sucursal),
    nombre VARCHAR(100) NOT NULL,
    descripcion TEXT,
    precio_base NUMERIC(12,2) NOT NULL CHECK (precio_base >= 0),
    duracion_min INTEGER NOT NULL CHECK (duracion_min > 0),
    activo BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE profesional (
    id_profesional BIGSERIAL PRIMARY KEY,
    id_usuario BIGINT NOT NULL UNIQUE REFERENCES usuario(id_usuario),
    id_sucursal BIGINT NOT NULL REFERENCES sucursal(id_sucursal),
    especialidad VARCHAR(100),
    porcentaje_comision NUMERIC(5,2) NOT NULL DEFAULT 0 CHECK (porcentaje_comision BETWEEN 0 AND 100),
    estado_laboral VARCHAR(20) NOT NULL DEFAULT 'ACTIVO'
);

CREATE TABLE profesional_servicio (
    id BIGSERIAL PRIMARY KEY,
    id_profesional BIGINT NOT NULL REFERENCES profesional(id_profesional) ON DELETE CASCADE,
    id_servicio BIGINT NOT NULL REFERENCES servicio(id_servicio) ON DELETE CASCADE,
    UNIQUE (id_profesional, id_servicio)
);

CREATE TABLE horario_disponible (
    id_horario BIGSERIAL PRIMARY KEY,
    id_profesional BIGINT NOT NULL REFERENCES profesional(id_profesional),
    dia_semana SMALLINT NOT NULL CHECK (dia_semana BETWEEN 0 AND 6),
    hora_inicio TIME NOT NULL,
    hora_fin TIME NOT NULL,
    CHECK (hora_fin > hora_inicio)
);

CREATE TABLE cita (
    id_cita BIGSERIAL PRIMARY KEY,
    id_sucursal BIGINT NOT NULL REFERENCES sucursal(id_sucursal),
    id_cliente BIGINT NOT NULL REFERENCES usuario(id_usuario),
    id_profesional BIGINT NOT NULL REFERENCES profesional(id_profesional),
    id_servicio BIGINT NOT NULL REFERENCES servicio(id_servicio),
    fecha_hora_inicio TIMESTAMPTZ NOT NULL,
    fecha_hora_fin TIMESTAMPTZ NOT NULL,
    estado VARCHAR(25) NOT NULL DEFAULT 'PENDIENTE'
        CHECK (estado IN ('PENDIENTE','CONFIRMADA','COMPLETADA','CANCELADA','NO_ASISTIO')),
    fecha_creacion TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (fecha_hora_fin > fecha_hora_inicio)
);

CREATE TABLE bloqueos_agenda (
    id_bloqueo BIGSERIAL PRIMARY KEY,
    id_profesional BIGINT NOT NULL REFERENCES profesional(id_profesional),
    fecha_inicio TIMESTAMPTZ NOT NULL,
    fecha_fin TIMESTAMPTZ NOT NULL,
    motivo VARCHAR(200),
    CHECK (fecha_fin > fecha_inicio)
);

CREATE INDEX ix_servicio_sucursal_activo ON servicio (id_sucursal, activo);
CREATE INDEX ix_profesional_sucursal_estado ON profesional (id_sucursal, estado_laboral);
CREATE INDEX ix_horario_profesional_dia ON horario_disponible (id_profesional, dia_semana, hora_inicio);
CREATE INDEX ix_cita_cliente_inicio ON cita (id_cliente, fecha_hora_inicio);
CREATE INDEX ix_cita_sucursal_inicio ON cita (id_sucursal, fecha_hora_inicio);
CREATE INDEX ix_cita_profesional_inicio_estado ON cita (id_profesional, fecha_hora_inicio, estado);
CREATE INDEX ix_bloqueo_profesional_intervalo ON bloqueos_agenda (id_profesional, fecha_inicio, fecha_fin);
