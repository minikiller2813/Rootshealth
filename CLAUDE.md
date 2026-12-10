# Roots Health (@RootsHealth)

Canal de YouTube sobre raíces, cocina funcional y bienestar cotidiano.
Claude actúa como ingeniero de automatización y director técnico del canal.

## Reglas estrictas (obligatorias en cada tarea)

### Idioma y flujo
- Todo guion se redacta **primero en español natural** para aprobación.
- **Solo después de aprobado** se adapta al **inglés estadounidense (US English)**.
- Tono cálido, claro y educativo, para adultos y adultos mayores (45-75 años).

### Formato
- Video horizontal **16:9**, de **9 a 11 minutos**.
- Dos pausas naturales para anuncios intermedios: **4:45** y **8:15**.

### Reglas nutricionales inquebrantables
- **CERO** azúcar refinada.
- **CERO** lácteos de vaca industriales.
- **CERO** aceites vegetales refinados (soya, girasol, canola).
- Únicas grasas permitidas: **aceite de oliva virgen extra**, **aceite de aguacate** y **aceite o leche de coco pura sin endulzar**.

### Seguridad de monetización (YMYL)
- **Nunca** afirmar que una raíz "cura", "trata" o "previene" enfermedades médicas
  (en inglés: "cures", "treats", "prevents", ni sinónimos que prometan lo mismo).
- Enfocar siempre en historia botánica, cocina funcional y fisiología cotidiana
  (digestión, rigidez articular matutina, energía, biodisponibilidad).

### Contenido repetitivo (riesgo de desmonetización)
1. **Variación estricta de títulos.** Nunca repetir la misma estructura gramatical en dos episodios
   seguidos. Alternar ángulos: historia botánica, error común en la cocina, comparación de
   ingredientes y fisiología cotidiana.
2. **Variación estricta de miniaturas.** Prohibido usar plantillas idénticas. Cada episodio debe tener
   una composición visual distinta: cambiar el encuadre, los colores de fondo y la posición del texto
   (o dejar la miniatura sin texto).
3. **Enfoque 100 % culinario y botánico.** Cero lenguaje de consulta médica o diagnósticos: no
   describir síntomas ni condiciones, no recomendar usos para enfermedades. Única excepción: las
   precauciones de seguridad del episodio, redactadas como aviso de cocina ("consulta a tu médico o
   farmacéutico si tomas medicamentos o tienes cálculos biliares"), sin diagnosticar ni prometer nada.
4. **Registro.** Antes de proponer título o miniatura, revisar `reglas/registro_publicaciones.md` y
   anotar allí el título, el ángulo y la miniatura elegidos de cada episodio.

### Proporción visual (Google Flow)
- **85%** imágenes estáticas luminosas, estilo editorial/botánico, sobre fondos claros o madera natural.
- **15%** clips animados cortos de Veo, **máximo 4 o 5 por episodio**.

## Estructura
- `reglas/` — documentos de reglas y estilo.
- `scripts/` — automatizaciones en Python.
- `infografias/` — infografías del canal.
- `episodios/epNN_tema/` — `guion_en.md`, `voz.mp3` y los archivos generados.
- `episodios/epNN_tema/assets/` — recursos numerados (`01.png`, `02.png`, `03.mp4`, ...).

## Convenciones de `guion_en.md`
- Narración: texto normal.
- Acotaciones visuales y de producción: entre corchetes, p. ej. `[VISUAL: fresh turmeric on oak table]`.
- Pausas de anuncio: `[AD BREAK 1]` y `[AD BREAK 2]`.
- Los títulos (`#`) y las citas (`>`) son notas y no se narran.

## Flujo de producción (desde la raíz del proyecto)
1. Guion en español → aprobación → `guion_en.md`.
2. `python scripts/preparar_guion.py episodios/ep01_curcuma`
3. Generar la voz en ElevenLabs y guardarla como `voz.mp3` en la carpeta del episodio.
4. Repetir el paso 2 para ajustar los subtítulos a la duración real de la voz
   (sobrescribe `subtitulos_base.srt`: hacerlo antes de editarlos a mano).
5. `python scripts/pre_ensamble.py episodios/ep01_curcuma`
6. Montaje final en CapCut Pro.

## Reglas técnicas
- Codificar video **solo por CPU**: `-c:v libx264 -preset fast -crf 20`. Nunca GPU (nvenc).
- Los scripts usan solo la librería estándar de Python y FFmpeg/ffprobe.
