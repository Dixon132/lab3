-- ==============================================================================
-- ESQUEMA POSTGRESQL (SUPABASE) — SISTEMA INTELIGENTE DE CONTROL DE PEAJE
-- Pegar y ejecutar completo en Supabase -> SQL Editor
-- ==============================================================================

CREATE TABLE IF NOT EXISTS usuarios (
    id SERIAL PRIMARY KEY,
    email_google VARCHAR(255) UNIQUE NOT NULL,
    nombre VARCHAR(255) NOT NULL,
    rol VARCHAR(32) NOT NULL CHECK (rol IN ('admin', 'operador')),
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS vehiculos (
    id SERIAL PRIMARY KEY,
    placa VARCHAR(16) UNIQUE NOT NULL,
    propietario VARCHAR(255) NOT NULL,
    categoria VARCHAR(32) NOT NULL CHECK (categoria IN ('moto', 'auto', 'minibus', 'camion', 'bus')),
    ejes INT NOT NULL DEFAULT 2,
    saldo NUMERIC(10, 2) NOT NULL DEFAULT 0.00,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS casetas (
    id SERIAL PRIMARY KEY,
    nombre VARCHAR(120) NOT NULL,
    ubicacion VARCHAR(255) NOT NULL
);

CREATE TABLE IF NOT EXISTS tarifas (
    id SERIAL PRIMARY KEY,
    categoria VARCHAR(32) NOT NULL CHECK (categoria IN ('moto', 'auto', 'minibus', 'camion', 'bus')),
    ejes INT NOT NULL DEFAULT 2,
    monto NUMERIC(10, 2) NOT NULL,
    UNIQUE (categoria, ejes)
);

CREATE TABLE IF NOT EXISTS pasos (
    id SERIAL PRIMARY KEY,
    placa_leida VARCHAR(32) NOT NULL,
    placa_normalizada VARCHAR(16) NOT NULL,
    confianza_ocr NUMERIC(5, 4) NOT NULL DEFAULT 0.0,
    categoria_detectada VARCHAR(32) NOT NULL,
    ejes_detectados INT NOT NULL DEFAULT 2,
    pasajeros INT NOT NULL DEFAULT 0, -- Bonus +5 pts: conteo de pasajeros por segmentación
    monto NUMERIC(10, 2) NOT NULL DEFAULT 0.00,
    caseta_id INT NOT NULL REFERENCES casetas(id),
    usuario_id INT NOT NULL REFERENCES usuarios(id),
    imagen_url TEXT NOT NULL DEFAULT '',
    estado VARCHAR(40) NOT NULL CHECK (estado IN ('aprobado', 'sin_saldo', 'no_registrada')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_pasos_placa_norm ON pasos(placa_normalizada);
CREATE INDEX IF NOT EXISTS idx_pasos_created_at ON pasos(created_at DESC);

CREATE TABLE IF NOT EXISTS alertas (
    id SERIAL PRIMARY KEY,
    paso_id INT NOT NULL REFERENCES pasos(id) ON DELETE CASCADE,
    tipo VARCHAR(40) NOT NULL CHECK (tipo IN ('no_registrada', 'sin_saldo')),
    atendida BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ==============================================================================
-- DATOS INICIALES (SEED)
-- ==============================================================================

-- 1. Lista blanca de usuarios Google (docente + estudiante como admin)
INSERT INTO usuarios (email_google, nombre, rol, activo) VALUES
    ('doc.alvaro.pinto.ma@unifranz.edu.bo', 'Ing. Alvaro Pinto (Docente)', 'admin', TRUE),
    ('lpze.diegoalex.quispe.to@unifranz.edu.bo', 'Diego Alex Quispe', 'admin', TRUE),
    ('diegoalextorrez@gmail.com', 'Diego Alex Torrez', 'operador', TRUE)
ON CONFLICT (email_google) DO NOTHING;

-- 2. Casetas de peaje (contexto La Paz, Bolivia)
INSERT INTO casetas (id, nombre, ubicacion) VALUES
    (1, 'Caseta 01 - Autopista La Paz', 'Autopista La Paz - El Alto Km 2'),
    (2, 'Caseta 02 - El Alto Sur', 'Autopista La Paz - El Alto Km 9'),
    (3, 'Caseta 03 - Viacha', 'Carretera a Viacha Km 5')
ON CONFLICT (id) DO NOTHING;
SELECT setval('casetas_id_seq', COALESCE((SELECT MAX(id) FROM casetas), 1));

-- 3. Tarifas en Bolivianos (Bs.) por categoría y número de ejes
INSERT INTO tarifas (categoria, ejes, monto) VALUES
    ('moto', 2, 1.50),
    ('auto', 2, 3.00),
    ('minibus', 2, 4.00),
    ('bus', 2, 6.00),
    ('bus', 3, 9.00),
    ('camion', 2, 8.00),
    ('camion', 3, 14.00),
    ('camion', 4, 20.00),
    ('camion', 5, 26.00),
    ('camion', 6, 32.00)
ON CONFLICT (categoria, ejes) DO NOTHING;

-- 4. 20 Vehículos registrados (placas reales fotografiadas en La Paz + variedad de categorías)
-- NOTA: 1 placa con saldo 0 (4763SAA) para probar alerta "sin_saldo".
--       Dejamos fuera algunas placas reales (ej. 5352KYD y 5610YTA) para probar alerta "no_registrada" en el demo!
INSERT INTO vehiculos (placa, propietario, categoria, ejes, saldo, activo) VALUES
    ('5267CRD', 'Carlos Mamani Quispe', 'auto', 2, 50.00, TRUE),
    ('4558LCD', 'María Elena Condori', 'auto', 2, 85.00, TRUE),
    ('1559ZED', 'Radio Taxi El Prado', 'auto', 2, 40.00, TRUE),
    ('5581PCD', 'Jorge Luis Choque', 'auto', 2, 30.00, TRUE),
    ('2551WRD', 'Roberto Carlos Nina', 'auto', 2, 60.00, TRUE),
    ('6314DCE', 'Andrea Fernanda Vargas', 'auto', 2, 45.00, TRUE),
    ('1871DCK', 'Luis Fernando Apaza', 'auto', 2, 25.00, TRUE),
    ('4090UDT', 'Sofía Alejandra Mendoza', 'auto', 2, 70.00, TRUE),
    ('3090RDN', 'Miguel Ángel Ticona', 'auto', 2, 35.00, TRUE),
    ('4744DHY', 'Valeria Morales Paz', 'auto', 2, 120.00, TRUE),
    ('1691SAH', 'Héctor Hugo Flores', 'auto', 2, 55.00, TRUE),
    ('4539ZKD', 'Patricia Torrez Lima', 'auto', 2, 48.00, TRUE),
    ('6334DUH', 'Fernando Gutiérrez', 'auto', 2, 90.00, TRUE),
    ('5287DIH', 'Lucía Beatriz Rojas', 'auto', 2, 65.00, TRUE),
    ('2992HQH', 'Diego Alejandro Loza', 'auto', 2, 100.00, TRUE),
    ('4763SAA', 'Raúl Pérez (Saldo Cero Demo)', 'auto', 2, 0.00, TRUE),
    ('1691IER', 'Sindicato Eduardo Avaroa', 'minibus', 2, 80.00, TRUE),
    ('198RHD', 'Sindicato Micro Línea 29', 'bus', 2, 150.00, TRUE),
    ('3412KLP', 'Transportes Pesados Illimani', 'camion', 3, 220.00, TRUE),
    ('8821MTO', 'Delivery Express La Paz', 'moto', 2, 30.00, TRUE)
ON CONFLICT (placa) DO NOTHING;
