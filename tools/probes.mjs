// Captures reflection probes for one lighting state: node tools/probes.mjs --state blue-hour [--district boat-quay] [--near x,y,radius]
// Needs baked light. Afterwards run `npm run world:build -- --no-light` (world:build --final does both).
import { spawnSync } from 'node:child_process';
import { mkdirSync, writeFileSync, readFileSync } from 'node:fs';
import { open, readArgs, root } from './browser.mjs';
const args = readArgs(), state = args.state || 'blue-hour', py = root + '/.venv/bin/python', dir = `${root}/city/build/cache/probes/${state}`; mkdirSync( dir, { recursive: true } );
const place = spawnSync( py, [ root + '/tools/py/probes.py', 'place', state, args.district || '', args.near || '' ], { stdio: [ 'ignore', 'pipe', 'inherit' ] } ); if ( place.status ) process.exit( 1 ); const todo = JSON.parse( readFileSync( dir + '/todo.json', 'utf8' ) );
console.log( `${todo.length} probes to capture` );
if ( todo.length ) { const b = await open( { width: 256, height: 256 } ); await b.page.exposeFunction( 'probeList', () => JSON.stringify( todo ) ); await b.page.exposeFunction( 'probeDone', ( i, data, meta ) => { writeFileSync( `${dir}/${todo[ i ].key}.bin`, Buffer.from( data, 'base64' ) ); writeFileSync( `${dir}/${todo[ i ].key}.json`, meta ); } ); await b.page.goto( `http://localhost:${b.port}/?probes=1&ratio=1&state=${state}` ); let ok = true; await b.ready( +( args.timeout || 14400 ) ).catch( e => { ok = false; console.error( e.message.split( '\n' )[ 0 ] ); } ); await b.close(); if ( ! ok ) process.exit( 1 ); }
process.exit( spawnSync( py, [ root + '/tools/py/probes.py', 'filter', state ], { stdio: 'inherit' } ).status );
