// Takes a picture of the city.
//   npm run world:look -- --at merlion-front --state blue-hour
// --show light | reflections | colour   draws only that part, to find where a fault comes from
// --at all (every fixed viewpoint, one file each) or several ids with commas between them
// --at place or viewpoint id   --eye x,y,z --look x,y,z   --object id   --state name   --out file.png   --size 1280x720
// --frames 24 (more = cleaner)   --scale 1   --fov 62   --before (also draws the last commit and puts both side by side)
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { resolve, dirname } from 'node:path';
import { open, readArgs, root } from './browser.mjs';
const args = readArgs(), [ W, H ] = ( args.size || '1280x720' ).split( 'x' ).map( Number ), state = args.state || 'blue-hour', name = `${args.at || ( args.object || 'view' ).replaceAll( '/', '.' )}.${state}.png`, out = ! args.out ? `${root}/city/build/looks/${name}` : /\.png$/.test( args.out ) ? resolve( args.out ) : resolve( args.out, name ), t0 = Date.now();      // --out takes a folder or a .png
// --views "deck:-222,-40,6.4:-222,60,6:62; quay:-480,-60,4:-500,40,8"   several free views in one go (name:eye:look:lens)
const free = args.views && args.views.split( ';' ).filter( v => v.trim() ).map( v => v.trim().split( ':' ) ).map( ( [ id, e, l, fov ] ) => ( { id, eye: e.split( ',' ).map( Number ), look: l.split( ',' ).map( Number ), fov: + fov || 62 } ) ); if ( free ) args.at = free.map( v => v.id ).join( ',' ) + ',';
const cmp = args.before && await import( './before.mjs' ), was = out.replace( /\.png$/, '.was.png' ); if ( cmp ) cmp.oldPicture( process.argv.slice( 2 ), was );
const b = await open( { width: W, height: H, verbose: args.verbose } ), u = new URLSearchParams( { shot: 1, state, ratio: 1 } ); for ( const k of [ 'at', 'object', 'frames', 'scale', 'eye', 'look', 'fov', 'districts', 'grain', 'show' ] ) if ( args[ k ] ) u.set( k, args[ k ] );
await b.page.addInitScript( v => window.viewpoints = v, args.views ? free : JSON.parse( readFileSync( root + '/city/world/viewpoints.json', 'utf8' ) ).viewpoints );
let ok = true; await b.page.goto( `http://localhost:${b.port}/?${u}` ); await b.ready( +( args.timeout || ( String( args.at || '' ) === 'all' ? 5400 : 550 ) ) ).catch( e => { ok = false; console.error( 'No picture:', e.message.split( '\n' )[ 0 ] ); } );
process.on( 'exit', () => { if ( b.errors.length ) console.error( `Careful: the page reported ${b.errors.length} error(s), so the picture may be wrong. The first one:\n  ${b.errors[ 0 ].slice( 0, 300 )}` ); } );
const many = String( args.at || '' ) === 'all' || String( args.at || '' ).includes( ',' ), save = ( f, url ) => { mkdirSync( dirname( f ), { recursive: true } ); writeFileSync( f, Buffer.from( url.split( ',' )[ 1 ], 'base64' ) ); };
if ( many ) { const dir = args.out ? resolve( args.out ) : `${root}/city/build/looks`; for ( const [ id, url ] of Object.entries( await b.page.evaluate( () => window.pictures || {} ).catch( () => ( {} ) ) ) ) { save( `${dir}/${id}.${state}.png`, url ); console.log( `${dir}/${id}.${state}.png` ); } await b.close(); process.exit( ok ? 0 : 1 ); }
if ( ok ) { mkdirSync( dirname( out ), { recursive: true } ); writeFileSync( out, Buffer.from( ( await b.page.evaluate( () => window.picture ) ).split( ',' )[ 1 ], 'base64' ) ); console.log( out, `${( ( Date.now() - t0 ) / 1000 ).toFixed( 0 )}s` ); }
await b.close(); if ( ok && cmp ) { const both = out.replace( /\.png$/, '.compare.png' ); await cmp.sideBySide( was, out, both, W, H ); console.log( both, 'last commit on the left, now on the right' ); }
process.exit( ok ? 0 : 1 );
