import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {createRequire} from 'node:module';
const base=path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const require=createRequire(path.join(base,'runtime','node','node_modules','runtime.cjs'));
let Resvg;
try { ({Resvg}=require('@resvg/resvg-js')); }
catch { ({Resvg}=createRequire(import.meta.url)('@resvg/resvg-js')); }
const [source,target]=process.argv.slice(2);
const renderer=new Resvg(fs.readFileSync(source),{fitTo:{mode:'width',value:160},font:{loadSystemFonts:false}});
const image=renderer.render();
if(image.width>2048||image.height>2048)throw Error('Logo demasiado grande');
fs.writeFileSync(target,image.asPng());
