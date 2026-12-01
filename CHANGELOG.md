# Historial de versiones

## V5 — Plegado móvil bidireccional

- Sustituye page-flip por `@gullabs/flipbook-core` 3.2.2, con la corrección de portrait back-curl para retroceder plegando la hoja actual.
- Mantiene una página en móvil y precarga también la página anterior.

## V4 — Navegación con rueda

- La rueda y el trackpad avanzan/retroceden una página por gesto continuo.
- Con zoom activo, la rueda desplaza la página; Ctrl/Cmd + rueda conserva el zoom. Se desactiva con `wheelFlip: false`.

## V3 — Papel flexible

- Hojas con densidad flexible, portada no forzada, sombras reforzadas, inicio del giro desde esquinas y duración predeterminada de 900 ms.

## V2 — Catálogo mobile-first

- Visor estático de PDF con PDF.js, modo ligero, visor realista, controles, zoom y miniaturas.
- Renderizado progresivo y límites de caché para controlar el uso de memoria.

## V6 — Metadatos Open Graph en build

- Añade generación/normalización de imagen social de 1200×630 con hash de contenido.
- Inserta metadatos Open Graph, Twitter y canonical estáticos en el HTML de distribución.
- Configura caché de la imagen versionada y soporte de build con pnpm/Netlify.

## V7 — Imagen OG proporcionada

- El build valida y optimiza la única imagen colocada en `temp-og/` antes de compilar.
- Reemplaza `public/og-image.jpg` solo después de verificar JPEG sRGB, 1200×630 y peso objetivo menor a 200 KB.
- Usa modo manual y conserva la imagen fuente intacta.

## V8 — Lectura cómoda

- Amplía los objetivos táctiles de Anterior y Siguiente y mantiene sus etiquetas visibles.
- Expresa el progreso como número de página y conserva compacto el resto de las herramientas.
