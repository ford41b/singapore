// Blades of grass on every lawn close to the walker. Nothing is downloaded for it: tufts are strewn over the lawn's own
// triangles and borrow their baked light. A surface gets blades when surfaces.json gives it "blades" (height in metres).
import * as THREE from 'three/webgpu';
import { Fn, attribute, cameraPosition, clamp, cos, float, fract, luminance, mix, normalLocal, normalize, positionLocal, positionWorld, sin, smoothstep, varying, vec2, vec3 } from 'three/tsl';
import { finish, lightTextures } from './shading.js';
const CELL = .125, NEAR = 13, STEP = 2.5, MAX = 34000;
const hash = ( x, y, k ) => { const s = Math.sin( x * 127.1 + y * 311.7 + k * 74.7 ) * 43758.5453; return s - Math.floor( s ); };
function tuft() {
	const P = [], N = [], I = [];
	for ( let i = 0; i < 5; i ++ ) {
		const a = i * 1.2566 + ( i % 2 ) * .5, r = .012 + .034 * ( ( i * 37 % 10 ) / 10 ), lean = .35 + .5 * ( ( i * 53 % 10 ) / 10 ), h = .7 + .3 * ( ( i * 29 % 10 ) / 10 ), dx = Math.cos( a ), dz = Math.sin( a ), w = .0042, b = P.length / 3;
		for ( const [ t, s ] of [ [ 0, - 1 ], [ 0, 1 ], [ .55, - .85 ], [ .55, .85 ], [ 1, 0 ] ] ) { const out = r + lean * t * t * .055; P.push( dx * out - dz * w * s, h * t * ( 1 - .22 * lean * t ), dz * out + dx * w * s ); N.push( - dx * .45, 1, - dz * .45 ); }
		I.push( b, b + 1, b + 3, b, b + 3, b + 2, b + 2, b + 3, b + 4 );
	}
	return { P: new Float32Array( P ), N: new Float32Array( N ), I };
}
export class Grass {
	constructor( city ) {
		this.city = city; this.group = new THREE.Group(); this.group.name = 'grass'; this.lawns = new Map(); this.last = new THREE.Vector3( 1e9, 0, 0 ); this.heights = new Map(); city.manifest.surfaces.forEach( ( s, i ) => s.blades && this.heights.set( i, [ s.blades, s.layer, 1 / s.tile ] ) );
		const S = city.shared, m = this.material = new THREE.MeshBasicNodeMaterial( { name: 'city grass', side: THREE.DoubleSide } ), L = lightTextures( S ), at = attribute( 'place', 'vec4' ), k = attribute( 'extra', 'vec4' ); m.fog = false; m.toneMapped = false;
		const a = k.z.mul( 6.2832 ), p = positionLocal, turn = v => vec3( v.x.mul( cos( a ) ).sub( v.z.mul( sin( a ) ) ), v.y, v.x.mul( sin( a ) ).add( v.z.mul( cos( a ) ) ) ), near = smoothstep( NEAR, NEAR * .55, at.xyz.distance( cameraPosition ) ), sway = sin( S.time.mul( 1.7 ).add( at.x.mul( 1.3 ) ).add( at.z ) ).mul( .006 ).mul( S.wind ).mul( p.y.mul( p.y ) );
		m.positionNode = turn( vec3( p.x, p.y.mul( at.w ), p.z ) ).mul( vec3( 1, near, 1 ) ).add( at.xyz ).add( vec3( sway, 0, sway ) ); const t = varying( p.y ), luv = varying( k.xy ), rnd = varying( k.z ), n = varying( turn( normalLocal ) ), close = varying( smoothstep( 8, 2.5, at.xyz.distance( cameraPosition ) ) );      // far tips are thinner than a pixel, so they lose their contrast
		m.colorNode = Fn( () => {
			const P = positionWorld, E = mix( L.mapA.sample( luv ).level( 0 ).rgb, L.mapB.sample( luv ).level( 0 ).rgb, S.mixAB ), V = normalize( cameraPosition.sub( P ) ), [ , layer, scale ] = [ ...this.heights.values() ][ 0 ] || [ 0, 0, 1 ];
			const c = S.color.sample( P.xz.mul( scale ) ).depth( layer ).level( 3 ).rgb, tone = fract( rnd.mul( 7.31 ) ), base = c.mul( mix( vec3( .30, .50, .17 ), vec3( .56, .66, .27 ), tone.mul( tone ) ) );
			const up = clamp( normalize( n ).y, 0, 1 ), spec = S.probe( 0, vec3( V.x.negate(), .55, V.z.negate() ), float( .6 ) ).mul( mix( .004, .018, close ) ).mul( t ).mul( clamp( luminance( E ).mul( .3 ), .02, 1 ) );
			return finish( S, base.mul( E ).mul( t.mul( mix( .42, .92, close ) ).add( mix( .30, .22, close ) ) ).mul( up.mul( .5 ).add( .5 ) ).add( spec ), P );
		} )();
		this.shape = tuft();
	}
	/** the lawn triangles of an area, in scene coordinates: [ x, y, z, u, v ] * 3 and the blade height */
	read( c ) {
		const g = c.geometry, p = g.attributes.position.array, d = g.attributes.data.array, f = g.attributes.flag.array, I = g.index.array, o = c.header.origin, out = [];
		for ( let i = 0; i < I.length; i += 3 ) { const h = this.heights.get( f[ I[ i ] * 4 ] ); if ( ! h || ! f[ I[ i ] * 4 + 1 ] ) continue; const t = []; for ( let j = 0; j < 3; j ++ ) { const v = I[ i + j ], l = d[ v * 4 + 2 ]; t.push( p[ v * 3 ] + o[ 0 ], p[ v * 3 + 1 ] + o[ 2 ], p[ v * 3 + 2 ] - o[ 1 ], ( l & 65535 ) / 65535, ( l >>> 16 ) / 65535 ); } t.push( h[ 0 ] ); out.push( t ); }
		return out;
	}
	update( camera ) {
		if ( ! this.heights.size ) return; const c = camera.position; let fresh = this.last.distanceTo( c ) > STEP;
		for ( const k of this.city.chunks.values() ) { const have = this.lawns.get( k.id ); if ( k.status === 'ready' && ! k.parent && ! k.curve && ( ! have || have.geometry !== k.geometry ) ) { this.drop( k.id ); this.lawns.set( k.id, { geometry: k.geometry, triangles: this.read( k ), light: k.light, mesh: null } ); fresh = true; } }
		for ( const id of [ ...this.lawns.keys() ] ) if ( this.city.chunks.get( id )?.status !== 'ready' ) this.drop( id );
		if ( ! fresh ) return; this.last.copy( c );
		for ( const l of this.lawns.values() ) {
			const T = l.triangles; if ( ! T.length ) continue; const place = [], extra = [];
			for ( const t of T ) {
				const x0 = Math.max( Math.min( t[ 0 ], t[ 5 ], t[ 10 ] ), c.x - NEAR ), x1 = Math.min( Math.max( t[ 0 ], t[ 5 ], t[ 10 ] ), c.x + NEAR ), z0 = Math.max( Math.min( t[ 2 ], t[ 7 ], t[ 12 ] ), c.z - NEAR ), z1 = Math.min( Math.max( t[ 2 ], t[ 7 ], t[ 12 ] ), c.z + NEAR ); if ( x0 >= x1 || z0 >= z1 || Math.abs( t[ 1 ] - c.y ) > 9 ) continue;
				const ux = t[ 5 ] - t[ 0 ], uz = t[ 7 ] - t[ 2 ], vx = t[ 10 ] - t[ 0 ], vz = t[ 12 ] - t[ 2 ], D = ux * vz - uz * vx; if ( Math.abs( D ) < 1e-6 ) continue;
				for ( let i = Math.floor( x0 / CELL ); i <= x1 / CELL; i ++ ) for ( let j = Math.floor( z0 / CELL ); j <= z1 / CELL; j ++ ) {
					const r = hash( i, j, 0 ), x = ( i + hash( i, j, 1 ) ) * CELL, z = ( j + hash( i, j, 2 ) ) * CELL, e = Math.hypot( x - c.x, z - c.z ); if ( e > NEAR || r > 1.25 - e / NEAR * .8 ) continue;
					const px = x - t[ 0 ], pz = z - t[ 2 ], a = ( px * vz - pz * vx ) / D, b = ( ux * pz - uz * px ) / D; if ( a < 0 || b < 0 || a + b > 1 ) continue; if ( place.length >= MAX * 4 ) break;
					place.push( x, t[ 1 ] + ( t[ 6 ] - t[ 1 ] ) * a + ( t[ 11 ] - t[ 1 ] ) * b - .004, z, t[ 15 ] * ( .6 + .75 * hash( i, j, 3 ) ) ); extra.push( t[ 3 ] + ( t[ 8 ] - t[ 3 ] ) * a + ( t[ 13 ] - t[ 3 ] ) * b, t[ 4 ] + ( t[ 9 ] - t[ 4 ] ) * a + ( t[ 14 ] - t[ 4 ] ) * b, r, 0 );
				}
			}
			const n = place.length / 4; if ( ! n ) { if ( l.mesh ) l.mesh.visible = false; continue; }
			if ( ! l.mesh || l.room < n ) { if ( l.mesh ) { this.group.remove( l.mesh ); l.mesh.geometry.dispose(); l.mesh.dispatchEvent( { type: 'dispose' } ); } l.room = Math.min( MAX, Math.ceil( n * 1.4 ) ); const g = new THREE.InstancedBufferGeometry(), s = this.shape; g.setAttribute( 'position', new THREE.BufferAttribute( s.P, 3 ) ); g.setAttribute( 'normal', new THREE.BufferAttribute( s.N, 3 ) ); g.setIndex( s.I ); g.setAttribute( 'place', new THREE.InstancedBufferAttribute( new Float32Array( l.room * 4 ), 4 ) ); g.setAttribute( 'extra', new THREE.InstancedBufferAttribute( new Float32Array( l.room * 4 ), 4 ) ); l.mesh = new THREE.Mesh( g, this.material ); l.mesh.frustumCulled = false; l.mesh.userData = { light: l.light, grass: true }; this.group.add( l.mesh ); }
			const g = l.mesh.geometry; g.attributes.place.array.set( place ); g.attributes.extra.array.set( extra ); g.attributes.place.needsUpdate = g.attributes.extra.needsUpdate = true; g.instanceCount = n; l.mesh.visible = true;
		}
	}
	drop( id ) { const l = this.lawns.get( id ); if ( l?.mesh ) { this.group.remove( l.mesh ); l.mesh.geometry.dispose(); l.mesh.dispatchEvent( { type: 'dispose' } ); } this.lawns.delete( id ); }
}
