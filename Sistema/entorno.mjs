import path from 'node:path';
import fs from 'node:fs';
import {fileURLToPath} from 'node:url';
import {createRequire} from 'node:module';
const root=path.dirname(path.dirname(fileURLToPath(import.meta.url)));
export function browserRuntime(){
  const local=path.join(root,'runtime','node','node_modules','playwright-core','package.json');
  if(fs.existsSync(local))return createRequire(path.join(root,'runtime','node','node_modules','runtime.cjs'))('playwright-core');
  return createRequire(import.meta.url)('playwright-core');
}
export function browserExecutable(){
  const bases=[process.env.PROGRAMFILES,process.env['PROGRAMFILES(X86)'],process.env.LOCALAPPDATA].filter(Boolean);
  const candidates=[path.join(root,'runtime','browser','chrome.exe')];
  for(const base of bases)for(const suffix of ['BraveSoftware/Brave-Browser/Application/brave.exe','Microsoft/Edge/Application/msedge.exe','Google/Chrome/Application/chrome.exe'])candidates.push(path.join(base,suffix));
  const found=candidates.find(file=>fs.existsSync(file));
  if(!found)throw Error('Esta PC necesita Microsoft Edge, Google Chrome o Brave instalado.');
  return found;
}
