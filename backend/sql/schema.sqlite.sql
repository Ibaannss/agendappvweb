-- Esquema de desarrollo local (SQLite). No sustituye PostgreSQL en producción.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS roles (
    id_rol INTEGER PRIMARY KEY,
    nombre VARCHAR(30) NOT NULL UNIQUE,
    descripcion VARCHAR(150)
);
INSERT OR IGNORE INTO roles (id_rol, nombre, descripcion) VALUES
    (1, 'ADMINISTRADOR', 'Administrador de sucursal'),
    (2, 'PROFESIONAL', 'Profesional de servicios'),
    (3, 'CLIENTE', 'Cliente de la plataforma');

CREATE TABLE IF NOT EXISTS usuario (
    id_usuario INTEGER PRIMARY KEY AUTOINCREMENT,
    id_rol INTEGER NOT NULL REFERENCES roles(id_rol),
    nombre VARCHAR(50) NOT NULL,
    apellido VARCHAR(50) NOT NULL,
    correo VARCHAR(150) NOT NULL UNIQUE,
    telefono VARCHAR(20),
    clave_hash VARCHAR(255) NOT NULL,
    activo INTEGER NOT NULL DEFAULT 1,
    fecha_creacion TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_login TEXT,
    is_staff INTEGER NOT NULL DEFAULT 0,
    is_superuser INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS sucursal (
    id_sucursal INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre_comercial VARCHAR(100) NOT NULL,
    rut_empresa VARCHAR(12), telefono VARCHAR(20), direccion VARCHAR(255), correo VARCHAR(150),
    estado INTEGER NOT NULL DEFAULT 1,
    fecha_creacion TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS servicio (
    id_servicio INTEGER PRIMARY KEY AUTOINCREMENT,
    id_sucursal INTEGER NOT NULL REFERENCES sucursal(id_sucursal),
    nombre VARCHAR(100) NOT NULL, descripcion TEXT,
    precio_base NUMERIC(12,2) NOT NULL CHECK (precio_base >= 0),
    duracion_min INTEGER NOT NULL CHECK (duracion_min > 0),
    activo INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS profesional (
    id_profesional INTEGER PRIMARY KEY AUTOINCREMENT,
    id_usuario INTEGER NOT NULL UNIQUE REFERENCES usuario(id_usuario),
    id_sucursal INTEGER NOT NULL REFERENCES sucursal(id_sucursal),
    especialidad VARCHAR(100), porcentaje_comision NUMERIC(5,2) NOT NULL DEFAULT 0,
    estado_laboral VARCHAR(20) NOT NULL DEFAULT 'ACTIVO'
);
CREATE TABLE IF NOT EXISTS profesional_servicio (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    id_profesional INTEGER NOT NULL REFERENCES profesional(id_profesional) ON DELETE CASCADE,
    id_servicio INTEGER NOT NULL REFERENCES servicio(id_servicio) ON DELETE CASCADE,
    UNIQUE (id_profesional, id_servicio)
);
CREATE TABLE IF NOT EXISTS horario_disponible (
    id_horario INTEGER PRIMARY KEY AUTOINCREMENT,
    id_profesional INTEGER NOT NULL REFERENCES profesional(id_profesional),
    dia_semana SMALLINT NOT NULL CHECK (dia_semana BETWEEN 0 AND 6),
    hora_inicio TEXT NOT NULL, hora_fin TEXT NOT NULL,
    CHECK (hora_fin > hora_inicio)
);
CREATE TABLE IF NOT EXISTS cita (
    id_cita INTEGER PRIMARY KEY AUTOINCREMENT,
    id_sucursal INTEGER NOT NULL REFERENCES sucursal(id_sucursal),
    id_cliente INTEGER NOT NULL REFERENCES usuario(id_usuario),
    id_profesional INTEGER NOT NULL REFERENCES profesional(id_profesional),
    id_servicio INTEGER NOT NULL REFERENCES servicio(id_servicio),
    fecha_hora_inicio TEXT NOT NULL, fecha_hora_fin TEXT NOT NULL,
    estado VARCHAR(25) NOT NULL DEFAULT 'PENDIENTE'
        CHECK (estado IN ('PENDIENTE','CONFIRMADA','COMPLETADA','CANCELADA','NO_ASISTIO')),
    fecha_creacion TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (fecha_hora_fin > fecha_hora_inicio)
);
CREATE TABLE IF NOT EXISTS bloqueos_agenda (
    id_bloqueo INTEGER PRIMARY KEY AUTOINCREMENT,
    id_profesional INTEGER NOT NULL REFERENCES profesional(id_profesional),
    fecha_inicio TEXT NOT NULL, fecha_fin TEXT NOT NULL, motivo VARCHAR(200),
    CHECK (fecha_fin > fecha_inicio)
);

CREATE INDEX IF NOT EXISTS ix_servicio_sucursal_activo ON servicio (id_sucursal, activo);
CREATE INDEX IF NOT EXISTS ix_profesional_sucursal_estado ON profesional (id_sucursal, estado_laboral);
CREATE INDEX IF NOT EXISTS ix_horario_profesional_dia ON horario_disponible (id_profesional, dia_semana, hora_inicio);
CREATE INDEX IF NOT EXISTS ix_cita_cliente_inicio ON cita (id_cliente, fecha_hora_inicio);
CREATE INDEX IF NOT EXISTS ix_cita_sucursal_inicio ON cita (id_sucursal, fecha_hora_inicio);
CREATE INDEX IF NOT EXISTS ix_cita_profesional_inicio_estado ON cita (id_profesional, fecha_hora_inicio, estado);
CREATE INDEX IF NOT EXISTS ix_bloqueo_profesional_intervalo ON bloqueos_agenda (id_profesional, fecha_inicio, fecha_fin);
