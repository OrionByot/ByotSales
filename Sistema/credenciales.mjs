// Only explicit credential rejections from the authorized sign-in page.
export function classifyCredentialError(message){
  const s=String(message||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/\s+/g,' ').trim();
  if(!s||/captcha|verificaci|verification|two.factor|2fa|otp|bloquead|locked|suspend|disabled|intentos|attempts|temporal|try again later/.test(s))return null;
  const rejected=/incorrect|invalid|no valid|no coincide|not match|no registrado|not registered|no existe|not found|unknown|desconocid|unrecognized|vencid|caducad|expired/;
  const user=/(?:usuario|correo|email|username|\buser\b)/;
  const secret=/(?:contrasena|clave|password)/;
  if(/credenciales (?:invalidas|incorrectas)|invalid credentials/.test(s)||(user.test(s)&&secret.test(s)&&rejected.test(s)))return 'credentials';
  if(/(?:contrasena|clave|password)(?: ingresada| introducida| actual| proporcionada| es| esta){0,3}\s+(?:incorrecta|incorrecto|invalida|invalido|caducada|vencida|incorrect|invalid|expired)|(?:incorrect|invalid|expired)\s+password/.test(s))return 'password';
  if(/(?:correo|usuario|email|username|user)(?: ingresado| introducido| proporcionado| es){0,3}\s+(?:no (?:existe|registrado|encontrado|valido|es valido)|desconocido|unknown|not found|does not exist|not registered|incorrecto|invalido)|(?:unknown|unrecognized|invalid)\s+(?:username|email|user)\b/.test(s))return 'email';
  return null;
}
export class CredentialRejected extends Error{
  constructor(kind){super('Oechsle rechazó el acceso. Actualiza las credenciales necesarias.');this.name='CredentialRejected';this.kind=kind;}
}
export function isCredentialRejected(error){return error instanceof CredentialRejected;}
export function credentialEvent(error){
  return isCredentialRejected(error)?{acceso_error:error.kind,fin:true}:null;
}
