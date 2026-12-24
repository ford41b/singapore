// Walks through the viewer the way a person would and reports what does not work: start, walk, places, lighting, hide, copy.
//   npm run world:try            (add --districts boat-quay,water for a quicker run, --out folder to keep pictures)
import { writeFileSync, mkdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { open, readArgs } from './browser.mjs';
const args = readArgs(), b = await open( { width: 480, height: 270, verbose: args.verbose } ), p = b.page; let bad = 0;
const say = ( ok, what, more = '' ) => { if ( ! ok ) bad ++; console.log( ( ok ? 'works   ' : 'BROKEN  ' ) + what + ( more ? '  ' + more : '' ) ); }, wait = ( f, a, s = 240 ) => p.waitForFunction( f, a, { timeout: s * 1000, polling: 400 } ).then( () => true, () => false );
const at = () => p.evaluate( () => app.walker.where() ), key = async ( k, frames ) => { await p.keyboard.down( k ); const n = await p.evaluate( () => app.look.frame.value ); await wait( ( [ n, f ] ) => app.look.frame.value >= n + f, [ n, frames ] ); await p.keyboard.up( k ); };
await p.context().grantPermissions( [ 'clipboard-read', 'clipboard-write' ] ).catch( () => {} );
await p.goto( `http://localhost:${b.port}/?ratio=1&offscreen=1${args.districts ? '&districts=' + args.districts : ''}${args.at ? '&at=' + args.at : ''}` );
say( await wait( () => window.app && ! document.getElementById( 'go' )?.disabled, null, 400 ), 'the city loads' );
await p.click( '#go' ); say( await wait( () => app.walker.enabled && document.getElementById( 'start' ).classList.contains( 'gone' ) ), 'start button' );
say( await wait( () => app.look.frame.value > 3 ), 'pictures are drawn' );
const a = await at(); await key( 'KeyW', 12 ); const c = await at(), d = Math.hypot( c.at[ 0 ] - a.at[ 0 ], c.at[ 1 ] - a.at[ 1 ] ); say( d > .3, 'walking with W', d.toFixed( 2 ) + ' m' );
await p.keyboard.down( 'ShiftLeft' ); await key( 'KeyD', 8 ); await p.keyboard.up( 'ShiftLeft' ); const e = await at(); say( Math.hypot( e.at[ 0 ] - c.at[ 0 ], e.at[ 1 ] - c.at[ 1 ] ) > .3, 'sideways with Shift and D' );
await p.keyboard.press( 'KeyP' ); await p.waitForTimeout( 800 ); const t = await p.evaluate( () => navigator.clipboard.readText().catch( () => document.getElementById( 'note' ).textContent ) ); say( /"object"/.test( t ), 'P copies the position', t.slice( 0, 160 ) );
await p.keyboard.press( 'KeyH' ); say( await p.evaluate( () => document.body.classList.contains( 'bare' ) ), 'H hides everything' ); await p.keyboard.press( 'KeyH' );
const s0 = await p.evaluate( () => app.city.state ), n = await p.evaluate( () => Object.keys( app.city.manifest.states ).length ); if ( n > 1 ) { await p.keyboard.press( 'KeyT' ); say( await wait( s => app.city.state !== s && ! app.city.changing, s0, 400 ), 'T changes the light', s0 + ' to ' + await p.evaluate( () => app.city.state ) ); }
await p.keyboard.press( 'KeyM' ); const places = await p.$$eval( '#places button', l => l.map( x => x.textContent ) ); say( places.length > 1, 'M lists the places', places.join( ', ' ) );
const before = await at(); await p.click( '#places button:last-child' ); say( await wait( q => { const w = app.walker.where(); return Math.hypot( w.at[ 0 ] - q[ 0 ], w.at[ 1 ] - q[ 1 ] ) > 5 && app.look.fade.value === 1; }, before.at, 400 ), 'going to a place', places.at( - 1 ) );
const still = await p.evaluate( () => app.walker.stillFor ); say( await wait( () => app.walker.stillFor > 1 && app.look.scale > .95, null, 400 ), 'standing still sharpens the picture' );
if ( args.out ) { const f = resolve( args.out ); mkdirSync( f, { recursive: true } ); writeFileSync( f + '/page.png', await p.screenshot() ); }
say( ! b.errors.length, 'no errors in the browser', b.errors.slice( 0, 3 ).join( ' | ' ).slice( 0, 400 ) ); await b.close(); process.exit( bad ? 1 : 0 );
