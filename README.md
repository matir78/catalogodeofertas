# Catálogo Digital V2 — Mobile First

Visor estático para un único PDF con PDF.js y GulLabs Flipbook Core 3.2.2 (fork de StPageFlip). Sin backend, sin CDN externo en producción. El PDF de muestra se puede reemplazar por el catálogo real.

## Instalación (Node 22+)

```sh
npm install
npm run dev
npm run build
npm run preview
```

Netlify: conectar el repositorio (build `npm run build`, publish `dist`, Node 22), o subir `dist` con Netlify Drop. No subir solamente el código fuente a Drop.

## Actualización

Reemplazar `public/catalogo.pdf`, `public/logo.svg` y editar `public/config.json` según necesidad. Hacer un nuevo deploy; la URL no cambia. Usar el PDF con páginas de tamaño uniforme para mejor resultado. Se recomienda PDF optimizado con textos vectoriales y fotos comprimidas.

## Motor de revista

- El visor ligero presenta primero la página solicitada. El motor realista se importa después y usa HTML con imágenes locales WebP (o el formato que soporte el navegador para canvas.toBlob).
- Flipbook Core genera el plegado y las sombras. En móvil una página; escritorio doble cuando hay ancho suficiente. Las páginas alejadas conservan únicamente un placeholder; se revocan sus URL temporales y se procesa una imagen a la vez.
- `Revista` alterna el modo realista y ligero. Ahorro de datos y movimiento reducido prefieren el modo ligero. El zoom usa temporalmente el visor ligero, y al salir del zoom se intenta restaurar la revista.
- La caché de canvas del visor ligero tiene 5 entradas; las miniaturas se procesan al entrar en pantalla. El motor realista conserva la página actual, la siguiente del pliego en escritorio y hasta dos páginas por lado por defecto.
- Los límites son objetivos de renderizado, no garantías de RAM o FPS; PDF.js y el navegador tienen memoria propia.

## Configuración

`realisticFlip`: habilita modo revista inicialmente; `flipDuration`: 300–1000 ms; `preloadPages`: 1–3 páginas por lado; `maxRenderPixels`: límite por imagen; `maxZoom`: ampliación máxima; `desktopSpread`: doble página; `pdf`, `logo`, `title`, `subtitle`, `accent`, `showDownload`, `showShare`: marca y controles.

## Verificación pendiente en navegador

El entorno de generación no permite descargar npm. Se comprobó sintaxis JS, JSON y ZIP; no se ejecutó el build ni se probaron gestos en iOS/Android. Tras instalar: probar primera/última página, esquinas, swipe, zoom, cambio de modo, rotación, miniaturas, enlace #p=3, descarga, pantalla completa y PDF de muchas páginas. Si el efecto realista falla, usar Revista para volver al modo ligero o configurar `realisticFlip:false`.

## V3 — papel flexible
Todas las hojas usan densidad soft y showCover=false. En escritorio se muestran pares desde la página 1. Sombras más intensas, giro desde esquina superior y duración 900 ms. Probar arrastrando una esquina superior o inferior lentamente. Si el modo revista falla, el visor conserva el modo ligero. El ahorro de datos no desactiva automáticamente el modo revista; la preferencia de movimiento reducido sí. No se verificó en navegador.

## V4 — Rueda del mouse

Desplazar hacia abajo avanza y hacia arriba retrocede. Funciona también con trackpad. Se limita a un giro por gesto continuo para evitar saltos por inercia. Con zoom activo, la rueda desplaza la página. Ctrl/Cmd + rueda conserva el comportamiento de zoom anterior. Desactivar con `"wheelFlip": false` en `public/config.json`. Probar ambos modos, los extremos del catálogo y el zoom.

## V5 — Plegado móvil bidireccional

Se reemplaza page-flip por @gullabs/flipbook-core 3.2.2, cuya corrección de portrait back-curl permite plegar la hoja actual al retroceder. Se conserva una página en móvil. Se precarga también la página anterior al iniciar. Se actualizan las opciones y eventos según MIGRATION.md del motor.

Pruebas pendientes en navegador: swipe en ambas direcciones, arrastre de esquinas, botones, rueda, zoom, orientación y salto de página. No se pudo instalar npm en el entorno de generación.

Licencia del motor: MPL-2.0, fuente sin modificaciones disponible en https://github.com/gul-labs/flipbook (versión 3.2.2). Aviso público en /third-party-notices.txt.
