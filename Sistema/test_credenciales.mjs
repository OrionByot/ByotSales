import assert from 'node:assert/strict';
import {classifyCredentialError as classify,CredentialRejected,credentialEvent} from './credenciales.mjs';
for(const [text,expected] of [
 ['Contraseña incorrecta','password'],['La contraseña ingresada es incorrecta.','password'],['Password expired','password'],
 ['Usuario no existe','email'],['Correo no registrado','email'],['Unknown username','email'],
 ['Invalid username or password.','credentials'],['Usuario o contraseña incorrectos','credentials'],
 ['Credenciales inválidas','credentials'],['Ingrese su usuario y contraseña',null],
 ['Se perdió conexión con el servidor',null],['Cuenta bloqueada por intentos de contraseña incorrecta',null],
 ['Verificación adicional requerida',null],['CAPTCHA',null],['Authentication failed',null],
 ['Contraseña temporal',null],
])assert.equal(classify(text),expected,text);
assert.deepEqual(credentialEvent(new CredentialRejected('password')),{acceso_error:'password',fin:true});
assert.equal(credentialEvent(new Error('Timeout')),null);
console.log('17 checks passed');
