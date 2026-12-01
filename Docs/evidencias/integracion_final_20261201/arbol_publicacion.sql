-- SOLO LECTURA: filas que la publicación en cascada del POI pasaría a PUBLICADO
-- (mismo alcance que poi_publication_service.publicar).
WITH poi AS (SELECT e.id FROM entidades e WHERE e.codigo = 'poi-paseo-del-bosque-la-plata'),
obras_ AS (SELECT o.id FROM obras o WHERE o.poi_id IN (SELECT id FROM poi)),
elems AS (SELECT el.id FROM elementos el WHERE el.obra_id IN (SELECT id FROM obras_)),
subs AS (SELECT s.id FROM subelementos s WHERE s.elemento_id IN (SELECT id FROM elems)),
estructurales AS (SELECT id FROM poi UNION SELECT id FROM obras_ UNION SELECT id FROM elems UNION SELECT id FROM subs),
relacionadas AS (
  SELECT CASE WHEN r.origen_id IN (SELECT id FROM estructurales) THEN r.destino_id ELSE r.origen_id END AS id
  FROM relaciones r
  WHERE r.origen_id IN (SELECT id FROM estructurales) OR r.destino_id IN (SELECT id FROM estructurales)
),
conocimiento AS (SELECT e.id FROM entidades e WHERE e.id IN (SELECT id FROM relacionadas) AND e.tipo_entidad IN ('PERSONA', 'SIMBOLO'))
SELECT 'entidad' AS clase, e.codigo, e.estado AS estado_actual FROM entidades e
  WHERE e.id IN (SELECT id FROM estructurales) AND e.estado NOT IN ('PUBLICADO', 'ARCHIVADO')
UNION ALL
SELECT 'contenido_estructural', c.codigo, c.estado_editorial FROM contenidos c
  WHERE c.entidad_id IN (SELECT id FROM estructurales) AND c.estado_editorial <> 'PUBLICADO'
UNION ALL
SELECT 'contenido_saber_mas_relacionado', c.codigo, c.estado_editorial FROM contenidos c
  WHERE c.tipo = 'SABER_MAS' AND c.entidad_id IN (SELECT id FROM conocimiento) AND c.estado_editorial <> 'PUBLICADO'
UNION ALL
SELECT 'juego', j.codigo, j.estado_editorial FROM juegos_observacion j
  WHERE j.entidad_id IN (SELECT id FROM estructurales) AND j.estado_editorial <> 'PUBLICADO'
UNION ALL
SELECT 'audio', a.codigo, a.estado_editorial FROM audios a JOIN contenidos c ON c.id = a.contenido_id
  WHERE (c.entidad_id IN (SELECT id FROM estructurales) OR (c.tipo = 'SABER_MAS' AND c.entidad_id IN (SELECT id FROM conocimiento)))
    AND a.estado_editorial <> 'PUBLICADO'
ORDER BY 1, 2;
