import {defineConfig} from 'vite';
import {cpSync, existsSync} from 'node:fs';
import {resolve} from 'node:path';
export default defineConfig({plugins:[{name:'pdf-support-assets',configureServer(server){server.middlewares.use('/pdf-assets',(req,res,next)=>{const u=(req.url||'').split('?')[0]; if(!/^\/(cmaps|standard_fonts)\/[\w.-]+$/.test(u)) return next(); const p=resolve('node_modules/pdfjs-dist',u.slice(1)); if(!existsSync(p)) return next(); res.setHeader('Content-Type','application/octet-stream'); import('node:fs').then(fs=>fs.createReadStream(p).pipe(res));});},closeBundle(){for(const folder of ['cmaps','standard_fonts']) cpSync(resolve('node_modules/pdfjs-dist',folder),resolve('dist/pdf-assets',folder),{recursive:true});}}]});
