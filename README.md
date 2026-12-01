# Catálogo Digital

Visor de catálogo PDF mobile-first creado con Vite, PDF.js y GulLabs Flipbook Core 3.2.2. El catálogo se compila como sitio estático; la generación de la imagen promocional y los metadatos sociales ocurre durante el build, sin procesamiento Open Graph en el navegador.

## Requisitos y desarrollo local

- Node.js 22.18 o superior y pnpm.
- Python 3 con Pillow 11.3.0 y PyMuPDF 1.26.3 para el paso Open Graph.

```sh
pnpm install --frozen-lockfile
python -m pip install -r requirements.txt
pnpm dev
pnpm build
pnpm preview
```

En entornos donde el ejecutable se llame `python3`, se puede usar `python3 -m pip ...`; Netlify instala las herramientas Python al iniciar cada build. El resultado estático queda en `dist/`.

## Configuración social

Editar `social` en `public/config.json`. Se conservan las demás opciones del visor. Los campos principales son:

| Campo | Uso |
| --- | --- |
| `enabled` | Activa o desactiva las etiquetas sociales. |
| `siteUrl` | URL HTTPS estable del sitio, sin barra final. Tiene prioridad sobre las variables de Netlify. En local puede quedar vacío. |
| `mode` | `auto`, `manual` o `generated`. |
| `image` | Ruta dentro de `public/` de la imagen manual/personalizada. Por defecto `/og-image.jpg`. |
| `cover` | Portada alternativa dentro de `public/` (imagen o PDF). Si está vacío se renderiza la primera página del PDF configurado en `pdf`. |
| `title`, `description`, `siteName`, `locale`, `imageAlt` | Textos y localización de Open Graph/Twitter. |
| `headline`, `tagline`, `cta` | Textos que aparecen en la imagen generada. |
| `backgroundColor`, `accentColor` | Colores hexadecimales del diseño. |
| `logos` | Lista de rutas de imagen PNG/JPEG/WebP dentro de `public/`; también admite `{ "src": "/comercio.png", "alt": "Comercio" }`. Los logos se presentan en una fila con escala equivalente y proporciones preservadas. |

### Modalidades

- **`auto`**: usa la imagen de `image` si existe y puede leerse; si no, genera una composición con la portada y los textos configurados.
- **`manual`**: usa exclusivamente la imagen personalizada. Antes de cada build, `scripts/optimize-og.py` toma la única imagen PNG/JPEG/WebP de `temp-og/`, la valida y reemplaza `public/og-image.jpg` de forma atómica. Si falta o hay más de una candidata, el build falla antes de tocar la imagen pública.
- **`generated`**: genera siempre la composición con la portada del catálogo o la alternativa de `cover`. Si falla, intenta usar la imagen de `image` como respaldo y lo informa.

En todos los casos se normaliza a JPEG sRGB, sin transparencia, 1200×630 px. El proceso intenta mantener el peso por debajo de 200 KB. El nombre de salida contiene un hash determinista del contenido, por ejemplo `og-image-a83b29f1.jpg`.

### Imagen manual, portada y logos

Guardar tu imagen fuente en `temp-og/`. La carpeta debe contener exactamente una imagen PNG/JPEG/WebP. El script mantiene la fuente intacta y regenera `public/og-image.jpg` en cada build, en JPEG sRGB, 1200×630 y hasta 200 KB. Si la validación o compresión falla, la versión pública anterior se conserva y el build no continúa.

La configuración habitual queda así:

```json
"mode": "manual",
"image": "/og-image.jpg",
"cover": "/portada-alternativa.png",
"logos": ["/comercio-a.png", { "src": "/comercio-b.png", "alt": "Comercio B" }]
```

Para que Netlify pueda procesar la imagen, incluye también el archivo fuente de `temp-og/` en el repositorio. La imagen fuente no se modifica; solo se reemplaza `public/og-image.jpg` después de verificar que la optimización terminó correctamente.

## URLs y metadatos

La URL pública se resuelve desde `social.siteUrl`, `URL` de Netlify o `DEPLOY_PRIME_URL`, en ese orden. Se aceptan URLs HTTPS públicas; no se publican localhost ni dominios de ejemplo. Si no hay un dominio válido, el build advierte y omite canonical y URLs de imagen en vez de inventarlas. Configurar `siteUrl` para builds fuera de Netlify.

El paso de build reemplaza las etiquetas sociales existentes en `index.html` y escribe una única copia estática en `dist/index.html`, incluyendo Open Graph, Twitter Card, description y canonical. La imagen con hash obtiene una política `immutable`; HTML y configuración requieren revalidación.

WhatsApp y Facebook mantienen cachés independientes. Cambiar el hash actualiza la URL de imagen publicada, pero no garantiza que las vistas previas antiguas se actualicen de inmediato. Para Facebook, inspeccionar la URL en [Sharing Debugger](https://developers.facebook.com/tools/debug/) y solicitar una nueva extracción. WhatsApp puede tardar más y no ofrece un mecanismo universal de purga.

## Despliegue en Netlify

Conectar el repositorio. `netlify.toml` instala Pillow/PyMuPDF y ejecuta `pnpm run build`, que primero optimiza la imagen de `temp-og/`, después compila Vite e inyecta los metadatos. Netlify publica `dist` y fija Node 22.18.0. Incluye la imagen fuente en el repositorio para que el optimizador la encuentre en cada deploy. Netlify proporciona `URL` y `DEPLOY_PRIME_URL`; para dominios de producción personalizados, es preferible fijar `social.siteUrl` al dominio canónico.

## Actualizar el catálogo

Reemplazar `public/catalogo.pdf`, ajustar `public/config.json` y hacer un nuevo despliegue. En modalidad `generated`, el cambio del PDF modifica los bytes de imagen y por ello su nombre con hash. La URL canónica del catálogo permanece estable y no se cambian códigos QR existentes. Usar páginas de tamaño uniforme y un PDF optimizado para web.

## Diagnóstico

- **Build Python no disponible**: instalar Python 3 y ejecutar `python -m pip install -r requirements.txt`.
- **No se genera la portada**: verificar la ruta y permisos de lectura de `public/catalogo.pdf` o `social.cover`; consultar las advertencias `[open-graph]` del log.
- **Imagen fuente no encontrada o ambigua**: dejar exactamente un PNG/JPEG/WebP en `temp-og/` y comprobar que se incluya en el checkout del deploy.
- **Optimización fallida**: el optimizador conserva `public/og-image.jpg` y detiene el build; revisar el formato y el log `[og-optimizer]`.
- **No aparece una URL social/canonical**: configurar una URL HTTPS pública en `social.siteUrl` o comprobar las variables de Netlify.
- **Vista previa antigua**: comprobar el HTML desplegado y el nombre `og-image-<hash>.jpg`; luego solicitar recaptura mediante Facebook Sharing Debugger. Las plataformas mantienen cachés separadas.
- **Imagen supera 200 KB**: el build reduce progresivamente la calidad JPEG y avisa si aun así excede el objetivo.

## Controles del visor

`public/config.json` conserva las opciones del catálogo: `pdf`, `logo`, `title`, `subtitle`, `accent`, `showDownload`, `showShare`, `desktopSpread`, `realisticFlip`, `flipDuration`, `preloadPages`, `maxRenderPixels`, `maxZoom` y `wheelFlip`. El detalle del comportamiento vigente está en `CHANGELOG.md`.

## Lectura cómoda

Los controles principales **Anterior** y **Siguiente** tienen objetivos táctiles amplios y etiquetas visibles. El contador expresa el progreso como “Página X de Y”; el resto de las herramientas conserva su presentación compacta para dejar más espacio al catálogo.
