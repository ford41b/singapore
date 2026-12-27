// Small signs of life that need no baked light: distant car lights and water dripping from the eaves.
import * as THREE from 'three/webgpu';
import { Fn, attribute, positionGeometry, cameraPosition, vec2, vec3, vec4, float, normalize, cross, dot, exp, abs, fract, floor, sin, cos, max, min, mix, step, varying, smoothstep, uniform } from 'three/tsl';
import { finish } from './shading.js';

const MAX_CARS = 900, MAX_DROPS = 220, JET = 5200;
function sprites( S, n, name, shape, additive ) {
	const g = new THREE.InstancedBufferGeometry(); g.setAttribute( 'position', new THREE.BufferAttribute( new Float32Array( [ - 1, - 1, 0, 1, - 1, 0, 1, 1, 0, - 1, 1, 0 ] ), 3 ) ); g.setIndex( [ 0, 1, 2, 0, 2, 3 ] );
	const place = new THREE.InstancedBufferAttribute( new Float32Array( n * 4 ), 4 ), look = new THREE.InstancedBufferAttribute( new Float32Array( n * 4 ), 4 ); place.setUsage( THREE.DynamicDrawUsage ); look.setUsage( THREE.DynamicDrawUsage ); g.setAttribute( 'place', place ); g.setAttribute( 'look', look ); g.instanceCount = 0;
	const m = new THREE.MeshBasicNodeMaterial( { name, transparent: true, depthWrite: false, blending: additive ? THREE.AdditiveBlending : THREE.NormalBlending } ), a = attribute( 'place', 'vec4' ), c = varying( attribute( 'look', 'vec4' ) ), q = positionGeometry; m.fog = false; m.toneMapped = false;
	const to = normalize( cameraPosition.sub( a.xyz ) ), right = normalize( cross( vec3( 0, 1, 0 ), to ) ), up = cross( to, right ); m.positionNode = shape( a, right, up, q ); const uv = varying( q.xy );
	m.colorNode = Fn( () => finish( S, c.rgb, a.xyz ) )(); m.opacityNode = additive ? smoothstep( 1, .1, uv.length() ).mul( smoothstep( 1, .1, uv.length() ) ) : float( 1 ).sub( abs( uv.x ) ).mul( exp( uv.y.mul( - 1.2 ) ) ).mul( c.w ).clamp( 0, 1 );
	const mesh = new THREE.Mesh( g, m ); mesh.frustumCulled = false; mesh.name = name; mesh.renderOrder = 20; return { mesh, place, look, g };
}
/** One water jet: thousands of short streaks that fly the same arc, close together at the mouth, breaking up on the way down and splashing where they land.
 *  All movement happens on the graphics card. j = [ x, y, height, speed east, speed north, speed up, seconds in the air, half width ] */
function fountain( S, j, light ) {
	const g = new THREE.InstancedBufferGeometry(), seed = new Float32Array( JET * 4 ); g.setAttribute( 'position', new THREE.BufferAttribute( new Float32Array( [ - 1, - 1, 0, 1, - 1, 0, 1, 1, 0, - 1, 1, 0 ] ), 3 ) ); g.setIndex( [ 0, 1, 2, 0, 2, 3 ] ); for ( let i = 0; i < JET; i ++ ) seed.set( [ rand( i * 1.37 + .2 ), rand( i * 2.71 + 5 ), rand( i * 3.93 + 9 ), i / JET ], i * 4 ); g.setAttribute( 'seed', new THREE.InstancedBufferAttribute( seed, 4 ) ); g.instanceCount = JET;
	const m = new THREE.MeshBasicNodeMaterial( { name: 'water jet', transparent: true, depthWrite: false, side: THREE.DoubleSide } ); m.fog = false; m.toneMapped = false; const s = attribute( 'seed', 'vec4' ), q = positionGeometry, T = j[ 6 ], life = T + .42, from = vec3( j[ 0 ], j[ 2 ], - j[ 1 ] ), v0 = vec3( j[ 3 ], j[ 5 ], - j[ 4 ] ), side = normalize( vec3( j[ 4 ], 0, j[ 3 ] ) );
	const turn = S.time.div( life ).add( s.w ), age = fract( turn ).mul( life ), again = fract( floor( turn ).mul( .618 ).add( s.xyz ) ), an = again.x.mul( 6.2832 ), r = again.y.sqrt(), t = min( age, T ), late = max( age.sub( T ), 0 ), lands = step( T, age ), f = t.div( T );
	// a few streaks leave the bundle early; the jet pulses a little
	const wild = smoothstep( .5, 1, again.z ), pack = fract( sin( floor( S.time.sub( age ).mul( 13 ) ).mul( 12.9898 ) ).mul( 4375.85 ) ), open = mix( float( .8 ), mix( 2.6, 12, wild.mul( wild ) ), f.mul( f ) ), born = S.time.sub( age ), rope = floor( again.x.mul( 31 ) ).mul( 2.399 ).add( born.mul( 1.9 ) ), mist = step( .9, fract( again.z.mul( 7.31 ) ) ), knot = sin( rope.mul( 3.7 ).add( S.time.sub( age ).mul( 7.3 ) ).add( rope ) ), apart = f.mul( .17 ).add( .02 ), wave = sin( t.mul( 9 ).sub( S.time.mul( 11 ) ) ).mul( .018 ).mul( f ), cross2 = vec2( cos( an ), sin( an ) ).mul( r ).mul( j[ 7 ] ).mul( open ).mul( mix( float( 1 ), float( .55 ), f ) ).add( vec2( cos( rope.add( f.mul( 1.7 ) ) ), sin( rope.add( f.mul( 1.7 ) ) ) ).mul( apart ).mul( knot.mul( .35 ).add( .8 ) ) );
	const arc = from.add( v0.mul( t ) ).sub( vec3( 0, 4.9, 0 ).mul( t.mul( t ) ) ).add( side.mul( cross2.x.add( wave ) ) ).add( vec3( 0, 1, 0 ).mul( cross2.y.add( wave ) ).mul( mix( 1, .45, f ) ) ), vArc = v0.sub( vec3( 0, 9.8, 0 ).mul( t ) );
	const vHit = vec3( cos( an ).mul( r ).mul( 1.5 ), again.z.mul( 1.9 ).add( .5 ), sin( an ).mul( r ).mul( 1.5 ) ).add( v0.mul( .12 ) ), hit = arc.add( vHit.mul( late ) ).sub( vec3( 0, 4.9, 0 ).mul( late.mul( late ) ) ), at = mix( arc, hit, lands ), vel = mix( vArc, vHit.sub( vec3( 0, 9.8, 0 ).mul( late ) ), lands );
	const to = cameraPosition.sub( at ), far = to.length(), along = normalize( vel ), right = normalize( cross( along, to ) ), wide = mix( mix( mix( float( .030 ), float( .014 ), f ), float( .010 ), lands ).mul( fract( again.x.mul( 5.7 ) ).mul( .8 ).add( .6 ) ), f.mul( .30 ).add( .08 ), mist ), w = max( wide, far.mul( .0009 ) ), long = mix( mix( vel.length().mul( .030 ).add( .05 ), float( .035 ), lands ), wide.mul( 1.4 ), mist );      // mist: one in ten is a wide, faint puff
	m.positionNode = at.add( right.mul( q.x.mul( w ) ) ).add( along.mul( q.y.mul( long ) ) ); const uv = varying( q.xy ), a = varying( mix( float( 1 ), f.mul( .16 ).add( .02 ), mist ).mul( mix( mix( .42, .24, f.sqrt() ).mul( smoothstep( - 1.1, .5, knot ).mul( .75 ).add( .25 ) ).mul( mix( float( 1 ), pack.mul( 1.5 ).add( .3 ), f.mul( 1.6 ).min( 1 ) ) ).mul( mix( float( 1 ), float( .55 ), wild ) ), float( .3 ).mul( float( 1 ).sub( late.div( .42 ) ) ), lands ) ).mul( wide.div( w ) ).mul( smoothstep( 0, .03, age ) ) ), tone = varying( again.y.mul( .85 ).add( .30 ).mul( knot.mul( .22 ).add( .88 ) ) ), p = varying( at );
	m.colorNode = Fn( () => finish( S, vec3( .84, .95, 1.08 ).mul( light ).mul( tone ), p ) )(); m.opacityNode = float( 1 ).sub( uv.x.mul( uv.x ) ).mul( smoothstep( 1, .35, abs( uv.y ) ) ).mul( a );
	const mesh = new THREE.Mesh( g, m ); mesh.frustumCulled = false; mesh.name = 'water jet'; mesh.renderOrder = 19; return mesh;
}
export class Life {
	constructor( city, traffic ) {
		this.city = city; const S = city.shared; this.hide = traffic.hide_within || 55; this.cars = []; this.group = new THREE.Group(); this.group.name = 'life';
		for ( const r of traffic.roads ) {
			const p = r.path, d = [ 0 ]; for ( let i = 1; i < p.length; i ++ ) d.push( d[ i - 1 ] + Math.hypot( p[ i ][ 0 ] - p[ i - 1 ][ 0 ], p[ i ][ 1 ] - p[ i - 1 ][ 1 ] ) ); const len = d[ d.length - 1 ], lanes = Math.max( 1, Math.min( 4, r.lanes ) ), n = Math.round( len / 1000 * traffic.cars_per_km * lanes ); r.d = d; r.len = len;
			for ( let k = 0; k < n; k ++ ) { const lane = k % lanes, back = ! r.one_way && lane >= lanes / 2, side = r.one_way ? ( lane - ( lanes - 1 ) / 2 ) * 3.3 : ( lane % Math.max( 1, Math.ceil( lanes / 2 ) ) + .5 ) * 3.3 * ( back ? 1 : - 1 ); this.cars.push( { r, back, side, s: rand( k * 3.7 + len ) * len, v: r.speed * ( .75 + .45 * rand( k * 9.1 + len ) ), pick: rand( k + len * .37 ), tone: rand( k * 5.3 + len ) } ); }
		}
		this.light = sprites( S, MAX_CARS * 2, 'car lights', ( a, right, up, q ) => { const size = a.w.max( cameraPosition.distance( a.xyz ).mul( .0011 ) ); return a.xyz.add( right.mul( q.x ).add( up.mul( q.y ) ).mul( size ) ); }, true ); this.group.add( this.light.mesh );
		this.drop = sprites( S, MAX_DROPS, 'drips', ( a, right, up, q ) => a.xyz.add( right.mul( q.x.mul( .0022 ) ) ).add( vec3( 0, 1, 0 ).mul( q.y.mul( a.w ) ) ), false ); this.group.add( this.drop.mesh ); this.drops = []; this.next = 0; this.jets = new Map(); this.jetLight = uniform( 1 );
	}
	update( camera, dt ) {
		const c = camera.position, city = this.city, amount = city.traffic, P = this.light.place.array, L = this.light.look.array; let n = 0;
		for ( const k of this.cars ) {
			if ( k.pick > amount || n >= MAX_CARS * 2 - 2 ) continue; const r = k.r; k.s = ( k.s + k.v * dt ) % r.len; const s = k.back ? r.len - k.s : k.s; let i = 1; while ( i < r.d.length - 1 && r.d[ i ] < s ) i ++; const a = r.path[ i - 1 ], b = r.path[ i ], u = ( s - r.d[ i - 1 ] ) / ( r.d[ i ] - r.d[ i - 1 ] || 1 ), dx = ( b[ 0 ] - a[ 0 ] ), dy = ( b[ 1 ] - a[ 1 ] ), l = Math.hypot( dx, dy ) || 1, ex = dx / l, ey = dy / l;
			const z = Array.isArray( r.height ) ? r.height[ i - 1 ] + ( r.height[ i ] - r.height[ i - 1 ] ) * u : r.height, x = a[ 0 ] + dx * u - ey * k.side, y = a[ 1 ] + dy * u + ex * k.side, vx = c.x - x, vy = - c.z - y, d = Math.hypot( vx, vy ); if ( d < this.hide ) continue; const f = ( k.back ? - 1 : 1 ), face = ( vx * ex + vy * ey ) / d * f, fade = Math.min( 1, ( d - this.hide ) / 30 ) * Math.min( 1, Math.min( k.s, r.len - k.s ) / 12 ), front = face > 0, e = Math.abs( face ) * ( front ? Math.pow( Math.abs( face ), 3 ) * 1500 + 90 : 190 ) * fade * city.carLight, half = front ? .68 : .72;
			for ( const q of [ - half, half ] ) { P[ n * 4 ] = x - ey * q + ex * f * 2; P[ n * 4 + 1 ] = z + ( front ? .68 : .86 ); P[ n * 4 + 2 ] = - ( y + ex * q + ey * f * 2 ); P[ n * 4 + 3 ] = front ? .16 : .13; const w = front ? k.tone > .5 ? [ .9, .97, 1.1 ] : [ 1, .82, .56 ] : [ 1, .06, .03 ]; L[ n * 4 ] = w[ 0 ] * e; L[ n * 4 + 1 ] = w[ 1 ] * e; L[ n * 4 + 2 ] = w[ 2 ] * e; n ++; }
		}
		this.light.g.instanceCount = n; this.light.place.needsUpdate = this.light.look.needsUpdate = true;
		// water jets come and go with their areas
		this.jetLight.value = city.dropLight * 1.7; const now = city.jets, keys = new Set( now.map( String ) ); for ( const j of now ) if ( ! this.jets.has( String( j ) ) ) { const m = fountain( city.shared, j, this.jetLight ); this.jets.set( String( j ), m ); this.group.add( m ); } for ( const [ k, m ] of this.jets ) if ( ! keys.has( k ) ) { this.group.remove( m ); m.geometry.dispose(); m.material.dispose(); this.jets.delete( k ); }
		// drops fall from roof edges near the walker while everything is wet
		const wet = city.shared.wet.value, D = this.drop, dp = D.place.array, dl = D.look.array, E = city.eaves; this.next -= dt;
		if ( E.length && wet > .3 && this.next < 0 ) { this.next = .012 / wet; for ( let t = 0; t < 14; t ++ ) { const e = E[ Math.floor( Math.random() * E.length ) ], u = Math.round( Math.random() * 9 ) / 9 + ( Math.random() - .5 ) * .004, x = e[ 0 ] + ( e[ 2 ] - e[ 0 ] ) * u, y = e[ 1 ] + ( e[ 3 ] - e[ 1 ] ) * u; if ( Math.hypot( x - c.x, y + c.z ) < 26 && this.drops.length < MAX_DROPS ) { this.drops.push( { x, y, z: e[ 4 ], v: 0, floor: e[ 5 ] } ); break; } } }
		n = 0; const lum = city.dropLight; this.drops = this.drops.filter( q => { q.v = Math.min( 9, q.v + 9.8 * dt ); q.z -= q.v * dt; if ( q.z < q.floor ) { this.onDrip?.( q.x, q.y ); return false; } dp.set( [ q.x, q.z, - q.y, Math.max( .004, q.v * .009 ) ], n * 4 ); dl.set( [ lum, lum * 1.05, lum * 1.15, .5 ], n * 4 ); n ++; return true; } ); D.g.instanceCount = n; D.place.needsUpdate = D.look.needsUpdate = true;
	}
}
const rand = x => { const s = Math.sin( x * 12.9898 ) * 43758.5453; return s - Math.floor( s ); };
