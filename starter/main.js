// The smallest useful project: one district, one lighting state, a slow camera and one thing of your own in the scene.
// Run it with:  npm run starter
import * as THREE from 'three/webgpu';
import { loadCity } from '../city/runtime/city.js';
import { Look } from '../city/runtime/look.js';

const canvas = document.getElementById( 'view' );
const renderer = new THREE.WebGPURenderer( { canvas, antialias: false, reversedDepthBuffer: true } );
await renderer.init();
renderer.setPixelRatio( Math.min( devicePixelRatio, 1.5 ) ); renderer.setSize( innerWidth, innerHeight, false );
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera( 55, innerWidth / innerHeight, .1, 4000 );

// the city: which districts, which light
const city = await loadCity( { renderer, districts: [ 'boat-quay', 'water', 'surroundings' ], state: 'blue-hour' } );
scene.add( city.group );
const look = new Look( renderer, scene, camera, city ); // haze, bloom, exposure and film look

// something of your own, standing on the real ground at a named place
const [ x, y ] = city.places.find( p => p.id === 'boat-quay' ).at, ground = city.groundHeight( x, y );
const ball = new THREE.Mesh( new THREE.SphereGeometry( .5, 48, 24 ), city.material( { color: 0xffb24d, roughness: .35 } ) ); // takes the light of the city
ball.position.set( x, ground + 1.2, - y ); scene.add( ball ); // x = east, y = up, z = minus north

// also there for you: city.colliders (shapes to bump into), city.walkable (where people can go), city.setState( 'night' )
let t = 0;
const frame = dt => {
	t += dt; ball.position.y = ground + 1.2 + Math.sin( t * 2 ) * .1;
	camera.position.set( x + Math.sin( t * .05 ) * 7, ground + 2, - y + Math.cos( t * .05 ) * 7 ); camera.lookAt( ball.position );
	look.render( dt ); // draws the scene and loads or drops areas around the camera
};
camera.position.set( x, ground + 2, - y + 7 ); await city.stream( camera.position );
addEventListener( 'resize', () => { renderer.setSize( innerWidth, innerHeight, false ); camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); } );
window.app = { renderer, scene, camera, city, look, frame };
renderer.setAnimationLoop( () => frame( 1 / 60 ) );
