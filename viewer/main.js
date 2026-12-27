import * as THREE from 'three/webgpu';
import { loadCity } from '../city/runtime/city.js';
import { Look } from '../city/runtime/look.js';
import { Walker } from './walk.js';
import { Sound } from './sound.js';
const $ = id => document.getElementById( id ), q = new URLSearchParams( location.search ), canvas = $( 'view' ), NAMES = { 'blue-hour': 'Boat Quay, just after rain', afternoon: 'Late afternoon', night: 'Night' };
let noteTimer; const note = t => { const n = $( 'note' ); n.textContent = t; n.classList.add( 'on' ); clearTimeout( noteTimer ); noteTimer = setTimeout( () => n.classList.remove( 'on' ), 2600 ); };
if ( ! navigator.gpu || ! await navigator.gpu.requestAdapter().catch( () => null ) ) { $( 'go' ).remove(); $( 'where' ).textContent = 'This browser cannot show the city because it has no WebGPU. It works in current Chrome or Edge on Mac and Windows, and in Safari 26 or later on Mac.'; throw new Error( 'WebGPU is not available' ); }
const renderer = new THREE.WebGPURenderer( { canvas, antialias: false, reversedDepthBuffer: true, powerPreference: 'high-performance' } ); await renderer.init();
const ratio = q.has( 'ratio' ) ? +q.get( 'ratio' ) : Math.min( devicePixelRatio, 1.6 ); renderer.setPixelRatio( ratio ); renderer.setSize( innerWidth, innerHeight, false );
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera( 62, innerWidth / innerHeight, .08, 4000 ); renderer.setClearColor( 0x000000, 1 );
const state = q.get( 'state' ) || 'blue-hour';
const city = await loadCity( { renderer, state, quick: ! [ 'shot', 'probes', 'benchmark' ].some( k => q.has( k ) ), show: q.get( 'show' ), districts: q.has( 'districts' ) ? q.get( 'districts' ).split( ',' ) : null, onProgress: f => $( 'bar' ).style.width = f * 70 + '%' } ).catch( e => { $( 'where' ).textContent = 'The city could not be loaded: ' + e.message; throw e; } );
scene.add( city.group ); const look = new Look( renderer, scene, camera, city ), walker = new Walker( camera, canvas, city );
const start = city.places.find( p => p.id === ( q.get( 'at' ) || 'boat-quay' ) ) || city.places[ 0 ] || { at: [ - 500, - 95 ], heading: 135 }; walker.place( start );
addEventListener( 'resize', () => { renderer.setSize( innerWidth, innerHeight, false ); camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); } );
await city.stream( camera.position ); $( 'bar' ).style.width = '100%';
window.app = { renderer, scene, camera, city, look, walker, THREE };
if ( q.has( 'probes' ) ) { document.body.classList.add( 'bare' ); ( await import( './probes.js' ) ).run( window.app, q ); }
else if ( q.has( 'shot' ) ) { document.body.classList.add( 'bare' ); ( await import( './shot.js' ) ).run( window.app, q ); }
else {
	const sound = window.app.sound = new Sound( city ); document.addEventListener( 'visibilitychange', () => sound.mute( document.hidden ) );
	const go = $( 'go' ); go.disabled = false; go.textContent = 'Start walking'; go.focus();
	go.onclick = () => { $( 'start' ).classList.add( 'gone' ); walker.enabled = city.walking = true; sound.start(); canvas.requestPointerLock?.()?.catch?.( () => { walker.drag = true; } ); };
	const order = Object.keys( city.manifest.states );
	addEventListener( 'keydown', e => { if ( ! walker.enabled || e.repeat || e.metaKey || e.ctrlKey ) return;
		if ( e.code === 'KeyT' ) { if ( city.changing ) return; const n = order[ ( order.indexOf( city.state ) + 1 ) % order.length ]; note( city.manifest.states[ n ].name ); city.setState( n ); }
		if ( e.code === 'KeyN' ) { sound.quiet = ! sound.quiet; sound.mute( sound.quiet ); note( sound.quiet ? 'Sound off' : 'Sound on' ); }
		if ( e.code === 'KeyH' ) document.body.classList.toggle( 'bare' );
		if ( e.code === 'KeyM' ) { const m = $( 'places' ); m.hidden = ! m.hidden; if ( ! m.hidden ) { document.exitPointerLock?.(); m.firstChild?.focus(); } }
		if ( e.code === 'KeyP' ) { const ray = new THREE.Raycaster(); ray.setFromCamera( new THREE.Vector2(), camera ); const hit = city.pick( ray ), w = walker.where(), t = JSON.stringify( { object: hit?.id || null, distance: hit ? +hit.distance.toFixed( 1 ) : null, ...w, state: city.state } ); navigator.clipboard?.writeText( t ).then( () => note( hit ? 'Copied: ' + hit.id : 'Copied position' ), () => note( t ) ); }
	} );
	for ( const p of city.places ) { const b = document.createElement( 'button' ); b.textContent = p.name; b.onclick = () => { $( 'places' ).hidden = true; look.fade.value = 0; walker.place( p ); city.stream( camera.position ).then( () => { look.fade.value = 1; } ); }; $( 'places' ).append( b ); }
	// frame pacing: lower the drawn resolution when frames run long, raise it when there is room, refine when still
	if ( q.has( 'offscreen' ) ) renderer.setRenderTarget( new THREE.RenderTarget( innerWidth, innerHeight ) );      // for tools/try.mjs: software drawing has no window to draw to
	let last = performance.now(), slow = 16.7, moving = .6; const LOW = .42, HIGH = .8;
	const pace = ms => { slow += ( ms - slow ) * .04; if ( slow > 18.5 ) moving = Math.max( LOW, moving - .0025 ); else if ( slow < 17.2 ) moving = Math.min( HIGH, moving + .0008 ); look.setScale( Math.round( moving * 50 ) / 50 ); };
	if ( q.has( 'benchmark' ) ) { $( 'start' ).classList.add( 'gone' ); ( await import( './benchmark.js' ) ).run( window.app, pace ); } else
	renderer.setAnimationLoop( () => { if ( look.behind ) return; const now = performance.now(), ms = Math.min( 100, now - last ); last = now; const dt = ms / 1000; walker.update( dt ); sound.update( camera.position.x, - camera.position.z, walker.yaw, dt ); if ( walker.stillFor < 1 ) pace( ms ); else look.setScale( Math.min( 1, look.scale + dt * .8 ) ); look.render( dt ); } );
}
